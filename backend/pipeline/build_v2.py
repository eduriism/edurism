"""Build v2 content (content/content.json, version "2.0") from the cited staging files.

Usage (from backend/):
    python -m pipeline.build_v2 --dry-run          # assemble + plan translations, no calls/writes
    python -m pipeline.build_v2 --no-translate     # assemble with cached translations only
    python -m pipeline.build_v2                    # translate what's missing, validate, write

Inputs (docs/DECISIONS.md, "Data contract"; v2 build contract):
  content/sources/graph.json      concepts from the expert prerequisite graph, edges used, topics
  content/sources/questions.json  questions and entries from openly licensed sources (English)
  pipeline/out/translations/<lang>.json   cached machine translations (written by this script)

What it does:
  1. Assembles concepts (name, official statement), questions, entries and topics in the
     content contract with English text and a `source` on every item; `repairs` is [].
     Nothing is written or paraphrased here: text, answers and key terms come from the files.
  2. Pruning (no invented edges, ever): a concept with fewer than 2 questions is dropped, and so
     is every concept that no longer reaches an entry's concept through kept concepts. Kept
     concepts keep only their prereq edges to kept concepts; `layer` is recomputed as the
     longest path from a root.
  3. Translates into --langs (default de, tr, es) with Bedrock, through
     pipeline.translate_content (same code checks: numbers, $...$ math, key terms occur in the
     text, one word per key term per language; one retry with the reasons): question and entry
     text with their key terms, concept names and official statements, topic titles and search
     aliases. Accepted records are cached per language with a hash of the English source, so a
     re-run only translates what is new or changed. Translations are `machine`; the English
     text is `human` (the cited source, verbatim).
  4. Runs pipeline.validate; on any error nothing is written.

The AI only translates: it never writes or changes maths content, answers or key-term choices.
Output format: 2-space JSON, UTF-8, trailing newline; the checkout's line endings are kept.
Exit codes: 0 ok; 1 bad input, config or validation error; 2 written, but some translations are
still missing after their retry (run again to top up: cached work is skipped).
"""

from __future__ import annotations

import argparse
import copy
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.text_checks import is_worded_label, text_labels
from pipeline import bedrock
from pipeline import translate_content as tc
from pipeline.common import (
    DEFAULT_CONTENT,
    OUT_DIR,
    REPO_DIR,
    dumps_stable,
    load_json,
    ordered_langs,
    parse_lang_list,
    setup_logging,
    term_in_text,
    write_run_log,
)

Validator = Callable[[dict], list[str]]

VERSION = "2.0"
SOURCE_LANG = "en"
SOURCE_STATUS = "human"  # the English text is the cited source itself
MACHINE = "machine"
MIN_QUESTIONS = 2
DEFAULT_GRAPH = REPO_DIR / "content" / "sources" / "graph.json"
DEFAULT_QUESTIONS = REPO_DIR / "content" / "sources" / "questions.json"
DEFAULT_LANGS = "de,tr,es"
DEFAULT_MODEL_ID = "eu.anthropic.claude-haiku-5-5"
DEFAULT_REGION = "eu-west-1"
DEFAULT_PROFILE = "edurism"
# Translation cache keys besides question/entry ids: <prefix><concept id or entry id>.
NAME, STATEMENT, TITLE, ALIASES = "name:", "statement:", "topic:", "aliases:"
LABELS = "labels:"  # the worded \text{...} labels of a question/entry (tables)


class BuildError(ValueError):
    """The staging files can't be assembled into content."""


@dataclass
class AssemblyReport:
    concepts_in: int = 0
    thin: list[str] = field(default_factory=list)  # "<id> (<n> questions)"
    off_route: list[str] = field(default_factory=list)
    dropped_questions: list[str] = field(default_factory=list)
    dropped_topics: list[str] = field(default_factory=list)
    missing_langs: list[str] = field(default_factory=list)  # "<item>:<lang>"

    def lines(self) -> list[str]:
        out = [f"concepts in graph: {self.concepts_in}"]
        for label, items in (
            (f"dropped, fewer than {MIN_QUESTIONS} questions", self.thin),
            ("dropped, no longer on an entry's route", self.off_route),
            ("questions of dropped concepts", self.dropped_questions),
            ("topics without an entry (left out)", self.dropped_topics),
            ("texts without a translation", self.missing_langs),
        ):
            if items:
                out.append(f"{label}: {len(items)}")
                out += [f"  - {x}" for x in items[:50]]
                if len(items) > 50:
                    out.append(f"  ... {len(items) - 50} more")
        return out


