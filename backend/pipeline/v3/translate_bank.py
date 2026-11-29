"""Translate the graph labels and the question bank into the prepared languages (de, tr, es).

    python -m pipeline.v3.translate_bank                 # everything missing, all languages
    python -m pipeline.v3.translate_bank --langs de --only bank

Batched: one Bedrock call per (concept, language) for that concept's questions, and one call
per 30 labels (concept names and statements, area and level titles, example problems). Every
translation is checked in code with app.text_checks.translation_problems (same numbers, same
$...$ maths, key terms present, the answer not given away); a rejected item is retried once
alone with the reasons and otherwise left untranslated (the app then shows English or asks
POST /translate). Status of every translation: machine.

Questions are written back into content/bank/<concept>.json; labels go to
content/sources/translations/<lang>.json keyed with a hash of the English text, so a changed
source is translated again and nothing else is.
"""

from __future__ import annotations

import argparse
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from app.text_checks import decimal_separator, prompt_notes, translation_problems
from pipeline.common import lang_name
from pipeline.v3.build import source_hash
from pipeline.v3.common import (
    BANK_DIR,
    EXAMPLES,
    LEVELS,
    LLM,
    TARGET_LANGS,
    TRANSLATIONS,
    read_json,
    write_json,
)
from pipeline.v3.sources import all_areas, all_concepts

SYSTEM = (
    "You translate short maths texts for a learning app used by pupils and students who are "
    "still learning the language. Translate faithfully into natural, simple language as a "
    "teacher in that country would say it. Keep every number, every $...$ maths segment exactly "
    "as in the source (you may translate words inside \\text{...}), and keep placeholders, "
    "names and units consistent. Never add hints or the answer. Key terms: give the word used "
    "for that term in your translated text, exactly as it appears there."
)
ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "text": {"type": "string"},
                    "key_terms": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "text": {"type": "string"},
                            },
                            "required": ["id", "text"],
                        },
                    },
                },
                "required": ["id", "text"],
            },
        }
    },
    "required": ["items"],
}

_file_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock(name: str) -> threading.Lock:
    with _locks_guard:
        return _file_locks.setdefault(name, threading.Lock())


def _prompt(lang: str, items: list[dict], feedback: str = "") -> str:
    sep = "a comma" if decimal_separator(lang) == "," else "a dot"
    blocks = []
    for it in items:
        terms = "; ".join(f"{t['id']}={t['text']}" for t in it.get("terms", [])) or "none"
        blocks.append(f"[{it['id']}]\n{it['text']}\nkey terms: {terms}")
    notes = "".join(sorted({prompt_notes(it["text"]) for it in items}))
    return (
        f"Translate each item from English into {lang_name(lang)} ({lang}). Outside $...$ use "
        f"{sep} as the decimal separator. Return every id once.\n{notes}\n"
        + ("\n".join(blocks))
        + (f"\n\nA previous translation was rejected:\n{feedback}" if feedback else "")
    )


def _check(item: dict, lang: str, got: dict) -> tuple[dict | None, list[str]]:
    text = str(got.get("text", "")).strip()
    terms_in = {
        str(t.get("id")): str(t.get("text", "")).strip() for t in got.get("key_terms") or []
    }
    src_terms = {t["id"]: t["text"] for t in item.get("terms", [])}
    term_ids = [t for t in terms_in if t in src_terms] if src_terms else []
    if src_terms and set(term_ids) != set(src_terms):
        return None, [f"key terms must be exactly {sorted(src_terms)}"]
    problems = translation_problems(
        item["text"],
        src_terms,
        lang,
        text,
        term_ids,
        {k: terms_in[k] for k in term_ids},
        answer=item.get("answer"),
    )
    if problems:
        return None, problems
    return {"text": text, "terms": {k: terms_in[k] for k in term_ids}}, []


