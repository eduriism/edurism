"""Merge hand-written content with the pipeline output into content/content.json, then validate.

V1 ONLY: v2 content is built by pipeline.build_v2 from content/sources/. This merge (and its
<concept>_g<N> generated-question handling) is not part of the v2 build path.

Usage (from backend/):
    python -m pipeline.build_content --dry-run      # merge + validate, write nothing
    python -m pipeline.build_content                # merge + validate + write content.json
    python -m pipeline.build_content --out /tmp/content.json

Inputs: the base content file (default ../content/content.json; hand-written content wins),
pipeline/out/questions_en.json and pipeline/out/translations/<lang>.json.

Rules:
  - Hand-written questions (ids NOT matching <concept>_g<N>) keep their position and every
    existing field; they only gain languages they don't have yet (text, key-term text and
    translation_status "machine"), from up-to-date translation records.
  - Generated questions (<concept>_g<N>) are rebuilt from pipeline/out on every run and appended
    after the hand-written ones, ordered by the concept order in `concepts`, then by N. In a
    rebuilt question, any language whose base status is human or reviewed keeps the base text.
    A generated question that is no longer in pipeline/out is dropped, unless a human reviewed
    some of its text (then it is kept as it is in the base file).
  - Generated questions without every --require-langs language (default en,de) are left out:
    the diagnosis asks them in the class language.
  - solution_expr and other pipeline-only fields never reach content.json.
  - concepts, entries, repairs and version pass through untouched.
  - A translation record is used only if its source hash and answer match the current English
    source; stale records are reported and skipped.
The merged content goes through pipeline.validate; on any error nothing is written.
Output format: 2-space JSON, UTF-8 (ensure_ascii=False), trailing newline, so running the
build twice gives the same bytes.
"""

from __future__ import annotations

import argparse
import copy
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pipeline.answer import answers_equal
from pipeline.common import (
    DEFAULT_CONTENT,
    OUT_DIR,
    QUESTIONS_EN,
    REVIEWED_STATUSES,
    TRANSLATIONS_DIR,
    dumps_stable,
    is_generated_id,
    load_json,
    ordered_langs,
    parse_lang_list,
    source_hash,
)

Validator = Callable[[dict], list[str]]

DEFAULT_REQUIRE_LANGS = "en,de"
SOURCE_LANG = "en"


@dataclass
class BuildReport:
    handwritten: int = 0
    generated: list[str] = field(default_factory=list)
    langs_added: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    stale: list[str] = field(default_factory=list)
    orphans_kept: list[str] = field(default_factory=list)
    orphans_dropped: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = [
            f"hand-written questions kept: {self.handwritten}",
            f"languages added to hand-written questions: {len(self.langs_added)}",
            f"generated questions: {len(self.generated)}",
        ]
        for label, items in (
            ("skipped generated", self.skipped),
            ("stale translations skipped", self.stale),
            ("removed generated (no longer in pipeline/out)", self.orphans_dropped),
            ("kept generated with reviewed text (not in pipeline/out)", self.orphans_kept),
        ):
            if items:
                out.append(f"{label}: {len(items)}")
                out += [f"  - {x}" for x in items]
        return out


def _source_of(item: dict) -> tuple[str, dict[str, str], str] | None:
    text = item.get("text", {}).get(SOURCE_LANG)
    if not text:
        return None
    terms: dict[str, str] = {}
    for t in item.get("key_terms", []):
        if SOURCE_LANG not in t["text"]:
            return None
        terms[t["id"]] = t["text"][SOURCE_LANG]
    return text, terms, item["answer"]


def _usable(record: dict, item: dict) -> bool:
    """Translation record still matches the item's English source and answer."""
    source = _source_of(item)
    if source is None:
        return False
    text, terms, answer = source
    return (
        record.get("source_hash") == source_hash(text, terms, answer)
        and answers_equal(str(record.get("answer", "")), answer)
        and set(record.get("key_terms", {})) == set(terms)
    )


def _add_language(question: dict, lang: str, record: dict) -> None:
    question["text"][lang] = record["text"]
    for term in question.get("key_terms", []):
        term["text"][lang] = record["key_terms"][term["id"]]
    question.setdefault("translation_status", {})[lang] = "machine"


