"""Parse a model's raw reply and score it against the reference.

Scoring rules (stated explicitly so judges can see how correct is separated from incorrect):
- label : case-insensitive exact match after trimming; must be one of `choices` if given
- int   : exact integer match
- float : |pred - ref| <= tolerance
- bool  : true/false (also accepts yes/no)
Unparseable replies score 0 and are tagged 'parse_error' so format failures are reported
separately from reasoning failures.
"""
from __future__ import annotations

import json
import re

from .task import Task


def parse(raw: str):
    if raw is None:
        return None
    m = re.search(r"\{.*?\}", raw, re.S)
    if m:
        try:
            return json.loads(m.group(0)).get("answer")
        except (json.JSONDecodeError, AttributeError):
            pass
    m = re.search(r'"?answer"?\s*[:=]\s*"?([^",}\n]+)', raw, re.I)
    return m.group(1).strip() if m else raw.strip()


def _to_bool(x):
    if isinstance(x, bool):
        return x
    s = str(x).strip().lower()
    if s in ("true", "yes", "y", "1"):
        return True
    if s in ("false", "no", "n", "0"):
        return False
    return None


def _to_num(x):
    try:
        return float(str(x).strip().replace(",", ""))
    except ValueError:
        return None


def score(task: Task, raw: str) -> dict:
    pred = parse(raw)
    t = task.answer_type
    if t == "bool":
        p = _to_bool(pred)
        ok = p is not None and p == task.answer
    elif t == "int":
        p = _to_num(pred)
        ok = p is not None and p == int(p) and int(p) == task.answer
    elif t == "float":
        p = _to_num(pred)
        ok = p is not None and abs(p - task.answer) <= task.tolerance
    else:
        p = None if pred is None else str(pred).strip().lower()
        if p is not None and task.choices and p not in [c.lower() for c in task.choices]:
            p = None
        ok = p is not None and p == str(task.answer).lower()
    return {"pred": pred, "correct": bool(ok), "parse_error": p is None}
