"""Read-only access to content/graph.json (data contract v3): levels, areas and concepts.

Used by POST /intake to place a learner's problem in the graph. Loaded once per process.
Never imports the pipeline (jsonschema/sympy are not in the Lambda).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends

from app.config import Settings, get_settings


class GraphNotFoundError(RuntimeError):
    """content/graph.json is missing or unreadable."""


class GraphStore:
    def __init__(self, graph: Mapping[str, Any]) -> None:
        self.version: str = graph["version"]
        self.min_questions: int = int(graph.get("min_questions", 2))
        self.areas: dict[str, dict[str, Any]] = {a["id"]: a for a in graph["areas"]}
        self.concepts: dict[str, dict[str, Any]] = {c["id"]: c for c in graph["concepts"]}
        self.by_area: dict[str, list[dict[str, Any]]] = {}
        for c in graph["concepts"]:
            self.by_area.setdefault(c["area"], []).append(c)
        self._closure: dict[str, frozenset[str]] = {}

    @classmethod
    def from_path(cls, path: Path) -> GraphStore:
        try:
            return cls(json.loads(path.read_text(encoding="utf-8")))
        except FileNotFoundError as exc:
            raise GraphNotFoundError(f"Graph file not found: {path}") from exc
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise GraphNotFoundError(f"Graph file is not valid graph JSON: {path}") from exc

    def covered(self, concept_id: str) -> bool:
        c = self.concepts.get(concept_id)
        return c is not None and int(c.get("questions", 0)) >= self.min_questions

    def ancestors(self, concept_id: str) -> frozenset[str]:
        """All transitive prerequisites (not the concept itself)."""
        if concept_id in self._closure:
            return self._closure[concept_id]
        seen: set[str] = set()
        stack = list(self.concepts.get(concept_id, {}).get("prereqs", []))
        while stack:
            cid = stack.pop()
            if cid in seen:
                continue
            seen.add(cid)
            stack.extend(self.concepts.get(cid, {}).get("prereqs", []))
        out = frozenset(seen)
        self._closure[concept_id] = out
        return out


@lru_cache
def _load(path: Path) -> GraphStore:
    return GraphStore.from_path(path)


def get_graph_store(settings: Annotated[Settings, Depends(get_settings)]) -> GraphStore:
    """FastAPI dependency: the process-wide graph for the configured path."""
    return _load(settings.resolved_graph_path)
