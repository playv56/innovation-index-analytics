"""How indicator scores add up to sub-pillars, pillars, sub-indices and the overall score."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping

from .workbook import INDEX


class Framework:
    """The index tree of one edition, with relative weights between siblings (1 unless stated)."""

    def __init__(self, parents: Mapping[str, str | None], weights: Mapping[str, float]) -> None:
        self._weights = weights
        self._children: dict[str, list[str]] = defaultdict(list)
        for code, parent in parents.items():
            if parent is not None:
                self._children[parent].append(code)

    def aggregate(self, scores: Mapping[str, float]) -> dict[str, float]:
        """Weighted averages for every level. A missing score leaves its siblings to share."""
        result = dict(scores)

        def visit(code: str) -> float | None:
            if code not in self._children:
                return scores.get(code)
            parts = [
                (self._weights.get(child, 1.0), score)
                for child in self._children[code]
                if (score := visit(child)) is not None
            ]
            if not parts:
                return None
            result[code] = sum(w * score for w, score in parts) / sum(w for w, _ in parts)
            return result[code]

        visit(INDEX)
        return result

    def effective_weights(self, scores: Mapping[str, float]) -> dict[str, float]:
        """Share of each component in the overall score, given which scores are present."""
        present = self.aggregate(scores)
        shares = {INDEX: 1.0}

        def visit(code: str) -> None:
            children = [child for child in self._children.get(code, ()) if child in present]
            total = sum(self._weights.get(child, 1.0) for child in children)
            for child in children:
                shares[child] = shares[code] * self._weights.get(child, 1.0) / total
                visit(child)

        visit(INDEX)
        return shares


def competition_ranks(scores: Mapping[str, float]) -> dict[str, int]:
    """1 for the highest score. Equal scores share a rank and leave a gap after it."""
    ordered = sorted(scores.values(), reverse=True)
    first_position: dict[float, int] = {}
    for position, score in enumerate(ordered, start=1):
        first_position.setdefault(score, position)
    return {key: first_position[score] for key, score in scores.items()}
