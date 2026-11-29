"""Shared paths, tables and helpers for the v3 content pipeline."""

from __future__ import annotations

import json
import logging
import re
import threading
from pathlib import Path
from typing import Any

from pipeline import bedrock

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent
CONTENT_DIR = REPO_DIR / "content"
SOURCES_DIR = CONTENT_DIR / "sources"
BANK_DIR = CONTENT_DIR / "bank"
GRAPH_PATH = CONTENT_DIR / "graph.json"
COHERENCE_MAP = SOURCES_DIR / "coherence_map_full.jsonl"
SCHOOL_LABELS = SOURCES_DIR / "school_labels.json"
UNIVERSITY_GRAPH = SOURCES_DIR / "university_graph.json"
EXAMPLES = SOURCES_DIR / "examples.json"
TRANSLATIONS = SOURCES_DIR / "translations"

CONTRACT_VERSION = "3.0"
#: Languages every learner-facing text is prepared in (the class language must be one of them).
PREPARED_LANGS = ("de", "en", "tr", "es")
TARGET_LANGS = ("de", "tr", "es")
#: A concept is offered (start point or diagnosis step) only with at least this many questions.
MIN_QUESTIONS = 2

LEVELS: dict[str, str] = {
    "school": "School (up to grade 8)",
    "high_school": "High school",
    "university": "University",
}

# Common Core domains (grades K-8 by domain code; high school by conceptual category + domain).
SCHOOL_DOMAINS: dict[str, str] = {
    "CC": "Counting and cardinality",
    "OA": "Operations and algebraic thinking",
    "NBT": "Place value and whole-number operations",
    "NF": "Fractions",
    "MD": "Measurement and data",
    "G": "Geometry",
    "RP": "Ratios and proportional relationships",
    "NS": "The number system",
    "EE": "Expressions and equations",
    "F": "Functions",
    "SP": "Statistics and probability",
}
HIGH_SCHOOL_DOMAINS: dict[str, str] = {
    "N-RN": "Real numbers, roots and powers",
    "N-Q": "Quantities and units",
    "N-CN": "Complex numbers",
    "N-VM": "Vectors and matrices",
    "A-SSE": "Structure of expressions",
    "A-APR": "Polynomials and rational expressions",
    "A-CED": "Creating equations",
    "A-REI": "Solving equations and inequalities",
    "F-IF": "Interpreting functions",
    "F-BF": "Building functions",
    "F-LE": "Linear, quadratic and exponential models",
    "F-TF": "Trigonometric functions",
    "G-CO": "Congruence and transformations",
    "G-SRT": "Similarity, right triangles and trigonometry",
    "G-C": "Circles",
    "G-GPE": "Coordinate geometry",
    "G-GMD": "Geometric measurement",
    "G-MG": "Modelling with geometry",
    "S-ID": "Describing data",
    "S-IC": "Statistical inference",
    "S-CP": "Conditional probability",
    "S-MD": "Probability and decisions",
}

#: The source registry ids used by the pipeline (full records: build.SOURCES).
SRC_COHERENCE = "coherence_map"
SRC_EDURISM = "edurism"
SRC_IM_68 = "im_6_8"
SRC_IM_912 = "im_9_12"
SRC_IM_K5 = "im_k_5"
SRC_GSM8K = "gsm8k"

log = logging.getLogger("pipeline.v3")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def school_concept_id(code: str) -> str:
    """`ccss_` + the statement code lowercased, every non-alphanumeric run replaced by `_`."""
    return "ccss_" + re.sub(r"[^a-z0-9]+", "_", code.lower())


def school_area(code: str) -> tuple[str, str, str]:
    """(level, area id, English area title) for a Common Core statement code."""
    if code.startswith("HS"):
        # e.g. HSS-CP.A.3 -> S-CP ; HSA-REI.B.3 -> A-REI ; HSF-IF.C.7.a -> F-IF
        domain = code[2:].split(".", 1)[0]
        title = HIGH_SCHOOL_DOMAINS.get(domain)
        if title is None:
            raise ValueError(f"unknown high-school domain in {code}")
        return "high_school", "hs_" + slug(domain), title
    domain = code.split(".")[1]
    title = SCHOOL_DOMAINS.get(domain)
    if title is None:
        raise ValueError(f"unknown K-8 domain in {code}")
    return "school", "school_" + slug(domain), title


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any, *, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        if compact
        else json.dumps(data, ensure_ascii=False, indent=2)
    )
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


class LLM:
    """Thread-safe wrapper around `bedrock.converse_structured` that totals token usage."""

    def __init__(self, client: Any = None, model_id: str | None = None) -> None:
        self.client = client
        self.model_id = model_id
        self.totals = bedrock.UsageTotals()
        self._lock = threading.Lock()

    def __call__(
        self,
        prompt: str,
        schema: dict,
        *,
        tool: str,
        system: str,
        max_tokens: int = 4000,
        label: str = "",
    ) -> dict:
        client = self.client if self.client is not None else bedrock.get_client()
        data, usage = bedrock.converse_structured(
            prompt,
            schema,
            tool_name=tool,
            system=system,
            client=client,
            model_id=self.model_id,
            max_tokens=max_tokens,
        )
        with self._lock:
            self.totals.add(usage, label)
        return data
