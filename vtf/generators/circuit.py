"""Electronic circuit schematic tasks.

A battery drives a chain of blocks; each block is a single resistor or a parallel group of 2-3
resistors. The spec stores BOTH the block structure (used here, series/parallel formulas) and a
netlist of node pairs (used by validators.py for an independent nodal-analysis solve).

Reasoning types:
  count           – count components (symbol recognition)
  largest         – read every value label, find the max
  relation        – topology: are two resistors in series or in parallel?
  total_r         – equivalent resistance (multi-step calculation)
  current         – Ohm's law on top of total_r (longest reasoning chain)
Difficulty knobs: number of blocks, parallel groups, branches per group.
"""
from __future__ import annotations

import random

from PIL import Image, ImageDraw

from ..task import Rejected, Task

VALUES = [10, 20, 30, 40, 50, 60, 80, 100, 120, 150]
VOLTAGES = [6, 9, 12, 24]
LEVELS = {
    "easy":   dict(blocks=(2, 3), groups=0, branches=(2, 2)),
    "medium": dict(blocks=(2, 3), groups=1, branches=(2, 2)),
    "hard":   dict(blocks=(3, 4), groups=2, branches=(2, 3)),
    # expert: long chains with several wide parallel banks
    "expert": dict(blocks=(5, 6), groups=3, branches=(3, 4)),
}
QTYPES = ["count", "largest", "relation", "total_r", "current"]

X0, YTOP, SINGLE_W, GROUP_W, BRANCH_GAP = 70, 90, 150, 190, 95


def make_spec(rng: random.Random, difficulty: str) -> dict:
    lv = LEVELS[difficulty]
    nb = rng.randint(*lv["blocks"])
    group_idx = set(rng.sample(range(nb), min(lv["groups"], nb)))
    blocks, netlist, rid, node = [], [], 1, 1  # node 1 = battery +, node 0 = battery -
    for b in range(nb):
        end = 0 if b == nb - 1 else node + 1
        if b in group_idx:
            names = []
            for _ in range(rng.randint(*lv["branches"])):
                name, val = f"R{rid}", rng.choice(VALUES)
                names.append(name)
                netlist.append(dict(name=name, ohms=val, a=node, b=end))
                rid += 1
            blocks.append(dict(type="parallel", resistors=names))
        else:
            name, val = f"R{rid}", rng.choice(VALUES)
            netlist.append(dict(name=name, ohms=val, a=node, b=end))
            blocks.append(dict(type="single", resistors=[name]))
            rid += 1
        node = end if end else node + 1
    return dict(volts=rng.choice(VOLTAGES), blocks=blocks, netlist=netlist)


def equivalent_resistance(spec: dict) -> float:
    """Series/parallel reduction over the block structure."""
    val = {r["name"]: r["ohms"] for r in spec["netlist"]}
    total = 0.0
    for b in spec["blocks"]:
        if b["type"] == "single":
            total += val[b["resistors"][0]]
        else:
            total += 1.0 / sum(1.0 / val[n] for n in b["resistors"])
    return total


# ----------------------------- rendering -----------------------------

def _resistor(pen, x1, x2, y, label):
    """Horizontal wire x1->x2 with a zigzag resistor in the middle, label above."""
    mid, half = (x1 + x2) / 2, 30
    pen.line([(x1, y), (mid - half, y)])
    pen.line([(mid + half, y), (x2, y)])
    pts, n = [(mid - half, y)], 6
    for i in range(1, n + 1):
        pts.append((mid - half + i * (2 * half) / (n + 1), y + (-11 if i % 2 else 11)))
    pts.append((mid + half, y))
    pen.line(pts)
    pen.text((mid, y - 20), label, size=16, fill="#B00020")