# ----------------------------------------------------------------------------- assembly


def _source(raw: dict, where: str) -> dict:
    source = raw.get("source")
    if not isinstance(source, dict):
        raise BuildError(f"{where}: no source object")
    return copy.deepcopy(source)


def _text_en(raw: dict, where: str, key: str = "text") -> str:
    text = raw.get(f"{key}_en") or (raw.get(key) or {}).get(SOURCE_LANG)
    if not text:
        raise BuildError(f"{where}: no English {key}")
    return text


def _key_terms(raw: dict, where: str, item_text: str) -> list[dict]:
    terms = []
    for t in raw.get("key_terms") or []:
        text = t.get("text_en") or (t.get("text") or {}).get(SOURCE_LANG)
        if not t.get("id") or not text:
            raise BuildError(f"{where}: key term without id or English text: {t!r}")
        if not term_in_text(text, item_text):
            raise BuildError(f"{where}: key term {text!r} does not occur in the English text")
        terms.append({"id": t["id"], "text": {SOURCE_LANG: text}})
    return terms


def _question(raw: dict) -> dict:
    where = f"question {raw.get('id')}"
    q: dict[str, Any] = {
        "id": raw["id"],
        "concept": raw["concept"],
        "answer": str(raw["answer"]),
        "answer_type": raw["answer_type"],
        "text": {SOURCE_LANG: _text_en(raw, where)},
    }
    if terms := _key_terms(raw, where, q["text"][SOURCE_LANG]):
        q["key_terms"] = terms
    if raw.get("mistakes"):
        q["mistakes"] = [
            {"answer": str(m["answer"]), "misconception": m["misconception"]}
            for m in raw["mistakes"]
        ]
    q["translation_status"] = {SOURCE_LANG: SOURCE_STATUS}
    q["source"] = _source(raw, where)
    return q


def _entry(raw: dict) -> dict:
    where = f"entry {raw.get('id')}"
    if raw.get("answer") is None or not raw.get("answer_type"):
        raise BuildError(f"{where}: v2 entries need answer and answer_type")
    e: dict[str, Any] = {
        "id": raw["id"],
        "persona": raw.get("persona", "learner"),
        "concept": raw["concept"],
        "class_language": raw.get("class_language", "de"),
        "text": {SOURCE_LANG: _text_en(raw, where)},
        "answer": str(raw["answer"]),
        "answer_type": raw["answer_type"],
    }
    if raw.get("attempt") is not None:
        e["attempt"] = str(raw["attempt"])
    if terms := _key_terms(raw, where, e["text"][SOURCE_LANG]):
        e["key_terms"] = terms
    e["translation_status"] = {SOURCE_LANG: SOURCE_STATUS}
    e["source"] = _source(raw, where)
    return e


def _concept(raw: dict) -> dict:
    where = f"concept {raw.get('id')}"
    source = _source(raw, where)
    if raw.get("code"):
        source.setdefault("code", raw["code"])
    if raw.get("statement"):
        source.setdefault("statement", raw["statement"])
    if not source.get("statement"):
        raise BuildError(f"{where}: no official statement")
    return {
        "id": raw["id"],
        "layer": 0,  # recomputed
        "prereqs": list(dict.fromkeys(raw.get("prereqs") or [])),
        "name": {SOURCE_LANG: _text_en(raw, where, "name")},
        "statement": {SOURCE_LANG: source["statement"]},
        "translation_status": {SOURCE_LANG: SOURCE_STATUS},
        "source": source,
    }


def _topic(raw: dict) -> dict:
    where = f"topic {raw.get('entry_id')}"
    aliases = raw.get("aliases_en") or (raw.get("aliases") or {}).get(SOURCE_LANG) or []
    return {
        "entry_id": raw["entry_id"],
        "title": {SOURCE_LANG: _text_en(raw, where, "title")},
        "aliases": {SOURCE_LANG: [a.strip() for a in aliases if a.strip()]},
        "translation_status": {SOURCE_LANG: SOURCE_STATUS},
    }


