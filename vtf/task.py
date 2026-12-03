"""Task schema shared by every generator.

Core principle: the ANSWER is computed from the SPEC before the image is drawn.
The image is a rendering of the spec, so the reference answer never depends on a model.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


ANSWER_TYPES = {"label", "int", "float", "bool"}


@dataclass
class Task:
    id: str
    family: str             # e.g. "bar_chart"
    question_type: str      # e.g. "argmax", "shortest_path"
    difficulty: str         # "easy" | "medium" | "hard"
    question: str
    answer: Any
    answer_type: str        # one of ANSWER_TYPES
    image_path: str = ""
    style: str = "clean"    # visual style of the image (same answer in every style)
    tolerance: float = 0.0  # absolute tolerance for float answers
    choices: list[str] | None = None  # allowed labels, if closed-set
    spec: dict = field(default_factory=dict)       # full scene description (ground truth source)
    validation: dict = field(default_factory=dict) # results of validity checks

    def __post_init__(self):
        if self.answer_type not in ANSWER_TYPES:
            raise ValueError(f"bad answer_type {self.answer_type}")

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=_json_default)

    @staticmethod
    def from_dict(d: dict) -> "Task":
        return Task(**d)


def _json_default(o):
    # numpy scalars etc.
    if hasattr(o, "item"):
        return o.item()
    raise TypeError(type(o))


class Rejected(Exception):
    """Raised by a generator when a sampled spec would give an ambiguous or invalid task.
    The factory catches it and resamples — rejections are counted and reported."""
