"""Industrial gauge-reading tasks (plants, boilers, pipelines, factory control panels).

A control panel holds 1-3 analog dial gauges. Each has a name, a unit, a range, tick marks,
a red (danger) zone and a needle. The answer is computed from the spec before anything is drawn.

Reasoning types: read a value, decide if a needle is in the danger zone, compare how full gauges are.
Difficulty knobs: number of gauges, tick density, whether the reading falls on a labelled tick.
"""
from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

from ..task import Rejected, Task
from ..typeface import font

GAUGES = [("Boiler pressure", "bar", [10, 16, 25]), ("Steam temperature", "°C", [200, 300, 400]),
          ("Line pressure", "psi", [60, 100, 160]), ("Tank level", "%", [100]),
          ("Coolant temp", "°C", [120, 150]), ("Hydraulic oil", "bar", [250, 400]),
          ("Gas flow", "m³/h", [50, 80, 120]), ("Motor current", "A", [40, 60, 100])]

LEVELS = {
    "easy":   dict(n=(1, 1), minor_per_major=1, on_major=True),
    "medium": dict(n=(2, 2), minor_per_major=2, on_major=False),
    "hard":   dict(n=(3, 3), minor_per_major=5, on_major=False),
}
QTYPES = ["read", "in_red", "most_full"]
QTYPES_FOR = {"easy": ["read", "in_red"]}   # one gauge: nothing to compare

SWEEP = 270.0          # degrees of arc used by the scale
START = 225.0          # angle (deg, maths convention) of the zero mark: lower-left


def value_to_angle(v, vmax):
    return START - SWEEP * v / vmax


def make_spec(rng: random.Random, difficulty: str) -> dict:
    lv = LEVELS[difficulty]
    n = rng.randint(*lv["n"])
    gauges = []
    for name, unit, maxes in rng.sample(GAUGES, n):
        vmax = rng.choice(maxes)
        majors = 5 if vmax % 5 == 0 else 4
        step = vmax / majors / lv["minor_per_major"]          # smallest tick
        k = rng.randint(1, majors * lv["minor_per_major"] - 1)
        if lv["on_major"]:
            k = rng.randint(1, majors - 1) * lv["minor_per_major"]
        value = round(k * step, 4)
        red_from = round(vmax * rng.choice([0.7, 0.75, 0.8, 0.85]), 4)
        gauges.append(dict(name=name, unit=unit, vmax=vmax, majors=majors, minor=lv["minor_per_major"],
                           step=step, value=value, red_from=red_from,
                           needle_deg=round(value_to_angle(value, vmax), 4)))
    return dict(gauges=gauges, panel=rng.choice(["Unit 2 control panel", "Boiler house B", "Pump station 4",
                                                  "Line 3 skid", "Compressor room"]))


def make_question(rng, spec, qtype):
    gs = spec["gauges"]
    if qtype == "read":
        g = rng.choice(gs)
        # tolerance: half the smallest tick, so a correct reading always passes and a wrong tick fails
        return (f"What does the '{g['name']}' gauge read, in {g['unit']}?", g["value"], "float",
                round(g["step"] / 2, 4), None)
    if qtype == "in_red":
        g = rng.choice(gs)
        if abs(g["value"] - g["red_from"]) < g["step"] * 0.99:
            raise Rejected("needle too close to the edge of the red zone")
        return (f"Is the '{g['name']}' needle inside the red danger zone?", g["value"] >= g["red_from"],
                "bool", 0.0, None)
    if qtype == "most_full":
        if len(gs) < 2:
            raise Rejected("needs at least two gauges")
        frac = sorted(((g["value"] / g["vmax"]), g["name"]) for g in gs)
        if frac[-1][0] - frac[-2][0] < 0.12:
            raise Rejected("two gauges are too close to their maximum to tell apart")
        return ("Which gauge's needle is closest to the end of its scale (as a share of its full range)?",
                frac[-1][1], "label", 0.0, [g["name"] for g in gs])
    raise ValueError(qtype)


def _fmt(x):
    return str(int(x)) if abs(x - round(x)) < 1e-6 else f"{x:g}"


def render(spec: dict, path: str):
    gs = spec["gauges"]
    R = 150
    W, H = max(1, len(gs)) * (2 * R + 70) + 50, 2 * R + 170
    im = Image.new("RGB", (W, H), (226, 229, 232))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, W - 12, H - 12], outline=(150, 155, 162), width=3)
    d.text((30, 22), spec["panel"].upper(), font=font("bold", 18), fill=(60, 66, 74))
    for i, g in enumerate(gs):
        cx, cy = 25 + R + 35 + i * (2 * R + 70), 70 + R + 5
        d.ellipse([cx - R - 10, cy - R - 10, cx + R + 10, cy + R + 10], fill=(70, 74, 80))
        d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(250, 250, 246))
        # red zone arc
        a0, a1 = value_to_angle(g["red_from"], g["vmax"]), value_to_angle(g["vmax"], g["vmax"])
        d.arc([cx - R + 14, cy - R + 14, cx + R - 14, cy + R - 14], start=-a0, end=-a1, fill=(214, 48, 49), width=16)
        n_ticks = g["majors"] * g["minor"]
        for k in range(n_ticks + 1):
            v = k * g["vmax"] / n_ticks
            a = math.radians(value_to_angle(v, g["vmax"]))
            major = k % g["minor"] == 0
            r1, r2 = R - 12, R - (34 if major else 24)
            d.line([cx + r1 * math.cos(a), cy - r1 * math.sin(a), cx + r2 * math.cos(a), cy - r2 * math.sin(a)],
                   fill=(25, 25, 25), width=4 if major else 2)
            if major:
                rt = R - 56
                d.text((cx + rt * math.cos(a), cy - rt * math.sin(a)), _fmt(v), font=font("bold", 17),
                       fill=(25, 25, 25), anchor="mm")
        d.text((cx, cy + 52), g["unit"], font=font("sans", 18), fill=(70, 70, 70), anchor="mm")
        a = math.radians(g["needle_deg"])
        tip = (cx + (R - 26) * math.cos(a), cy - (R - 26) * math.sin(a))
        tail = (cx - 22 * math.cos(a), cy + 22 * math.sin(a))
        d.line([tail, tip], fill=(20, 20, 20), width=5)
        d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=(30, 30, 30))
        # name plate
        d.rounded_rectangle([cx - R + 10, cy + R + 22, cx + R - 10, cy + R + 58], 6, fill=(40, 44, 52))
        d.text((cx, cy + R + 40), g["name"], font=font("bold", 18), fill=(240, 240, 240), anchor="mm")
    im.save(path)


def generate(rng: random.Random, task_id: str, difficulty: str, out_dir: str, qtype: str | None = None) -> Task:
    spec = make_spec(rng, difficulty)
    # one gauge on the easy panel: "which gauge is fullest" can't be asked there, so don't even try
    qtype = qtype or rng.choice(QTYPES_FOR.get(difficulty, QTYPES))
    q, ans, atype, tol, choices = make_question(rng, spec, qtype)
    path = f"{out_dir}/{task_id}.png"
    render(spec, path)
    return Task(id=task_id, family="gauge", question_type=qtype, difficulty=difficulty, question=q, answer=ans,
                answer_type=atype, tolerance=tol, choices=choices, image_path=path, spec=spec)