def on_routes(prereqs: dict[str, list[str]], keep: set[str], targets: set[str]) -> set[str]:
    """Kept concepts that reach a target through kept concepts only (targets included)."""
    seen: set[str] = set()
    todo = [t for t in targets if t in keep]
    while todo:
        cid = todo.pop()
        if cid in seen:
            continue
        seen.add(cid)
        todo += [p for p in prereqs.get(cid, []) if p in keep]
    return seen


def layers(prereqs: dict[str, list[str]]) -> dict[str, int]:
    """Longest path from a root (0 = no prereqs). Raises BuildError on a cycle."""
    out: dict[str, int] = {}
    visiting: set[str] = set()

    def depth(cid: str) -> int:
        if cid in out:
            return out[cid]
        if cid in visiting:
            raise BuildError(f"prerequisite cycle through {cid}")
        visiting.add(cid)
        d = max((depth(p) + 1 for p in prereqs[cid] if p in prereqs), default=0)
        visiting.discard(cid)
        out[cid] = d
        return d

    for cid in prereqs:
        depth(cid)
    return out


def check_edges(graph: dict) -> list[str]:
    """Every prereq edge must be one of the graph's `edges_used` ([from, to]: from builds
    towards to, so `from` is a prereq of `to`)."""
    if "edges_used" not in graph:
        return []
    used = {tuple(e) for e in graph["edges_used"]}
    return [
        f"concept {c['id']}: prereq {p} is not in edges_used"
        for c in graph["concepts"]
        for p in c.get("prereqs") or []
        if (p, c["id"]) not in used
    ]


def assemble(graph: dict, staged: dict) -> tuple[dict, AssemblyReport]:
    """English-only v2 content from the staging files (pure, no I/O)."""
    report = AssemblyReport()
    if problems := check_edges(graph):
        raise BuildError("; ".join(problems[:10]))
    concepts = [_concept(c) for c in graph["concepts"]]
    report.concepts_in = len(concepts)
    ids = [c["id"] for c in concepts]
    if len(set(ids)) != len(ids):
        raise BuildError("duplicate concept ids in graph.json")
    questions = [_question(q) for q in staged.get("questions", [])]
    entries = [_entry(e) for e in staged.get("entries", [])]
    for item in [*questions, *entries]:
        if item["concept"] not in ids:
            raise BuildError(f"{item['id']}: unknown concept {item['concept']!r}")

    counts = dict.fromkeys(ids, 0)
    for q in questions:
        counts[q["concept"]] += 1
    enough = {cid for cid, n in counts.items() if n >= MIN_QUESTIONS}
    for e in entries:
        if e["concept"] not in enough:
            raise BuildError(
                f"entry {e['id']}: its concept {e['concept']} has {counts[e['concept']]} "
                f"question(s); it needs at least {MIN_QUESTIONS}"
            )
    prereqs = {c["id"]: c["prereqs"] for c in concepts}
    keep = on_routes(prereqs, enough, {e["concept"] for e in entries})
    report.thin = [f"{cid} ({counts[cid]} questions)" for cid in ids if cid not in enough]
    report.off_route = [cid for cid in ids if cid in enough and cid not in keep]
    report.dropped_questions = [q["id"] for q in questions if q["concept"] not in keep]

    new_prereqs = {cid: [p for p in prereqs[cid] if p in keep] for cid in ids if cid in keep}
    layer = layers(new_prereqs)
    order = {cid: i for i, cid in enumerate(ids)}
    kept = []
    for c in concepts:
        if c["id"] in keep:
            c["prereqs"], c["layer"] = new_prereqs[c["id"]], layer[c["id"]]
            kept.append(c)
    kept.sort(key=lambda c: (c["layer"], order[c["id"]]))
    corder = {c["id"]: i for i, c in enumerate(kept)}
    qs = [q for q in questions if q["concept"] in keep]
    qs.sort(key=lambda q: corder[q["concept"]])  # stable: file order within a concept

    by_entry = {e["id"]: e for e in entries}
    topics = []
    for raw in graph.get("topics", []):
        entry = by_entry.get(raw["entry_id"])
        if entry is None:
            report.dropped_topics.append(raw["entry_id"])
            continue
        allowed = {raw.get("target"), raw.get("fallback_target")} - {None}
        if allowed and entry["concept"] not in allowed:
            raise BuildError(
                f"entry {entry['id']}: concept {entry['concept']} is not its topic target "
                f"{sorted(allowed)}"
            )
        topics.append(_topic(raw))
    content = {
        "version": VERSION,
        "concepts": kept,
        "questions": qs,
        "entries": entries,
        "repairs": [],
        "topics": topics,
    }
    return content, report


