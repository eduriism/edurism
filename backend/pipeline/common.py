"""Shared helpers for the content pipeline (generate -> translate -> build).

Kept free of sympy/jsonschema so any pipeline module can import it cheaply.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
DEFAULT_CONTENT = REPO_DIR / "content" / "content.json"
OUT_DIR = Path(__file__).resolve().parent / "out"
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
QUESTIONS_EN = "questions_en.json"
TRANSLATIONS_DIR = "translations"
LOGS_DIR = "logs"

# Generated question ids end in _g<N>; anything else is hand-written and never overwritten.
GENERATED_ID = re.compile(r"^(?P<concept>[a-z][a-z0-9_]*)_g(?P<n>[1-9][0-9]*)$")

# Canonical language order inside text maps (matches content/content.json), then alphabetical.
LANG_ORDER = ("de", "en", "tr", "es")

LANG_NAMES = {
    "ar": "Arabic", "de": "German", "en": "English", "es": "Spanish", "fa": "Persian",
    "fr": "French", "it": "Italian", "pl": "Polish", "pt": "Portuguese", "ru": "Russian",
    "tr": "Turkish", "uk": "Ukrainian", "ur": "Urdu",
}  # fmt: skip

REVIEWED_STATUSES = frozenset({"human", "reviewed"})


def is_generated_id(qid: str) -> bool:
    return GENERATED_ID.match(qid) is not None


def lang_sort_key(lang: str) -> tuple[int, str]:
    return (LANG_ORDER.index(lang) if lang in LANG_ORDER else len(LANG_ORDER), lang)


def ordered_langs(langs: Any) -> list[str]:
    return sorted(langs, key=lang_sort_key)


def lang_name(lang: str) -> str:
    return LANG_NAMES.get(lang.split("-")[0], lang)


def parse_lang_list(value: str) -> list[str]:
    return [x.strip() for x in value.split(",") if x.strip()]


# --------------------------------------------------------------------------- JSON IO


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dumps_stable(data: Any) -> str:
    """The one JSON format the pipeline writes: 2-space indent, UTF-8, trailing newline."""
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def write_json(path: Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(dumps_stable(data).encode("utf-8"))
    tmp.replace(path)


def utc_stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def write_run_log(out_dir: Path, kind: str, log: dict) -> Path:
    path = Path(out_dir) / LOGS_DIR / f"{kind}-{utc_stamp()}.json"
    write_json(path, log)
    return path


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )


# --------------------------------------------------------------------------- content helpers


def repair_exercise_ids(content: dict) -> set[str]:
    return {
        ex for r in content.get("repairs", []) for s in r.get("steps", []) for ex in s["exercises"]
    }


def diagnosis_counts(content: dict, extra_questions: list[dict] = ()) -> dict[str, int]:
    """Diagnosis questions per concept. Repair exercises are not diagnosis actions (COORD.md)."""
    repairs = repair_exercise_ids(content)
    counts = {c["id"]: 0 for c in content["concepts"]}
    seen: set[str] = set()
    for q in [*content.get("questions", []), *extra_questions]:
        if q["id"] in repairs or q["id"] in seen:
            continue
        seen.add(q["id"])
        counts[q["concept"]] = counts.get(q["concept"], 0) + 1
    return counts


def all_items(content: dict) -> list[dict]:
    return [*content.get("questions", []), *content.get("entries", [])]


def glossary_for(items: list[dict], lang: str) -> dict[str, str]:
    """Key-term id -> text in `lang`; first one wins (the validator wants one text per id)."""
    out: dict[str, str] = {}
    for item in items:
        for term in item.get("key_terms", []):
            text = term.get("text", {}).get(lang)
            if text and term["id"] not in out:
                out[term["id"]] = text
    return out


def term_in_text(term: str, text: str) -> bool:
    """Lenient presence check: the term's stem (allowing inflection endings) appears in the text."""
    t, s = term.casefold().strip(), text.casefold()
    if not t:
        return False
    if t in s:
        return True
    stem = t[: max(4, len(t) - 3)]
    return len(stem) >= 4 and stem in s


def render(template: str, **values: str) -> str:
    """Fill {{name}} placeholders. LaTeX braces and $ in templates/values are left alone."""
    out = template
    for key, value in values.items():
        out = out.replace("{{" + key + "}}", value)
    leftover = re.findall(r"\{\{[a-z_]+\}\}", out)
    if leftover:
        raise KeyError(f"unfilled prompt placeholders: {leftover}")
    return out


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def estimate_tokens(text: str) -> int:
    """Rough token estimate (about 4 characters per token for English prompts with JSON)."""
    return max(1, round(len(text) / 4))


def source_hash(text: str, key_terms: dict[str, str], answer: str) -> str:
    """Fingerprint of a translation source; a translation is stale once this changes."""
    blob = json.dumps(
        {"text": text, "key_terms": key_terms, "answer": answer}, ensure_ascii=False, sort_keys=True
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
