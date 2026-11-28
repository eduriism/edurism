"""Parity traces: run every case of a parity_cases file and write one trace JSON per case.

CLI (from ``backend/``)::

    python -m engine.trace tests/fixtures/parity_cases.json <out_dir> [--content PATH]

Mirrors ``npx tsx frontend/scripts/export-traces.ts <cases> <out_dir>`` (F6).

Cases file format::

    {"content": "backend/tests/fixtures/engine_content.json",   # repo-root relative (or absolute)
     "cases": [{"id": "c01", "seed": 7, "entry_id": "entry_derivative", "think_lang": "en",
                "class_lang": "de", "learner": {"root": "frac_add", "lang_barrier": false}}]}

Each trace is written to ``<out_dir>/<case id>.json`` in the BUILD_PLAN 1.3 trace format
(UTF-8, 2-space indent, keys in spec order, floats at full precision).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from engine.simulate import run_diagnosis

REPO_ROOT = Path(__file__).resolve().parents[2]


def resolve_content_path(cases_doc: dict[str, Any], override: str | Path | None = None) -> Path:
    """``override`` (resolved against the cwd) wins; else the cases file's ``content`` field,
    resolved against the repo root."""
    if override is not None:
        return Path(override).resolve()
    raw = cases_doc.get("content")
    if not raw:
        raise ValueError("cases file has no 'content' path; pass --content")
    p = Path(raw)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def trace_cases(content: dict[str, Any], cases: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Return ``{case_id: trace}`` in case order."""
    traces: dict[str, dict[str, Any]] = {}
    for case in cases:
        cid = case["id"]
        if cid in traces:
            raise ValueError(f"duplicate case id {cid!r}")
        traces[cid] = run_diagnosis(content, case)
    return traces


def dump_trace(trace: dict[str, Any]) -> str:
    return json.dumps(trace, ensure_ascii=False, indent=2) + "\n"


def write_traces(
    cases_path: str | Path, out_dir: str | Path, content_path: str | Path | None = None
) -> list[Path]:
    doc = load_json(cases_path)
    content = load_json(resolve_content_path(doc, content_path))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for cid, trace in trace_cases(content, doc["cases"]).items():
        path = out / f"{cid}.json"
        path.write_text(dump_trace(trace), encoding="utf-8", newline="\n")
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Write Edurism engine parity traces.")
    ap.add_argument("cases", help="parity cases JSON (e.g. tests/fixtures/parity_cases.json)")
    ap.add_argument("out_dir", help="directory for <case id>.json traces")
    ap.add_argument("--content", help="content.json to use instead of the cases file's 'content'")
    args = ap.parse_args(argv)
    written = write_traces(args.cases, args.out_dir, args.content)
    print(f"wrote {len(written)} traces to {args.out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