# ----------------------------------------------------------------------------- translation


def _job(item_id: str, kind: str, text: str, terms: dict[str, str], answer: str = "") -> tc.Job:
    return tc.Job(item_id, kind, text, terms, answer, [])


def item_jobs(content: dict) -> list[tc.Job]:
    """Every translation job of the content (langs not filled in)."""
    jobs = []
    for item in [*content["questions"], *content["entries"]]:
        if labels := worded_labels(item["text"][SOURCE_LANG]):
            jobs.append(_job(LABELS + item["id"], "labels", "\n".join(labels), {}))
    for kind, items in (("handwritten", content["questions"]), ("entry", content["entries"])):
        for item in items:
            terms = {t["id"]: t["text"][SOURCE_LANG] for t in item.get("key_terms", [])}
            jobs.append(_job(item["id"], kind, item["text"][SOURCE_LANG], terms, item["answer"]))
    for c in content["concepts"]:
        jobs.append(_job(NAME + c["id"], "name", c["name"][SOURCE_LANG], {}))
        jobs.append(_job(STATEMENT + c["id"], "statement", c["statement"][SOURCE_LANG], {}))
    for t in content.get("topics", []):
        jobs.append(_job(TITLE + t["entry_id"], "name", t["title"][SOURCE_LANG], {}))
        aliases = "\n".join(t["aliases"][SOURCE_LANG])
        if aliases:
            jobs.append(_job(ALIASES + t["entry_id"], "aliases", aliases, {}))
    return jobs


def worded_labels(text: str) -> list[str]:
    """Distinct table labels with words (e.g. "warmed up"), which a translation must translate."""
    return list(dict.fromkeys(w for w in text_labels(text) if is_worded_label(w)))


def label_fixer(cache: dict[str, dict[str, dict]]) -> Callable[[tc.Job, str, str], str]:
    """Puts separately translated table labels into a model text that kept them in English.

    Models often copy $...$ verbatim, labels included. The labels are translated as their own
    job first (one per line); here each still-English label is swapped for its translation.
    Only the label words change: numbers and the rest of the LaTeX are untouched (and checked).
    """

    def fix(job: tc.Job, lang: str, text: str) -> str:
        if job.kind not in ("handwritten", "entry"):
            return text
        labels = worded_labels(job.text)
        rec = cache.get(lang, {}).get(LABELS + job.item_id)
        label_job = _job(LABELS + job.item_id, "labels", "\n".join(labels), {})
        if not labels or not usable(rec, label_job):
            return text
        lines = [x.strip().lstrip("-*• ").strip() for x in rec["text"].splitlines()]
        lines = [x for x in lines if x]
        if len(lines) != len(labels) or any(set(x) & set("{}$\\") for x in lines):
            return text
        for en, tr in zip(labels, lines, strict=True):
            pattern = re.compile(r"\\text\s*\{\s*" + re.escape(en) + r"\s*\}")
            text = pattern.sub(lambda m, tr=tr: "\\text{" + tr + "}", text)
        return text

    return fix


def usable(record: dict | None, job: tc.Job) -> bool:
    return bool(
        record
        and record.get("source_hash") == job.hash
        and set(record.get("key_terms", {})) == set(job.key_terms)
    )


def plan(jobs: list[tc.Job], langs: list[str], cache: dict[str, dict[str, dict]], force: bool):
    todo = []
    for job in jobs:
        job.langs = [
            lang for lang in langs if force or not usable(cache.get(lang, {}).get(job.item_id), job)
        ]
        if job.langs:
            todo.append(job)
    return todo


def _ordered(mapping: dict) -> dict:
    return {k: mapping[k] for k in ordered_langs(mapping)}