def translate_items(llm: LLM, lang: str, items: list[dict]) -> dict[str, dict]:
    """id -> {"text", "terms"} for every item that passed the checks (one retry alone)."""
    out: dict[str, dict] = {}
    if not items:
        return out
    data = llm(
        _prompt(lang, items),
        ITEM_SCHEMA,
        tool="submit_translations",
        system=SYSTEM,
        max_tokens=8000,
        label=f"tr-{lang}",
    )
    got = {str(x.get("id")): x for x in data.get("items") or []}
    retry: list[tuple[dict, list[str]]] = []
    for it in items:
        res, problems = _check(it, lang, got.get(it["id"], {}))
        if res:
            out[it["id"]] = res
        else:
            retry.append((it, problems or ["missing"]))
    for it, problems in retry:
        try:
            data = llm(
                _prompt(lang, [it], "\n".join(f"- {p}" for p in problems[:5])),
                ITEM_SCHEMA,
                tool="submit_translations",
                system=SYSTEM,
                max_tokens=3000,
                label=f"tr-{lang}-retry",
            )
        except Exception:  # noqa: BLE001
            continue
        first = next(iter(data.get("items") or []), {})
        res, _ = _check(it, lang, first)
        if res:
            out[it["id"]] = res
    return out


# ------------------------------------------------------------------------------------ bank


def translate_concept_bank(llm: LLM, concept: str, langs: list[str]) -> int:
    path = BANK_DIR / f"{concept}.json"
    with _lock(str(path)):
        data = read_json(path)
    n = 0
    for lang in langs:
        todo = [q for q in data["questions"] if lang not in q["text"]]
        items = [
            {
                "id": q["id"],
                "text": q["text"]["en"],
                "answer": q["answer"],
                "terms": [{"id": t["id"], "text": t["text"]["en"]} for t in q["key_terms"]],
            }
            for q in todo
        ]
        res = translate_items(llm, lang, items)
        for q in todo:
            r = res.get(q["id"])
            if not r:
                continue
            q["text"][lang] = r["text"]
            for t in q["key_terms"]:
                t["text"][lang] = r["terms"][t["id"]]
            q["translation_status"][lang] = "machine"
            n += 1
    with _lock(str(path)):
        write_json(path, data)
    return n


# ---------------------------------------------------------------------------------- labels


def label_items() -> list[dict]:
    items: list[dict] = []
    for c in all_concepts():
        items.append({"id": f"concept:{c['id']}:name", "text": c["name"]["en"]})
        items.append({"id": f"concept:{c['id']}:statement", "text": c["statement"]["en"]})
    for a in all_areas():
        items.append({"id": f"area:{a['id']}", "text": a["title"]["en"]})
    for lid, title in LEVELS.items():
        items.append({"id": f"level:{lid}", "text": title})
    for ex in read_json(EXAMPLES, []) or []:
        items.append({"id": f"example:{ex['id']}", "text": ex["text"]})
    return items


def translate_labels(llm: LLM, langs: list[str], workers: int) -> None:
    items = label_items()
    for lang in langs:
        path = TRANSLATIONS / f"{lang}.json"
        store: dict[str, dict] = read_json(path, {}) or {}
        todo = [
            it for it in items if store.get(it["id"], {}).get("hash") != source_hash(it["text"])
        ]
        chunks = [todo[i : i + 30] for i in range(0, len(todo), 30)]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for res in pool.map(translate_items, [llm] * len(chunks), [lang] * len(chunks), chunks):
                for it in todo:
                    if it["id"] in res:
                        store[it["id"]] = {
                            "hash": source_hash(it["text"]),
                            "text": res[it["id"]]["text"],
                        }
        write_json(path, dict(sorted(store.items())))
        print(
            f"labels {lang}: {sum(1 for it in items if it['id'] in store)}/{len(items)}",
            file=sys.stderr,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--langs", default=",".join(TARGET_LANGS))
    parser.add_argument("--only", choices=["bank", "labels"])
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args(argv)
    langs = [x for x in args.langs.split(",") if x]
    llm = LLM()
    if args.only != "bank":
        translate_labels(llm, langs, args.workers)
    if args.only != "labels":
        concepts = sorted(
            p.stem
            for p in BANK_DIR.glob("*.json")
            if any(
                lang not in q["text"] for q in read_json(p).get("questions", []) for lang in langs
            )
        )
        print(f"bank: {len(concepts)} concepts to translate", file=sys.stderr)
        done = 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {pool.submit(translate_concept_bank, llm, c, langs): c for c in concepts}
            for fut in as_completed(futs):
                try:
                    n = fut.result()
                except Exception as exc:  # noqa: BLE001
                    print(f"bank: {futs[fut]} failed: {exc}", file=sys.stderr)
                    continue
                done += 1
                print(
                    f"bank: [{done}/{len(concepts)}] {futs[fut]}: {n} translations", file=sys.stderr
                )
    print(f"tokens {llm.totals.as_dict()['total_tokens']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