def render_image(spec: dict, sketch: bool = False, rng=None) -> Image.Image:
    from ..styles import Pen
    val = {r["name"]: r["ohms"] for r in spec["netlist"]}
    max_br = max(len(b["resistors"]) for b in spec["blocks"])
    width = X0 + sum(SINGLE_W if b["type"] == "single" else GROUP_W for b in spec["blocks"]) + 60
    ybot = YTOP + max(1, max_br - 1) * BRANCH_GAP + 70
    img = Image.new("RGB", (max(width, 420), ybot + 40), "white")
    pen = Pen(ImageDraw.Draw(img), sketch=sketch, rng=rng)

    # battery on the left vertical wire
    ymid = (YTOP + ybot) / 2
    pen.line([(X0, YTOP), (X0, ymid - 12)])
    pen.line([(X0, ymid + 12), (X0, ybot)])
    pen.line([(X0 - 22, ymid - 12), (X0 + 22, ymid - 12)], width=4)  # long plate (+)
    pen.line([(X0 - 11, ymid + 12), (X0 + 11, ymid + 12)], width=6)  # short plate (-)
    pen.text((X0 - 30, ymid - 22), "+", size=18, anchor="rm")
    pen.text((X0 - 30, ymid), f"{spec['volts']} V", size=18, fill="#0B5394", anchor="rm")

    x = X0
    for b in spec["blocks"]:
        if b["type"] == "single":
            n = b["resistors"][0]
            _resistor(pen, x, x + SINGLE_W, YTOP, f"{n} = {val[n]} Ω")
            x += SINGLE_W
        else:
            xa, xb = x + 25, x + GROUP_W - 25
            pen.line([(x, YTOP), (xa, YTOP)])
            pen.line([(xb, YTOP), (x + GROUP_W, YTOP)])
            ylast = YTOP + (len(b["resistors"]) - 1) * BRANCH_GAP
            pen.line([(xa, YTOP), (xa, ylast)])
            pen.line([(xb, YTOP), (xb, ylast)])
            for k, n in enumerate(b["resistors"]):
                _resistor(pen, xa, xb, YTOP + k * BRANCH_GAP, f"{n} = {val[n]} Ω")
            for xx in (xa, xb):  # junction dots
                pen.dot(xx, YTOP)
            x += GROUP_W
    # return path
    pen.line([(x, YTOP), (x, ybot)])
    pen.line([(X0, ybot), (x, ybot)])
    return img


def render(spec: dict, path: str):
    render_image(spec).save(path)


# ----------------------------- questions -----------------------------

def make_question(rng: random.Random, spec: dict, qtype: str):
    net = spec["netlist"]
    names = [r["name"] for r in net]
    if qtype == "count":
        return "How many resistors are in this circuit?", len(net), "int", 0.0, None
    if qtype == "largest":
        s = sorted(net, key=lambda r: r["ohms"], reverse=True)
        if s[0]["ohms"] == s[1]["ohms"]:
            raise Rejected("tie for largest value")
        return ("Which resistor has the largest resistance? Answer with its name (e.g. R2).",
                s[0]["name"], "label", 0.0, names)
    if qtype == "relation":
        singles = [b["resistors"][0] for b in spec["blocks"] if b["type"] == "single"]
        groups = [b["resistors"] for b in spec["blocks"] if b["type"] == "parallel"]
        options = []
        if len(singles) >= 2:
            options.append(("series", rng.sample(singles, 2)))
        if groups:
            options.append(("parallel", rng.sample(rng.choice(groups), 2)))
        if not options:
            raise Rejected("no clean series or parallel pair")
        rel, (a, b) = rng.choice(options)
        return (f"Are {a} and {b} connected in series or in parallel? Answer 'series' or 'parallel'.",
                rel, "label", 0.0, ["series", "parallel"])
    if qtype == "total_r":
        req = round(equivalent_resistance(spec), 2)
        return ("What is the total (equivalent) resistance connected to the battery, in ohms? "
                "Give a number rounded to one decimal place.", req, "float", max(0.15, 0.01 * req), None)
    if qtype == "current":
        amps = round(spec["volts"] / equivalent_resistance(spec), 4)
        return ("What current flows out of the battery, in amperes? Give a number rounded to three decimal places.",
                amps, "float", max(0.002, 0.02 * amps), None)
    raise ValueError(qtype)


def generate(rng: random.Random, task_id: str, difficulty: str, out_dir: str,
             qtype: str | None = None) -> Task:
    spec = make_spec(rng, difficulty)
    qtype = qtype or rng.choice(QTYPES)
    q, ans, atype, tol, choices = make_question(rng, spec, qtype)
    path = f"{out_dir}/{task_id}.png"
    render(spec, path)
    return Task(id=task_id, family="circuit", question_type=qtype, difficulty=difficulty,
                question=q, answer=ans, answer_type=atype, tolerance=tol, choices=choices,
                image_path=path, spec=spec)
