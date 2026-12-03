"""Digital logic-board tasks (electronics / PCB / control systems).

Input switches (A, B, C, D) set to 0 or 1 feed a small network of logic gates drawn with the
standard IEC rectangular symbols (& = AND, >=1 = OR, =1 = XOR, 1 = buffer; a circle on the
output means inverted: NAND, NOR, NOT). The output Y is computed in code before drawing.

Reasoning types: compute the output, count gates, name the gate that drives Y, and
"what if" (does Y change if one switch flips).
"""
from __future__ import annotations

import random

from PIL import Image, ImageDraw

from ..task import Rejected, Task
from ..typeface import font

TWO_IN = ["AND", "OR", "XOR", "NAND", "NOR"]
SYMBOL = {"AND": ("&", False), "OR": ("≥1", False), "XOR": ("=1", False),
          "NAND": ("&", True), "NOR": ("≥1", True), "NOT": ("1", True)}

LEVELS = {
    # template: list of (gate, sources); sources are input letters or earlier gate names
    "easy":   [("G1", ["A", "B"])],
    "medium": [("G1", ["A", "B"]), ("G2", ["C"]), ("G3", ["G1", "G2"])],
    "hard":   [("G1", ["A", "B"]), ("G2", ["C", "D"]), ("G3", ["G1", "G2"]), ("G4", ["G3"])],
}
QTYPES = ["output", "gate_count", "output_gate", "flip"]
QTYPES_FOR = {"easy": ["output", "output_gate", "flip"]}   # counting one gate is trivial


def evaluate(spec, inputs=None):
    vals = dict(inputs or spec["inputs"])
    for g in spec["gates"]:
        x = [vals[s] for s in g["src"]]
        t = g["type"]
        if t == "NOT":
            v = 1 - x[0]
        else:
            a, b = x
            v = {"AND": a & b, "OR": a | b, "XOR": a ^ b, "NAND": 1 - (a & b), "NOR": 1 - (a | b)}[t]
        vals[g["name"]] = v
    return vals[spec["gates"][-1]["name"]]


def make_spec(rng: random.Random, difficulty: str) -> dict:
    gates = []
    for name, src in LEVELS[difficulty]:
        t = "NOT" if len(src) == 1 else rng.choice(TWO_IN)
        gates.append(dict(name=name, type=t, src=src))
    letters = sorted({s for g in gates for s in g["src"] if len(s) == 1})
    inputs = {k: rng.randint(0, 1) for k in letters}
    return dict(inputs=inputs, gates=gates, board=rng.choice(["Door interlock", "Alarm logic", "Pump enable",
                                                              "Safety relay", "Conveyor start"]))


def make_question(rng, spec, qtype):
    y = evaluate(spec)
    if qtype == "output":
        return ("What is the value of output Y: 0 or 1?", y, "int", 0.0, None)
    if qtype == "gate_count":
        return ("How many logic gates are on this board?", len(spec["gates"]), "int", 0.0, None)
    if qtype == "output_gate":
        return ("What type of gate drives output Y?", spec["gates"][-1]["type"], "label", 0.0,
                ["AND", "OR", "XOR", "NAND", "NOR", "NOT"])
    if qtype == "flip":
        k = rng.choice(sorted(spec["inputs"]))
        flipped = dict(spec["inputs"]); flipped[k] = 1 - flipped[k]
        return (f"If switch {k} is flipped to the opposite value, does output Y change?",
                evaluate(spec, flipped) != y, "bool", 0.0, None)
    raise ValueError(qtype)


def _layout(spec):
    """Pixel positions: inputs on the left, gates in columns by depth."""
    letters = sorted(spec["inputs"])
    pos = {k: (90, 110 + i * 120) for i, k in enumerate(letters)}
    depth = {k: 0 for k in letters}
    for g in spec["gates"]:
        depth[g["name"]] = 1 + max(depth[s] for s in g["src"])
        ys = [pos[s][1] for s in g["src"]]
        pos[g["name"]] = (110 + depth[g["name"]] * 210, sum(ys) / len(ys))
    return pos, depth


