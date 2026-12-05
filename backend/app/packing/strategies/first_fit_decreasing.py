from __future__ import annotations

from app.packing.strategies.base import Candidate


def choose(candidates: list[Candidate]) -> Candidate | None:
    return candidates[0] if candidates else None
