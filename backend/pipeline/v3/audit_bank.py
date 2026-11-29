"""Audit the existing bank for badly worded questions and drop them (one Bedrock call per concept).

    python -m pipeline.v3.audit_bank                 # all concepts
    python -m pipeline.v3.audit_bank --ids <concept id> --dry-run

Catches what the code checks can't: drafting left in the text ("X is not used here. Instead,
..."), self-contradictions, two questions in one, ambiguous wording, or text that doesn't make
sense on its own. The English text is judged; a dropped question loses its translations too.
Imported (curated) questions are never dropped, only reported. Every drop is listed on stderr
and in content/sources/audit_log.json (id, reason), so it can be reviewed.
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from pipeline.v3.common import BANK_DIR, LLM, SOURCES_DIR, read_json, write_json

SYSTEM = """You proofread practice questions for a maths learning app. For each numbered \
question decide if it is publishable as it stands: one finished question a learner can answer \
from the text alone, with exactly one numeric answer, in clear plain language. Reject it if it \
contains drafting or self-correction (e.g. "X is not used here. Instead, ..."), contradicts \
itself, asks two things, is ambiguous, has broken or garbled maths, or makes no sense on its \
own. Do not reject for style alone. You do not need to solve the questions."""

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "ok": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": ["n", "ok"],
            },
        }
    },
    "required": ["verdicts"],
}

CONFIRM = (
    " Reject only if you can name the concrete defect in that question; if it is answerable "
    "with one number as written, it is ok."
)

AUDIT_LOG = SOURCES_DIR / "audit_log.json"


def audit_concept(llm: LLM, concept: str, dry_run: bool) -> list[dict]:
    path = BANK_DIR / f"{concept}.json"
    data = read_json(path)
    questions = data.get("questions", [])
    if not questions:
        return []
    listing = "\n".join(f"{i}. {q['text']['en']}" for i, q in enumerate(questions))
    out = llm(
        f"Questions:\n{listing}",
        SCHEMA,
        tool="submit_verdicts",
        system=SYSTEM,
        max_tokens=2000,
        label="audit",
    )
    flagged = {
        v.get("n"): str(v.get("reason", ""))
        for v in out.get("verdicts") or []
        if isinstance(v, dict) and v.get("ok") is False and v.get("n") in range(len(questions))
    }
    # Confirmation: the flagged ones again, alone. Dropped only if rejected twice (the first
    # pass alone also rejects questions it then calls fine in its own reason).
    bad: dict[int, str] = {}
    if flagged:
        order = sorted(flagged)
        listing2 = "\n".join(f"{k}. {questions[i]['text']['en']}" for k, i in enumerate(order))
        again = llm(
            f"Questions:\n{listing2}",
            SCHEMA,
            tool="submit_verdicts",
            system=SYSTEM + CONFIRM,
            max_tokens=1500,
            label="audit-confirm",
        )
        for v in again.get("verdicts") or []:
            k = v.get("n") if isinstance(v, dict) else None
            if isinstance(k, int) and 0 <= k < len(order) and v.get("ok") is False:
                bad[order[k]] = str(v.get("reason", "")) or flagged[order[k]]
    dropped = [
        {
            "id": q["id"],
            "text": q["text"]["en"],
            "reason": bad[i],
            "kept": q.get("origin") == "imported",
        }
        for i, q in enumerate(questions)
        if i in bad
    ]
    drop_ids = {d["id"] for d in dropped if not d["kept"]}
    if drop_ids and not dry_run:
        data["questions"] = [q for q in questions if q["id"] not in drop_ids]
        write_json(path, data)
    return dropped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--ids", action="append", default=[])
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--fresh", action="store_true", help="start a new audit log")
    args = parser.parse_args(argv)
    concepts = args.ids or sorted(p.stem for p in BANK_DIR.glob("*.json"))
    llm = LLM()
    log: list[dict] = [] if args.fresh else (read_json(AUDIT_LOG, []) or [])
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(audit_concept, llm, c, args.dry_run): c for c in concepts}
        for fut in as_completed(futs):
            try:
                found = fut.result()
            except Exception as exc:  # noqa: BLE001
                print(f"audit: {futs[fut]} failed: {exc}", file=sys.stderr)
                continue
            for d in found:
                verb = "kept (imported)" if d["kept"] else "dropped"
                print(
                    f"audit: {verb} {d['id']}: {d['reason']} | {d['text'][:120]}", file=sys.stderr
                )
            log += found
    if not args.dry_run:
        write_json(AUDIT_LOG, log)
    n = sum(1 for d in log if not d["kept"])
    print(
        f"audit: {n} dropped in total; tokens {llm.totals.as_dict()['total_tokens']}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
