"""Translate questions with Bedrock (default de, tr, es), validated in code. Status: machine.

Usage (from backend/):
    python -m pipeline.translate_content                       # generated questions -> de,tr,es
    python -m pipeline.translate_content --handwritten         # also fill missing langs of
                                                               # hand-written questions
    python -m pipeline.translate_content --langs de,tr,es,uk --ids frac_div_g1
    python -m pipeline.translate_content --dry-run

Sources are English: pipeline/out/questions_en.json (generated) and, with --handwritten, the
hand-written questions in the content file. Never overwritten: a language a hand-written
question already has, and any text whose translation_status is human or reviewed.

Each translation is checked before it is kept:
  - the multiset of numbers in the text equals the source's (decimal comma vs dot per language,
    U+2212 minus, numbers inside $...$ LaTeX), and also under pipeline.validate's number rule;
  - the $...$ LaTeX segments are the same as the source's (whitespace-insensitive);
  - the key-term ids are exactly the source's, each term occurs in the text, and terms already
    used in that language elsewhere keep the same word (the validator requires it);
  - the answer is never produced by the model; the record stores the source answer and a hash of
    the source, and build_content.py skips records whose answer or source changed.
Languages that fail are retried once in one call with the reasons.

Writes pipeline/out/translations/<lang>.json and a run log under pipeline/out/logs/.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from app.text_checks import (  # noqa: F401  (re-exported: tests and callers use these names)
    DECIMAL_COMMA_LANGS,
    decimal_separator,
    numbers_in_text,
    prompt_notes,
    translation_problems,
)
from pipeline import bedrock
from pipeline.common import (
    DEFAULT_CONTENT,
    OUT_DIR,
    QUESTIONS_EN,
    REVIEWED_STATUSES,
    TRANSLATIONS_DIR,
    all_items,
    estimate_tokens,
    glossary_for,
    is_generated_id,
    lang_name,
    load_json,
    load_prompt,
    parse_lang_list,
    render,
    setup_logging,
    source_hash,
    write_json,
    write_run_log,
)
from pipeline.schemas import (
    TRANSLATE_TOOL_DESCRIPTION,
    TRANSLATE_TOOL_NAME,
    TRANSLATE_TOOL_SCHEMA,
    TRANSLATION_SCHEMA,
)

log = logging.getLogger("pipeline.translate")

SOURCE_LANG = "en"
DEFAULT_LANGS = "de,tr,es"
# User-prompt template per job kind (questions and entries use translate_user.txt).
PROMPT_FOR_KIND = {
    "name": "translate_name_user.txt",
    "statement": "translate_statement_user.txt",
    "aliases": "translate_aliases_user.txt",
    "labels": "translate_labels_user.txt",
}
TRANSLATE_MAX_TOKENS = 4000

# ----------------------------------------------------------------------------- checks

_TRANSLATION_VALIDATOR = Draft202012Validator(TRANSLATION_SCHEMA)


@dataclass
class Job:
    item_id: str
    kind: str  # "generated" | "handwritten"; v2 build: "entry" | "name" | "statement" | "aliases"
    text: str
    key_terms: dict[str, str]  # id -> source-language word
    answer: str
    langs: list[str]

    @property
    def hash(self) -> str:
        return source_hash(self.text, self.key_terms, self.answer)


def apply_glossary(translation: dict, glossary: dict[str, str]) -> dict:
    terms = {}
    for term in translation.get("key_terms", []):
        terms.setdefault(term["id"], glossary.get(term["id"], term["text"].strip()))
    return {"lang": translation["lang"], "text": translation["text"].strip(), "key_terms": terms}


def check_translation(job: Job, lang: str, tr: dict, raw_terms: list[dict]) -> list[str]:
    """Reasons to reject one translation (empty = accepted). `tr` is after apply_glossary.

    The answer is not passed: the pipeline never lets the model write it (the record stores the
    source answer), and the shared number check already rejects any added number.
    """
    return translation_problems(
        job.text,
        job.key_terms,
        lang,
        tr["text"],
        [t["id"] for t in raw_terms],
        tr["key_terms"],
        source_lang=SOURCE_LANG,
    )


# ----------------------------------------------------------------------------- jobs


def translation_path(out_dir: Path, lang: str) -> Path:
    return Path(out_dir) / TRANSLATIONS_DIR / f"{lang}.json"


def load_translations(out_dir: Path, lang: str) -> dict[str, dict]:
    path = translation_path(out_dir, lang)
    return dict(load_json(path).get("items", {})) if path.exists() else {}


def save_translations(out_dir: Path, lang: str, items: dict[str, dict]) -> None:
    write_json(
        translation_path(out_dir, lang),
        {"lang": lang, "items": {k: items[k] for k in sorted(items)}},
    )


def _job_for(item: dict, kind: str) -> Job | None:
    text = item["text"].get(SOURCE_LANG)
    if not text:
        return None
    terms = {}
    for t in item.get("key_terms", []):
        if SOURCE_LANG not in t["text"]:
            return None
        terms[t["id"]] = t["text"][SOURCE_LANG]
    return Job(item["id"], kind, text, terms, item.get("answer", ""), [])


def collect_jobs(
    content: dict,
    generated: list[dict],
    langs: list[str],
    existing: dict[str, dict[str, dict]],
    *,
    handwritten: bool = False,
    ids: set[str] | None = None,
    force: bool = False,
) -> list[Job]:
    base = {q["id"]: q for q in content["questions"]}
    jobs: list[Job] = []
    candidates = [(q, "generated") for q in generated]
    if handwritten:
        candidates += [
            (q, "handwritten") for q in content["questions"] if not is_generated_id(q["id"])
        ]
    for item, kind in candidates:
        if ids and item["id"] not in ids:
            continue
        job = _job_for(item, kind)
        if job is None:
            log.warning("%s: no complete English source, skipped", item["id"])
            continue
        in_base = base.get(item["id"])
        for lang in langs:
            if lang == SOURCE_LANG:
                continue
            if kind == "handwritten" and lang in item["text"]:
                continue  # hand-written text is never overwritten
            if in_base and in_base.get("translation_status", {}).get(lang) in REVIEWED_STATUSES:
                continue  # human/reviewed text is never overwritten
            cached = existing.get(lang, {}).get(item["id"])
            if cached and cached.get("source_hash") == job.hash and not force:
                continue
            job.langs.append(lang)
        if job.langs:
            jobs.append(job)
    return jobs


def glossaries(content: dict, existing: dict[str, dict[str, dict]], langs: list[str]):
    out: dict[str, dict[str, str]] = {}
    for lang in langs:
        g = glossary_for(all_items(content), lang)
        for rec in existing.get(lang, {}).values():
            for tid, word in rec.get("key_terms", {}).items():
                g.setdefault(tid, word)
        out[lang] = g
    return out


def build_prompt(
    job: Job,
    langs: list[str],
    glossary: dict[str, dict[str, str]],
    feedback: dict[str, list[str]] | None = None,
) -> str:
    required = [
        f"- {lang} {tid}: {glossary[lang][tid]}"
        for lang in langs
        for tid in job.key_terms
        if tid in glossary.get(lang, {})
    ]
    fb = ""
    if feedback:
        fb = (
            "\nYour previous translations were rejected; fix these problems:\n"
            + "\n".join(f"- {lang}: {r}" for lang, reasons in feedback.items() for r in reasons[:5])
            + "\n"
        )
    return render(
        load_prompt(PROMPT_FOR_KIND.get(job.kind, "translate_user.txt")),
        source_name=lang_name(SOURCE_LANG),
        source_lang=SOURCE_LANG,
        targets=", ".join(f"{lang_name(lang)} ({lang})" for lang in langs),
        text=job.text,
        key_terms="\n".join(f"- {k}: {v}" for k, v in job.key_terms.items()) or "(none)",
        required_terms="\n".join(required) or "(none)",
        feedback=prompt_notes(job.text) + fb,
        tool_name=TRANSLATE_TOOL_NAME,
    )


# ----------------------------------------------------------------------------- run


@dataclass
class RunState:
    glossary: dict[str, dict[str, str]]
    translations: dict[str, dict[str, dict]]
    client: Any = None
    model_id: str | None = None
    region: str | None = None
    totals: bedrock.UsageTotals = field(default_factory=bedrock.UsageTotals)
    rejects: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    accepted: list[str] = field(default_factory=list)
    # Optional repair of a model text before the checks, e.g. putting in table labels that were
    # translated on their own (v2 build). Must not touch numbers or anything else.
    fix_text: Callable[[Job, str, str], str] | None = None


def _fill_missing_terms(raw: dict, job: Job, glossary: dict[str, str]) -> dict:
    """A reply without `key_terms` gets the glossary words when every term has one (they are
    checked against the text like any other term)."""
    if "key_terms" in raw or not job.key_terms or not all(t in glossary for t in job.key_terms):
        return raw
    return {**raw, "key_terms": [{"id": t, "text": glossary[t]} for t in job.key_terms]}


def translate_job(state: RunState, job: Job) -> dict[str, dict]:
    """Translate one item into job.langs; returns {lang: record} for the accepted languages."""
    accepted: dict[str, dict] = {}
    pending = list(job.langs)
    feedback: dict[str, list[str]] = {}
    for attempt in (1, 2):
        if not pending:
            break
        label = f"{job.item_id}#{attempt}"
        prompt = build_prompt(job, pending, state.glossary, feedback)
        try:
            data, usage = bedrock.converse_structured(
                prompt,
                TRANSLATE_TOOL_SCHEMA,
                tool_name=TRANSLATE_TOOL_NAME,
                tool_description=TRANSLATE_TOOL_DESCRIPTION,
                system=load_prompt("translate_system.txt"),
                client=state.client,
                model_id=state.model_id,
                region=state.region,
                max_tokens=TRANSLATE_MAX_TOKENS,
                temperature=0.0,
            )
            state.totals.add(usage, label)
            items = data.get("translations") if isinstance(data.get("translations"), list) else []
        except bedrock.StructuredOutputError as exc:
            if exc.usage:
                state.totals.add(exc.usage, label)
            items = []
            state.rejects.append({"call": label, "reasons": [str(exc)]})
        except bedrock.BedrockConfigError:
            raise
        except bedrock.BedrockError as exc:
            state.totals.failed_calls += 1
            state.failures.append({"item": job.item_id, "call": label, "error": str(exc)})
            log.error("%s: %s", label, exc)
            break

        by_lang: dict[str, dict] = {}
        for raw in items:
            if isinstance(raw, dict) and raw.get("lang") in pending:
                by_lang.setdefault(raw["lang"], raw)
        feedback = {}
        for lang in list(pending):
            raw = by_lang.get(lang)
            if raw is not None:
                raw = _fill_missing_terms(raw, job, state.glossary.get(lang, {}))
            if raw is None:
                problems = ["no translation returned for this language"]
            elif errs := list(_TRANSLATION_VALIDATOR.iter_errors(raw)):
                problems = [f"schema: {e.message}" for e in errs[:3]]
            else:
                tr = apply_glossary(raw, state.glossary.setdefault(lang, {}))
                if state.fix_text is not None:
                    tr["text"] = state.fix_text(job, lang, tr["text"])
                problems = check_translation(job, lang, tr, raw["key_terms"])
            if problems:
                feedback[lang] = problems
                state.rejects.append({"call": label, "lang": lang, "reasons": problems})
                continue
            for tid, word in tr["key_terms"].items():
                state.glossary[lang].setdefault(tid, word)
            accepted[lang] = {
                "source_lang": SOURCE_LANG,
                "source_hash": job.hash,
                "answer": job.answer,
                "text": tr["text"],
                "key_terms": {tid: tr["key_terms"][tid] for tid in job.key_terms},
                "model_id": bedrock.resolve_model_id(state.model_id),
            }
            pending.remove(lang)
    for lang in pending:
        log.warning("%s: %s translation rejected twice, skipped", job.item_id, lang)
    return accepted


def dry_run_report(jobs: list[Job], glossary: dict[str, dict[str, str]]) -> str:
    system_tokens = estimate_tokens(load_prompt("translate_system.txt"))
    schema_tokens = estimate_tokens(json.dumps(TRANSLATE_TOOL_SCHEMA))
    total_in = total_out = 0
    lines = ["item                    kind         langs        est. in  est. out"]
    for job in jobs:
        tin = (
            system_tokens
            + schema_tokens
            + estimate_tokens(build_prompt(job, job.langs, glossary))
            + 300
        )
        tout = 40 + len(job.langs) * (estimate_tokens(job.text) + 15 + 8 * len(job.key_terms))
        total_in, total_out = total_in + tin, total_out + tout
        lines.append(
            f"{job.item_id:<23} {job.kind:<12} {','.join(job.langs):<12} {tin:>7}  {tout:>8}"
        )
    lines.append(
        f"{len(jobs)} call(s) without retries; about {total_in} input + {total_out} output tokens."
    )
    return "\n".join(lines)


def run(args: argparse.Namespace, client: Any = None) -> int:
    content = load_json(args.content)
    q_path = Path(args.out_dir) / QUESTIONS_EN
    generated = load_json(q_path).get("questions", []) if q_path.exists() else []
    langs = [lang for lang in parse_lang_list(args.langs) if lang != SOURCE_LANG]
    existing = {lang: load_translations(args.out_dir, lang) for lang in langs}
    ids = set(parse_lang_list(args.ids)) if args.ids else None
    jobs = collect_jobs(
        content, generated, langs, existing, handwritten=args.handwritten, ids=ids, force=args.force
    )
    glossary = glossaries(content, existing, langs)
    if not jobs:
        print("Nothing to translate: every selected text is present and up to date.")
        return 0
    if args.dry_run:
        print(dry_run_report(jobs, glossary))
        if args.show_prompt:
            print("\n--- system ---\n" + load_prompt("translate_system.txt"))
            print("--- user ---\n" + build_prompt(jobs[0], jobs[0].langs, glossary))
        return 0
    try:
        bedrock.resolve_model_id(args.model_id)
    except bedrock.BedrockConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    state = RunState(
        glossary=glossary,
        translations=existing,
        client=client,
        model_id=args.model_id,
        region=args.region,
    )
    missing: dict[str, list[str]] = {}
    for job in jobs:
        done = translate_job(state, job)
        for lang, record in done.items():
            state.translations[lang][job.item_id] = record
            state.accepted.append(f"{job.item_id}:{lang}")
        for lang in done:
            save_translations(args.out_dir, lang, state.translations[lang])  # save progress
        if left := [lang for lang in job.langs if lang not in done]:
            missing[job.item_id] = left

    log_path = write_run_log(
        args.out_dir,
        "translate",
        {
            "kind": "translate",
            "model_id": bedrock.resolve_model_id(args.model_id),
            "langs": langs,
            "jobs": [{"item": j.item_id, "kind": j.kind, "langs": j.langs} for j in jobs],
            "accepted": state.accepted,
            "missing": missing,
            "rejects": state.rejects,
            "failures": state.failures,
            "usage": state.totals.as_dict(),
        },
    )
    t = state.totals
    print(
        f"accepted {len(state.accepted)} translation(s), rejected {len(state.rejects)}, "
        f"{t.calls} call(s), {t.input_tokens} input + {t.output_tokens} output tokens. "
        f"Log: {log_path}"
    )
    if missing:
        print(f"not translated: {missing} (run again to retry)", file=sys.stderr)
        return 2
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m pipeline.translate_content",
        description="Translate questions with Bedrock (validated in code, status machine).",
    )
    p.add_argument("--content", type=Path, default=DEFAULT_CONTENT)
    p.add_argument("--out-dir", type=Path, default=OUT_DIR)
    p.add_argument(
        "--langs",
        default=DEFAULT_LANGS,
        help=f"comma-separated target languages (default {DEFAULT_LANGS})",
    )
    p.add_argument(
        "--handwritten",
        action="store_true",
        help="also add missing languages to hand-written questions",
    )
    p.add_argument("--ids", default=None, help="comma-separated question ids to limit the run")
    p.add_argument(
        "--force", action="store_true", help="re-translate even if an up-to-date translation exists"
    )
    p.add_argument("--model-id", default=None, help="overrides BEDROCK_MODEL_ID")
    p.add_argument("--region", default=None, help="overrides AWS_REGION (default eu-central-1)")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="list the work and the token estimate; no Bedrock calls, no writes",
    )
    p.add_argument("--show-prompt", action="store_true", help="with --dry-run: print one prompt")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None, client: Any = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    return run(args, client=client)


if __name__ == "__main__":
    sys.exit(main())