def _assemble_generated(
    g: dict, translations: dict[str, dict[str, dict]], report: BuildReport
) -> dict:
    """A content-contract question from a pipeline record plus its usable translations."""
    q: dict[str, Any] = {
        "id": g["id"],
        "concept": g["concept"],
        "answer": g["answer"],
        "answer_type": g["answer_type"],
        "text": {SOURCE_LANG: g["text"][SOURCE_LANG]},
    }
    if g.get("key_terms"):
        q["key_terms"] = [
            {"id": t["id"], "text": {SOURCE_LANG: t["text"][SOURCE_LANG]}} for t in g["key_terms"]
        ]
    if g.get("mistakes"):
        q["mistakes"] = [
            {"answer": m["answer"], "misconception": m["misconception"]} for m in g["mistakes"]
        ]
    q["translation_status"] = {SOURCE_LANG: "machine"}
    for lang in ordered_langs(translations):
        record = translations[lang].get(g["id"])
        if record is None or lang == SOURCE_LANG:
            continue
        if not _usable(record, q):
            report.stale.append(f"{g['id']}:{lang}")
            continue
        _add_language(q, lang, record)
    _reorder_langs(q)
    return q


def _overlay_reviewed(q: dict, base_q: dict) -> None:
    """Keep base text whose status is human/reviewed (never overwritten by the pipeline)."""
    status = base_q.get("translation_status", {})
    reviewed = [
        lang for lang, s in status.items() if s in REVIEWED_STATUSES and lang in base_q["text"]
    ]
    if not reviewed:
        return
    base_terms = {t["id"]: t["text"] for t in base_q.get("key_terms", [])}
    for lang in reviewed:
        q["text"][lang] = base_q["text"][lang]
        q["translation_status"][lang] = status[lang]
        for term in q.get("key_terms", []):
            if lang in base_terms.get(term["id"], {}):
                term["text"][lang] = base_terms[term["id"]][lang]
    _reorder_langs(q)


def _reorder_langs(q: dict) -> None:
    q["text"] = {lang: q["text"][lang] for lang in ordered_langs(q["text"])}
    q["translation_status"] = {
        lang: q["translation_status"][lang] for lang in ordered_langs(q["translation_status"])
    }
    for term in q.get("key_terms", []):
        term["text"] = {lang: term["text"][lang] for lang in ordered_langs(term["text"])}


def _generated_sort_key(order: dict[str, int]) -> Callable[[dict], tuple]:
    def key(q: dict) -> tuple:
        n = int(q["id"].rsplit("_g", 1)[1])
        return (order.get(q["concept"], len(order)), q["concept"], n)

    return key


def merge_content(
    base: dict,
    generated: list[dict],
    translations: dict[str, dict[str, dict]],
    *,
    require_langs: list[str] = ("en", "de"),
) -> tuple[dict, BuildReport]:
    """Pure merge (no I/O). Returns (content, report)."""
    report = BuildReport()
    content = copy.deepcopy(base)
    concept_ids = [c["id"] for c in content["concepts"]]
    base_generated = {q["id"]: q for q in content["questions"] if is_generated_id(q["id"])}

    handwritten = [q for q in content["questions"] if not is_generated_id(q["id"])]
    report.handwritten = len(handwritten)
    for q in handwritten:
        for lang in ordered_langs(translations):
            if lang in q["text"] or q["id"] not in translations[lang]:
                continue
            record = translations[lang][q["id"]]
            if not _usable(record, q):
                report.stale.append(f"{q['id']}:{lang}")
                continue
            _add_language(q, lang, record)
            report.langs_added.append(f"{q['id']}:{lang}")

    new_generated: list[dict] = []
    seen: set[str] = set()
    for g in generated:
        gid = g.get("id", "")
        if not is_generated_id(gid) or gid in seen:
            report.skipped.append(f"{gid or '?'}: not a fresh <concept>_g<N> id")
            continue
        if g.get("concept") not in concept_ids:
            report.skipped.append(f"{gid}: unknown concept {g.get('concept')!r}")
            continue
        seen.add(gid)
        q = _assemble_generated(g, translations, report)
        if gid in base_generated:
            _overlay_reviewed(q, base_generated[gid])
        missing = [lang for lang in require_langs if lang not in q["text"]]
        if missing:
            report.skipped.append(f"{gid}: no text in {missing}")
            continue
        new_generated.append(q)

    for gid, bq in base_generated.items():
        if gid in seen:
            continue
        if any(s in REVIEWED_STATUSES for s in bq.get("translation_status", {}).values()):
            new_generated.append(bq)
            report.orphans_kept.append(gid)
        else:
            report.orphans_dropped.append(gid)

    order = {c: i for i, c in enumerate(concept_ids)}
    new_generated.sort(key=_generated_sort_key(order))
    report.generated = [q["id"] for q in new_generated]
    content["questions"] = handwritten + new_generated
    return content, report