def render(spec: dict, path: str):
    pos, depth = _layout(spec)
    W = 110 + max(depth.values()) * 210 + 230
    H = 110 + len(spec["inputs"]) * 120 + 20
    im = Image.new("RGB", (W, H), (22, 92, 60))               # green PCB
    d = ImageDraw.Draw(im)
    for x in range(0, W, 24):                                   # faint copper grid
        d.line([x, 0, x, H], fill=(28, 102, 68))
    d.text((24, 18), spec["board"].upper() + "  ·  LOGIC BOARD", font=font("bold", 18), fill=(214, 226, 200))
    trace, ink = (226, 178, 84), (20, 24, 22)
    BW, BH = 84, 96
    out_pin = {}
    for k, v in spec["inputs"].items():                         # switches with LEDs
        x, y = pos[k]
        d.rounded_rectangle([x - 62, y - 22, x + 8, y + 22], 6, fill=(236, 236, 228), outline=ink, width=2)
        d.text((x - 46, y), k, font=font("bold", 22), fill=ink, anchor="mm")
        d.text((x - 14, y), str(v), font=font("mono", 22), fill=(190, 30, 30) if v else (40, 40, 40), anchor="mm")
        led = (255, 70, 60) if v else (70, 40, 40)
        d.ellipse([x - 78, y - 30, x - 66, y - 18], fill=led, outline=ink)
        out_pin[k] = (x + 8, y)
    for g in spec["gates"]:
        gx, gy = pos[g["name"]]
        n = len(g["src"])
        pins = [gy] if n == 1 else [gy - 24, gy + 24]
        for j, (s, py) in enumerate(zip(g["src"], pins)):        # orthogonal traces
            sx, sy = out_pin[s]
            xm = gx - 34 - 16 * j
            d.line([sx, sy, xm, sy, xm, py, gx, py], fill=trace, width=5, joint="curve")
            d.ellipse([sx - 5, sy - 5, sx + 5, sy + 5], fill=trace)
        d.rectangle([gx, gy - BH / 2, gx + BW, gy + BH / 2], fill=(244, 244, 238), outline=ink, width=3)
        sym, bubble = SYMBOL[g["type"]]
        d.text((gx + BW / 2, gy - 6), sym, font=font("bold", 30), fill=ink, anchor="mm")
        d.text((gx + BW / 2, gy + 30), g["name"], font=font("mono", 14), fill=(90, 90, 90), anchor="mm")
        ox = gx + BW
        if bubble:
            d.ellipse([ox, gy - 8, ox + 16, gy + 8], fill=(244, 244, 238), outline=ink, width=3)
            ox += 16
        out_pin[g["name"]] = (ox, gy)
    lx, ly = out_pin[spec["gates"][-1]["name"]]
    d.line([lx, ly, lx + 70, ly], fill=trace, width=5)
    d.ellipse([lx + 70, ly - 18, lx + 106, ly + 18], fill=(60, 60, 60), outline=ink, width=3)
    d.text((lx + 88, ly - 36), "Y", font=font("bold", 26), fill=(240, 240, 230), anchor="mm")
    d.text((lx + 88, ly + 42), "output", font=font("sans", 14), fill=(214, 226, 200), anchor="mm")
    im.save(path)


def generate(rng: random.Random, task_id: str, difficulty: str, out_dir: str, qtype: str | None = None) -> Task:
    spec = make_spec(rng, difficulty)
    qtype = qtype or rng.choice(QTYPES_FOR.get(difficulty, QTYPES))
    if qtype == "gate_count" and difficulty == "easy":
        raise Rejected("one gate is too trivial to count")
    q, ans, atype, tol, choices = make_question(rng, spec, qtype)
    path = f"{out_dir}/{task_id}.png"
    render(spec, path)
    return Task(id=task_id, family="logic", question_type=qtype, difficulty=difficulty, question=q, answer=ans,
                answer_type=atype, tolerance=tol, choices=choices, image_path=path, spec=spec)
