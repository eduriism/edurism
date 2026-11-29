"""Draft the university part of the concept graph with AI (one Bedrock call per area).

    python -m pipeline.v3.draft_university            # drafts missing areas
    python -m pipeline.v3.draft_university --redo uni_linear_algebra

Writes content/sources/university_graph.json. Each concept carries `review: "ai_draft"` until a
tutor changes it to "reviewed". Concepts may build on concepts of earlier university areas and
on high-school standards of the Coherence Map ("bridges"); every link is checked in code: the
target must exist and the graph must stay acyclic. A draft that fails the checks is retried
once with the reasons; if it still fails the area is left out (nothing invented is kept).
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

from pipeline.v3.common import LLM, UNIVERSITY_GRAPH, read_json, slug, write_json
from pipeline.v3.graph_school import school_concepts

AREAS: list[dict[str, str]] = [
    {
        "id": "uni_calculus_1",
        "title": "Calculus: limits and derivatives",
        "scope": "limits, continuity, the derivative as a limit, differentiation rules (power, "
        "product, quotient, chain), derivatives of exponential, logarithmic and trigonometric "
        "functions, implicit differentiation, tangent lines, increasing/decreasing, extrema, "
        "optimisation, L'Hopital's rule",
    },
    {
        "id": "uni_calculus_2",
        "title": "Calculus: integrals and series",
        "scope": "antiderivatives, Riemann sums, the definite integral, the fundamental theorem "
        "of calculus, substitution, integration by parts, partial fractions, area between "
        "curves, volumes of revolution, improper integrals, sequences, geometric series, "
        "convergence tests, Taylor polynomials",
    },
    {
        "id": "uni_linear_algebra",
        "title": "Linear algebra",
        "scope": "vectors, dot product, systems of linear equations, Gaussian elimination, "
        "matrix operations, matrix inverse, determinants, linear independence, span and basis, "
        "rank, linear maps, eigenvalues and eigenvectors, diagonalisation, orthogonality",
    },
    {
        "id": "uni_probability_statistics",
        "title": "Probability and statistics",
        "scope": "counting (permutations, combinations), probability axioms, conditional "
        "probability, Bayes' theorem, independence, discrete random variables, expected value, "
        "variance, binomial distribution, Poisson distribution, normal distribution, "
        "standardising, central limit theorem, confidence intervals, hypothesis tests",
    },
    {
        "id": "uni_discrete_math",
        "title": "Discrete mathematics",
        "scope": "propositional logic, truth tables, sets and set operations, functions and "
        "relations, proof by induction, modular arithmetic, greatest common divisor and the "
        "Euclidean algorithm, recurrence relations, basic graph theory (degrees, paths, trees)",
    },
]

SYSTEM = (
    "You design prerequisite maps for first-year university mathematics, for a learning app "
    "that finds which earlier concept a student's understanding broke at. A concept is one "
    "skill a student can be tested on with short questions. A prerequisite link A -> B means "
    "'being good at A supports success in B'; add a link only when it is a genuine, direct "
    "dependency taught in standard first-year courses. Use plain English."
)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "concepts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "snake_case, unique in this area"},
                    "name": {"type": "string", "description": "3 to 8 words, sentence case"},
                    "statement": {
                        "type": "string",
                        "description": "one sentence: what a student who masters it can do",
                    },
                    "prereqs": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "keys of this area, or ids of earlier university areas",
                    },
                    "school_prereqs": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "ids from the high-school list (bridges)",
                    },
                },
                "required": ["key", "name", "statement", "prereqs", "school_prereqs"],
            },
        }
    },
    "required": ["concepts"],
}


def _prompt(area: dict[str, str], earlier: list[dict], school: list[dict], feedback: str) -> str:
    hs = "\n".join(f"- {c['id']}: {c['name']['en']}" for c in school)
    prev = "\n".join(f"- {c['id']}: {c['name']['en']}" for c in earlier) or "(none)"
    return (
        f"Area: {area['title']}\nScope: {area['scope']}\n\n"
        "Draft 12 to 16 concepts for this area, ordered from foundational to advanced. "
        "Every concept except the first few must have at least one prerequisite. Concepts that "
        "rest on high-school knowledge name it in school_prereqs (1 to 3 ids from the list "
        "below, only the most direct ones). Links to concepts of earlier university areas go in "
        "prereqs using their ids.\n\n"
        f"Earlier university areas:\n{prev}\n\nHigh-school standards (id: label):\n{hs}\n"
        + (f"\nYour previous draft was rejected:\n{feedback}\nFix every point." if feedback else "")
    )


def _check(
    area_id: str, draft: dict, known: dict[str, dict], school_ids: set[str]
) -> tuple[list[dict], list[str]]:
    problems: list[str] = []
    items = draft.get("concepts") or []
    if not 8 <= len(items) <= 20:
        problems.append(f"expected 12-16 concepts, got {len(items)}")
    keys: dict[str, str] = {}
    for item in items:
        key = slug(str(item.get("key", "")))
        if not key or key in keys:
            problems.append(f"missing or duplicate key {item.get('key')!r}")
            continue
        keys[key] = f"{area_id}__{key}"
    concepts: list[dict] = []
    for item in items:
        key = slug(str(item.get("key", "")))
        if key not in keys:
            continue
        cid = keys[key]
        prereqs: list[str] = []
        for p in item.get("prereqs") or []:
            p = str(p)
            ref = keys.get(slug(p)) or (p if p in known else None)
            if ref is None:
                problems.append(f"{key}: unknown prerequisite {p!r}")
            elif ref != cid:
                prereqs.append(ref)
        for p in item.get("school_prereqs") or []:
            if p in school_ids:
                prereqs.append(p)
            else:
                problems.append(f"{key}: unknown high-school id {p!r}")
        name = str(item.get("name", "")).strip().rstrip(".")
        statement = str(item.get("statement", "")).strip()
        if not 2 <= len(name.split()) <= 10:
            problems.append(f"{key}: name must have 3-8 words")
        if not statement:
            problems.append(f"{key}: empty statement")
        concepts.append(
            {
                "id": cid,
                "level": "university",
                "area": area_id,
                "prereqs": sorted(set(prereqs)),
                "name": {"en": name},
                "statement": {"en": statement},
                "review": "ai_draft",
            }
        )
    # acyclic inside the area (links to earlier areas/school can't close a cycle)
    graph = {c["id"]: [p for p in c["prereqs"] if p.startswith(area_id + "__")] for c in concepts}
    state: dict[str, int] = {}

    def visit(n: str) -> bool:
        if state.get(n) == 1:
            return False
        if state.get(n) == 2:
            return True
        state[n] = 1
        ok = all(visit(p) for p in graph.get(n, []))
        state[n] = 2
        return ok

    if not all(visit(n) for n in graph):
        problems.append("the prerequisite links form a cycle")
    return concepts, problems


def draft(llm: LLM, redo: set[str]) -> dict:
    existing = read_json(UNIVERSITY_GRAPH, {"areas": [], "concepts": []})
    school = [c for c in school_concepts() if c["level"] == "high_school"]
    school_ids = {c["id"] for c in school}
    areas_out: list[dict] = []
    concepts_out: list[dict] = []
    for area in AREAS:
        kept = [c for c in existing["concepts"] if c["area"] == area["id"]]
        if kept and area["id"] not in redo:
            areas_out.append({"id": area["id"], "level": "university", "title": area["title"]})
            concepts_out.extend(kept)
            continue
        known = {c["id"]: c for c in concepts_out}
        feedback = ""
        got: list[dict] = []
        for attempt in range(2):
            data = llm(
                _prompt(area, concepts_out, school, feedback),
                SCHEMA,
                tool="submit_concepts",
                system=SYSTEM,
                max_tokens=6000,
                label=area["id"],
            )
            got, problems = _check(area["id"], data, known, school_ids)
            if not problems:
                break
            feedback = "\n".join(f"- {p}" for p in problems)
            print(f"{area['id']}: attempt {attempt + 1} rejected:\n{feedback}", file=sys.stderr)
            got = []
        if got:
            areas_out.append({"id": area["id"], "level": "university", "title": area["title"]})
            concepts_out.extend(got)
            print(f"{area['id']}: {len(got)} concepts", file=sys.stderr)
    out = {
        "note": "AI-drafted university concept map (Edurism). review: ai_draft until a tutor "
        "checks a concept and sets it to reviewed.",
        "areas": areas_out,
        "concepts": concepts_out,
    }
    write_json(UNIVERSITY_GRAPH, out)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--redo", action="append", default=[], help="area id to draft again")
    args = parser.parse_args(argv)
    draft(LLM(), set(args.redo))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