def split_aliases(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.strip().lstrip("-*• ").strip()
        if line and line not in out:
            out.append(line)
    return out


def apply_translations(
    content: dict, langs: list[str], cache: dict[str, dict[str, dict]], report: AssemblyReport
) -> dict:
    """Content with every usable cached translation filled in (status machine).

    A concept gets a language only when both its name and statement have one; a topic only
    when its title (and aliases, if any) have one, so one status covers the whole object.
    """
    out = copy.deepcopy(content)
    jobs = {j.item_id: j for j in item_jobs(content)}

    def record(key: str, lang: str) -> dict | None:
        rec = cache.get(lang, {}).get(key)
        if key in jobs and usable(rec, jobs[key]):
            return rec
        report.missing_langs.append(f"{key}:{lang}")
        return None

    for kind in ("questions", "entries"):
        for item in out[kind]:
            for lang in langs:
                if (rec := record(item["id"], lang)) is None:
                    continue
                item["text"][lang] = rec["text"]
                for term in item.get("key_terms", []):
                    term["text"][lang] = rec["key_terms"][term["id"]]
                item["translation_status"][lang] = MACHINE
            item["text"] = _ordered(item["text"])
            item["translation_status"] = _ordered(item["translation_status"])
            for term in item.get("key_terms", []):
                term["text"] = _ordered(term["text"])
    for c in out["concepts"]:
        for lang in langs:
            name, statement = record(NAME + c["id"], lang), record(STATEMENT + c["id"], lang)
            if name and statement:
                c["name"][lang], c["statement"][lang] = name["text"], statement["text"]
                c["translation_status"][lang] = MACHINE
        for key in ("name", "statement", "translation_status"):
            c[key] = _ordered(c[key])
    for t in out.get("topics", []):
        for lang in langs:
            title = record(TITLE + t["entry_id"], lang)
            has_aliases = bool(t["aliases"][SOURCE_LANG])
            aliases = record(ALIASES + t["entry_id"], lang) if has_aliases else None
            if title and (aliases or not has_aliases):
                t["title"][lang] = title["text"]
                t["aliases"][lang] = split_aliases(aliases["text"]) if aliases else []
                t["translation_status"][lang] = MACHINE
        for key in ("title", "aliases", "translation_status"):
            t[key] = _ordered(t[key])
    return out


def translate(
    jobs: list[tc.Job],
    cache: dict[str, dict[str, dict]],
    out_dir: Path,
    *,
    client: Any,
    model_id: str,
    region: str,
) -> tc.RunState:
    """Translate every job (saving progress after each), updating `cache` in place."""
    glossary: dict[str, dict[str, str]] = {lang: {} for lang in cache}
    for lang, records in cache.items():
        for rec in records.values():
            for tid, word in rec.get("key_terms", {}).items():
                glossary[lang].setdefault(tid, word)
    state = tc.RunState(
        glossary=glossary,
        translations=cache,
        client=client,
        model_id=model_id,
        region=region,
        fix_text=label_fixer(cache),
    )
    for job in jobs:
        done = tc.translate_job(state, job)
        for lang, rec in done.items():
            cache.setdefault(lang, {})[job.item_id] = rec
            state.accepted.append(f"{job.item_id}:{lang}")
            tc.save_translations(out_dir, lang, cache[lang])
    return state


# ----------------------------------------------------------------------------- IO + CLI


def default_validator(schema_path: Path | None) -> Validator:
    from pipeline.validate import validate_content

    schema = load_json(schema_path) if schema_path and Path(schema_path).exists() else None
    return lambda content: validate_content(content, schema)


def write_content(out_path: Path, text: str) -> bool:
    """Write keeping the checkout's line endings; returns whether the file changed."""
    current = out_path.read_bytes() if out_path.exists() else None
    new = text.encode("utf-8")
    if current is not None and b"\r\n" in current:
        new = new.replace(b"\n", b"\r\n")
    if current == new:
        return False
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(out_path) + ".tmp")
    tmp.write_bytes(new)
    tmp.replace(out_path)
    return True


