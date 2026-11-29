"""Where graph content comes from: concept lists per part and the source registry.

The registry is the only place licence and attribution text lives (content/graph.json
`sources`); concepts and questions point to it with `source_id`. The app shows it on one
credits page, never next to the learning content.
"""

from __future__ import annotations

from typing import Any

from pipeline.v3.common import (
    HIGH_SCHOOL_DOMAINS,
    SCHOOL_DOMAINS,
    SRC_COHERENCE,
    SRC_EDURISM,
    SRC_GSM8K,
    SRC_IM_68,
    SRC_IM_912,
    SRC_IM_K5,
    UNIVERSITY_GRAPH,
    read_json,
    slug,
)

SOURCES: list[dict[str, Any]] = [
    {
        "id": SRC_COHERENCE,
        "name": "Math Coherence Map (Learning Commons Knowledge Graph v1.17.0)",
        "url": "https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map",
        "license": "CC BY 4.0",
        "attribution": "Knowledge Graph is provided by Learning Commons under the CC BY-4.0 "
        "license. Learning Commons received learning progressions under CC0 from Student "
        "Achievement Partners. Common Core Mathematics standards provided by Common Good "
        "Learning Tools available at "
        "https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf. Common Core "
        "State Standards © NGA Center and CCSSO.",
        "note": "School concepts and their links. Short labels and translations are ours "
        "(written with AI); the official standard text is kept verbatim.",
    },
    {
        "id": SRC_EDURISM,
        "name": "Edurism",
        "url": "https://github.com/eduriism/edurism",
        "license": "CC BY 4.0",
        "attribution": "Written for Edurism with AI assistance; answers computed and checked "
        "in code.",
        "note": "Practice questions written for Edurism.",
    },
    {
        "id": SRC_IM_68,
        "name": "Illustrative Mathematics, IM 6–8 Math",
        "url": "https://im.kendallhunt.com/MS/",
        "license": "CC BY 4.0",
        "attribution": "IM 6–8 Math was originally developed by Open Up Resources and authored "
        "by Illustrative Mathematics®, copyright 2017-2019 by Open Up Resources, CC BY 4.0. "
        "Adaptations and updates copyright 2019 by Illustrative Mathematics, CC BY 4.0.",
        "note": "Some questions, adapted (shortened; answers computed in code).",
    },
    {
        "id": SRC_IM_912,
        "name": "Illustrative Mathematics, IM 9–12 Math",
        "url": "https://im.kendallhunt.com/HS/",
        "license": "CC BY 4.0",
        "attribution": "© 2019 Illustrative Mathematics®. Licensed under the Creative Commons "
        "Attribution 4.0 license.",
        "note": "Some questions, adapted.",
    },
    {
        "id": SRC_IM_K5,
        "name": "Illustrative Mathematics, IM K–5 Math",
        "url": "https://im.kendallhunt.com/k5/",
        "license": "CC BY 4.0",
        "attribution": "© 2021 Illustrative Mathematics®. Licensed under the Creative Commons "
        "Attribution 4.0 license.",
        "note": "Some questions, adapted.",
    },
    {
        "id": SRC_GSM8K,
        "name": "GSM8K (Grade School Math 8K)",
        "url": "https://github.com/openai/grade-school-math",
        "license": "MIT",
        "attribution": "Copyright (c) 2021 OpenAI.",
        "note": "Some word problems.",
    },
]
SOURCE_IDS = {s["id"] for s in SOURCES}


def school_areas() -> list[dict[str, Any]]:
    areas = [
        {"id": "school_" + slug(code), "level": "school", "title": {"en": title}}
        for code, title in SCHOOL_DOMAINS.items()
    ]
    areas += [
        {"id": "hs_" + slug(code), "level": "high_school", "title": {"en": title}}
        for code, title in HIGH_SCHOOL_DOMAINS.items()
    ]
    return areas


def university_part() -> tuple[list[dict], list[dict]]:
    data = read_json(UNIVERSITY_GRAPH, {"areas": [], "concepts": []})
    areas = [
        {"id": a["id"], "level": "university", "title": {"en": a["title"]}} for a in data["areas"]
    ]
    concepts = [
        {
            **c,
            "translation_status": {"en": "human"},
            "source_id": SRC_EDURISM,
        }
        for c in data["concepts"]
    ]
    return areas, concepts


def all_concepts() -> list[dict[str, Any]]:
    """School and university concepts (English), in graph order, near-duplicates merged."""
    from pipeline.v3.graph_school import school_concepts
    from pipeline.v3.prune import apply_merges

    return apply_merges([*school_concepts(), *university_part()[1]])


def all_areas() -> list[dict[str, Any]]:
    return [*school_areas(), *university_part()[0]]
