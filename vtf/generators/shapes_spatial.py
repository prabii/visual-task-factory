"""Shapes scene tasks: counting, attribute lookup, spatial relations, size comparison.

Scenes are sampled without overlap, so every object is fully visible (evidence is sufficient).
Questions are rejected if their referent is not unique (no ambiguity).
"""
from __future__ import annotations

import random

from PIL import Image, ImageDraw

from ..task import Rejected, Task

COLORS = {"red": "#D62728", "blue": "#1F77B4", "green": "#2CA02C",
          "yellow": "#F2C80F", "purple": "#9467BD", "orange": "#FF7F0E"}
SHAPES = ["circle", "square", "triangle"]
W, H = 640, 480

LEVELS = {
    "easy":   dict(n=(3, 5),   colors=3, sizes=(40, 70)),
    "medium": dict(n=(6, 9),   colors=4, sizes=(30, 70)),
    "hard":   dict(n=(10, 14), colors=6, sizes=(22, 60)),
}


def _overlaps(a, b, pad=12):
    return (abs(a["x"] - b["x"]) < (a["r"] + b["r"] + pad)
            and abs(a["y"] - b["y"]) < (a["r"] + b["r"] + pad))


def make_spec(rng: random.Random, difficulty: str) -> dict:
    lv = LEVELS[difficulty]
    palette = rng.sample(list(COLORS), lv["colors"])
    n = rng.randint(*lv["n"])
    objs = []
    for _ in range(n * 50):
        if len(objs) == n:
            break
        r = rng.randint(*lv["sizes"]) // 2
        o = dict(shape=rng.choice(SHAPES), color=rng.choice(palette), r=r,
                 x=rng.randint(r + 10, W - r - 10), y=rng.randint(r + 10, H - r - 10))
        if all(not _overlaps(o, p) for p in objs):
            objs.append(o)
    if len(objs) < n:
        raise Rejected("could not place objects without overlap")
    return dict(objects=objs, width=W, height=H)


def render(spec: dict, path: str):
    img = Image.new("RGB", (spec["width"], spec["height"]), "#F7F7F7")
    d = ImageDraw.Draw(img)
    for o in spec["objects"]:
        x, y, r, col = o["x"], o["y"], o["r"], COLORS[o["color"]]
        if o["shape"] == "circle":
            d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline="black")
        elif o["shape"] == "square":
            d.rectangle([x - r, y - r, x + r, y + r], fill=col, outline="black")
        else:
            d.polygon([(x, y - r), (x - r, y + r), (x + r, y + r)], fill=col, outline="black")
    img.save(path)


AREA_FACTOR = {"circle": 3.14159, "square": 4.0, "triangle": 2.0}  # area = factor * r^2


def area(o):
    return AREA_FACTOR[o["shape"]] * o["r"] ** 2


def _desc(o):
    return f"{o['color']} {o['shape']}"


def make_question(rng: random.Random, spec: dict, qtype: str):
    objs = spec["objects"]
    if qtype == "count":
        # usually ask about a combination that exists; sometimes one that may not (answer 0)
        o = rng.choice(objs)
        col, shp = o["color"], (o["shape"] if rng.random() < 0.8 else rng.choice(SHAPES))
        n = sum(o["color"] == col and o["shape"] == shp for o in objs)
        return f"How many {col} {shp}s are in the image?", n, "int", None

    if qtype == "left_of":
        # pick an anchor whose description is unique, ask for colour of the object immediately left of it
        a = rng.choice(objs)
        if sum(_desc(o) == _desc(a) for o in objs) != 1:
            raise Rejected("anchor not unique")
        left = [o for o in objs if o["x"] + o["r"] < a["x"] - a["r"]
                and abs(o["y"] - a["y"]) < a["r"] + o["r"]]  # same horizontal band
        if len(left) != 1:
            raise Rejected("need exactly one object to the left in the same row band")
        return (f"There is exactly one object directly to the left of the {_desc(a)} (roughly the same height). "
                f"What colour is it?", left[0]["color"], "label", sorted(COLORS))

    if qtype == "largest":
        s = sorted(objs, key=area, reverse=True)
        if area(s[0]) < 1.4 * area(s[1]):  # must be clearly the biggest by visible area
            raise Rejected("largest not clearly largest")
        return "What colour is the largest object in the image?", s[0]["color"], "label", sorted(COLORS)

    if qtype == "above":
        a, b = rng.sample(objs, 2)
        if _desc(a) == _desc(b) or sum(_desc(o) in (_desc(a), _desc(b)) for o in objs) != 2:
            raise Rejected("referents not unique")
        if abs(a["y"] - b["y"]) < a["r"] + b["r"]:
            raise Rejected("vertical relation unclear")
        return f"Is the {_desc(a)} above the {_desc(b)}?", a["y"] < b["y"], "bool", None
    raise ValueError(qtype)


QTYPES = ["count", "left_of", "largest", "above"]


def generate(rng: random.Random, task_id: str, difficulty: str, out_dir: str,
             qtype: str | None = None) -> Task:
    spec = make_spec(rng, difficulty)
    qtype = qtype or rng.choice(QTYPES)
    q, ans, atype, choices = make_question(rng, spec, qtype)
    path = f"{out_dir}/{task_id}.png"
    render(spec, path)
    return Task(id=task_id, family="shapes_spatial", question_type=qtype, difficulty=difficulty,
                question=q, answer=ans, answer_type=atype, choices=choices,
                image_path=path, spec=spec)