# ----------------------------------------------------------------------------- IO + CLI


def load_pipeline_out(out_dir: Path) -> tuple[list[dict], dict[str, dict[str, dict]]]:
    out_dir = Path(out_dir)
    q_path = out_dir / QUESTIONS_EN
    generated = load_json(q_path).get("questions", []) if q_path.exists() else []
    translations: dict[str, dict[str, dict]] = {}
    tr_dir = out_dir / TRANSLATIONS_DIR
    if tr_dir.is_dir():
        for path in sorted(tr_dir.glob("*.json")):
            data = load_json(path)
            translations[data.get("lang", path.stem)] = dict(data.get("items", {}))
    return generated, translations


def default_validator(schema_path: Path | None) -> Validator:
    from pipeline.validate import validate_content  # lazy: tests inject a fake validator

    schema = load_json(schema_path) if schema_path and schema_path.exists() else None
    return lambda content: validate_content(content, schema)


def build(
    content_path: Path,
    out_dir: Path,
    *,
    validator: Validator,
    require_langs: list[str],
) -> tuple[str, BuildReport, list[str]]:
    """Merge + validate. Returns (serialized content, report, validation errors)."""
    base = load_json(content_path)
    generated, translations = load_pipeline_out(out_dir)
    content, report = merge_content(base, generated, translations, require_langs=require_langs)
    return dumps_stable(content), report, validator(content)


def run(args: argparse.Namespace, validator: Validator | None = None) -> int:
    out_path: Path = args.out or args.content
    schema_path = args.schema or Path(args.content).with_name("schema.json")
    validator = validator or default_validator(schema_path)
    try:
        text, report, errors = build(
            args.content,
            args.out_dir,
            validator=validator,
            require_langs=parse_lang_list(args.require_langs),
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: can't build: {exc}", file=sys.stderr)
        return 1

    for line in report.lines():
        print(line)
    if errors:
        for e in errors[:100]:
            print(f"ERROR {e}", file=sys.stderr)
        print(
            f"REFUSED: merged content has {len(errors)} validation error(s); "
            f"{out_path} was not written.",
            file=sys.stderr,
        )
        return 1

    current = Path(out_path).read_bytes() if Path(out_path).exists() else None
    new = text.encode("utf-8")
    if current is not None and b"\r\n" in current:
        new = new.replace(b"\n", b"\r\n")  # keep the checkout's line endings (git autocrlf)
    changed = current != new
    if args.dry_run:
        print(
            f"dry run: valid; {out_path} would be {'changed' if changed else 'unchanged'} "
            f"({len(new)} bytes). Nothing written."
        )
        return 0
    if changed:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(str(out_path) + ".tmp")
        tmp.write_bytes(new)
        tmp.replace(out_path)
    print(f"OK: wrote {out_path} ({'changed' if changed else 'unchanged'}, {len(new)} bytes)")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m pipeline.build_content",
        description="Merge hand-written content with pipeline output, validate, write.",
    )
    p.add_argument(
        "--content",
        type=Path,
        default=DEFAULT_CONTENT,
        help="base content file; hand-written content in it wins",
    )
    p.add_argument("--out", type=Path, default=None, help="output path (default: --content)")
    p.add_argument("--out-dir", type=Path, default=OUT_DIR, help="pipeline output directory")
    p.add_argument(
        "--schema",
        type=Path,
        default=None,
        help="JSON schema (default: schema.json next to --content)",
    )
    p.add_argument(
        "--require-langs",
        default=DEFAULT_REQUIRE_LANGS,
        help="generated questions need text in all of these (default en,de)",
    )
    p.add_argument("--dry-run", action="store_true", help="merge and validate, write nothing")
    return p.parse_args(argv)


def main(argv: list[str] | None = None, validator: Validator | None = None) -> int:
    return run(parse_args(argv), validator=validator)


if __name__ == "__main__":
    sys.exit(main())
