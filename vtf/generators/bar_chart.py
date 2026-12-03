"""Bar-chart reading tasks.

Reasoning types: argmax, argmin, pairwise comparison, difference, threshold counting.
Difficulty knobs: number of bars, whether value labels are printed, minimum gap between values.
"""
from __future__ import annotations

import random

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ..task import Rejected, Task

CATEGORIES = ["North", "South", "East", "West", "Central", "Coastal", "Hills", "Metro", "Rural", "Delta"]
DOMAINS = [("Quarterly sales (₹ lakh)", "region"), ("Patients admitted", "ward"),
           ("Units shipped", "warehouse"), ("Energy use (MWh)", "plant")]

LEVELS = {
    "easy":   dict(n=(3, 4),  labels=True,  min_gap=8),
    "medium": dict(n=(5, 7),  labels=True,  min_gap=4),
    "hard":   dict(n=(8, 10), labels=False, min_gap=6),  # no labels -> read from axis
}

QTYPES = ["argmax", "argmin", "compare", "difference", "count_above"]


def make_spec(rng: random.Random, difficulty: str) -> dict:
    lv = LEVELS[difficulty]
    n = rng.randint(*lv["n"])
    names = rng.sample(CATEGORIES, n)
    values = [rng.randint(10, 100) for _ in range(n)]
    title, noun = rng.choice(DOMAINS)
    return dict(names=names, values=values, title=title, noun=noun,
                show_labels=lv["labels"], min_gap=lv["min_gap"],
                color=rng.choice(["#4C72B0", "#55A868", "#C44E52", "#8172B2"]))


def make_question(rng: random.Random, spec: dict, qtype: str):
    names, values, gap = spec["names"], spec["values"], spec["min_gap"]
    s = sorted(values, reverse=True)
    noun = spec["noun"]
    if qtype == "argmax":
        if s[0] - s[1] < gap:
            raise Rejected("top two bars too close to tell apart")
        return (f"Which {noun} has the highest value?", names[values.index(s[0])], "label", 0.0, names)
    if qtype == "argmin":
        if s[-2] - s[-1] < gap:
            raise Rejected("bottom two bars too close")
        return (f"Which {noun} has the lowest value?", names[values.index(s[-1])], "label", 0.0, names)
    if qtype == "compare":
        i, j = rng.sample(range(len(names)), 2)
        if abs(values[i] - values[j]) < gap:
            raise Rejected("compared bars too close")
        return (f"Is the value for {names[i]} greater than the value for {names[j]}?",
                values[i] > values[j], "bool", 0.0, None)
    if qtype == "difference":
        i, j = rng.sample(range(len(names)), 2)
        tol = 0.0 if spec["show_labels"] else 4.0  # reading off an axis is approximate
        return (f"What is the value for {names[i]} minus the value for {names[j]}?",
                values[i] - values[j], "float", tol, None)
    if qtype == "count_above":
        thr = rng.choice([30, 40, 50, 60, 70])
        if any(abs(v - thr) < gap for v in values):
            raise Rejected("a bar sits too close to the threshold")
        return (f"How many {noun}s have a value above {thr}?",
                sum(v > thr for v in values), "int", 0.0, None)
    raise ValueError(qtype)


def render(spec: dict, path: str, extra: dict | None = None):
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=110)
    bars = ax.bar(spec["names"], spec["values"], color=spec["color"])
    if extra and "threshold" in extra:
        ax.axhline(extra["threshold"], ls="--", c="grey")
    if spec["show_labels"]:
        for b, v in zip(bars, spec["values"]):
            ax.text(b.get_x() + b.get_width() / 2, v + 1.5, str(v), ha="center", fontsize=10)
    ax.set_ylim(0, 110)
    ax.set_yticks(range(0, 111, 10))
    ax.grid(axis="y", alpha=0.3)
    ax.set_title(spec["title"])
    plt.xticks(rotation=30 if len(spec["names"]) > 6 else 0)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def generate(rng: random.Random, task_id: str, difficulty: str, out_dir: str,
             qtype: str | None = None) -> Task:
    spec = make_spec(rng, difficulty)
    qtype = qtype or rng.choice(QTYPES)
    q, ans, atype, tol, choices = make_question(rng, spec, qtype)  # may raise Rejected
    path = f"{out_dir}/{task_id}.png"
    render(spec, path)
    return Task(id=task_id, family="bar_chart", question_type=qtype, difficulty=difficulty,
                question=q, answer=ans, answer_type=atype, tolerance=tol, choices=choices,
                image_path=path, spec=spec)