def _run_translation(args, todo, cache, langs, client) -> None:
    model_id = args.model_id or os.environ.get("BEDROCK_MODEL_ID") or DEFAULT_MODEL_ID
    region = args.region or DEFAULT_REGION
    if client is None:
        profile = args.profile or os.environ.get("AWS_PROFILE") or DEFAULT_PROFILE
        client = bedrock.get_client(region, profile)
    state = translate(todo, cache, args.out_dir, client=client, model_id=model_id, region=region)
    t = state.totals
    log_path = write_run_log(
        args.out_dir,
        "translate-v2",
        {
            "kind": "translate-v2",
            "model_id": model_id,
            "langs": langs,
            "jobs": [{"item": j.item_id, "kind": j.kind, "langs": j.langs} for j in todo],
            "accepted": state.accepted,
            "rejects": state.rejects,
            "failures": state.failures,
            "usage": t.as_dict(),
        },
    )
    print(
        f"translations: accepted {len(state.accepted)}, rejected {len(state.rejects)} "
        f"(before retries), failed calls {len(state.failures)}, {t.calls} call(s), "
        f"{t.input_tokens} input + {t.output_tokens} output tokens. Log: {log_path}"
    )


def run(args: argparse.Namespace, *, client: Any = None, validator: Validator | None = None):
    langs = [lang for lang in parse_lang_list(args.langs) if lang != SOURCE_LANG]
    try:
        content_en, report = assemble(load_json(args.graph), load_json(args.questions))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: can't assemble v2 content: {exc}", file=sys.stderr)
        return 1

    cache = {lang: tc.load_translations(args.out_dir, lang) for lang in langs}
    todo = plan(item_jobs(content_en), langs, cache, args.force)
    print(
        f"assembled {len(content_en['concepts'])} concepts, {len(content_en['questions'])} "
        f"questions, {len(content_en['entries'])} entries, {len(content_en['topics'])} topics; "
        f"{len(todo)} text(s) need translation"
    )
    if todo and args.dry_run:
        print(tc.dry_run_report(todo, {lang: {} for lang in langs}))
    elif todo and not args.no_translate:
        try:
            _run_translation(args, todo, cache, langs, client)
        except bedrock.BedrockConfigError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    content = apply_translations(content_en, langs, cache, report)
    for line in report.lines():
        print(line)
    schema_path = args.schema or Path(args.out).with_name("schema.json")
    errors = (validator or default_validator(schema_path))(content)
    if errors:
        for e in errors[:100]:
            print(f"ERROR {e}", file=sys.stderr)
        print(
            f"REFUSED: v2 content has {len(errors)} validation error(s); "
            f"{args.out} was not written.",
            file=sys.stderr,
        )
        return 1
    text = dumps_stable(content)
    if args.dry_run:
        print(f"dry run: valid ({len(text)} bytes). Nothing written.")
        return 0
    changed = write_content(Path(args.out), text)
    print(f"OK: wrote {args.out} ({'changed' if changed else 'unchanged'})")
    return 2 if report.missing_langs else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m pipeline.build_v2",
        description="Assemble, translate and validate v2 content from the cited staging files.",
    )
    p.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    p.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    p.add_argument("--out", type=Path, default=DEFAULT_CONTENT, help="content.json to write")
    p.add_argument("--out-dir", type=Path, default=OUT_DIR, help="pipeline output (cache, logs)")
    p.add_argument("--schema", type=Path, default=None, help="default: schema.json next to --out")
    p.add_argument("--langs", default=DEFAULT_LANGS, help=f"default {DEFAULT_LANGS}")
    p.add_argument(
        "--model-id", default=None, help=f"default $BEDROCK_MODEL_ID or {DEFAULT_MODEL_ID}"
    )
    p.add_argument("--region", default=None, help=f"default {DEFAULT_REGION}")
    p.add_argument("--profile", default=None, help=f"default $AWS_PROFILE or {DEFAULT_PROFILE}")
    p.add_argument("--force", action="store_true", help="re-translate cached texts too")
    p.add_argument("--no-translate", action="store_true", help="only use cached translations")
    p.add_argument("--dry-run", action="store_true", help="no Bedrock calls, no writes")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(
    argv: list[str] | None = None, *, client: Any = None, validator: Validator | None = None
) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    return run(args, client=client, validator=validator)


if __name__ == "__main__":
    sys.exit(main())
