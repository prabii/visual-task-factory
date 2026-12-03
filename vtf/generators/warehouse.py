"""Warehouse shelf inventory tasks.

Use case: a camera photo of a storage rack -> "how many items / which shelf / how many to restock".
Each rack has numbered shelves; each shelf has a fixed number of slots, drawn as outlined bays,
so empty slots are visible evidence too.

Reasoning types (meaningfully different, not just recoloured):
  count_type      – count by attribute across the whole rack
  count_shelf     – count within one region (localisation + counting)
  empty_slots     – count ABSENCE (empty bays) on a shelf
  most_shelf      – compare counts across shelves (argmax)
  compare         – compare two item types on one shelf (bool)
  restock         – multi-step: (slots - items) summed over two shelves
  stock_value     – money: count each kind on a shelf x unit price from the price list (multi-step)
Difficulty knobs: shelves 2->5, slots per shelf 5->9, item kinds 1->3, colours 2->4.
"""
from __future__ import annotations

import random

from PIL import Image, ImageDraw, ImageFont

from .. import typeface
from ..task import Rejected, Task

KINDS = ["box", "barrel", "crate"]
PLURAL = {"box": "boxes", "barrel": "barrels", "crate": "crates"}
COLORS = {"red": "#D62728", "blue": "#1F77B4", "green": "#2CA02C", "yellow": "#E8B90E"}
LEVELS = {
    "easy":   dict(shelves=(2, 3), slots=(5, 6), kinds=1, colors=2, fill=(0.4, 0.8)),
    "medium": dict(shelves=(3, 4), slots=(6, 8), kinds=2, colors=3, fill=(0.4, 0.9)),
    "hard":   dict(shelves=(4, 5), slots=(7, 9), kinds=3, colors=4, fill=(0.3, 0.95)),
    # expert: a dense, wide rack - lots of small items to count, more colours to confuse
    "expert": dict(shelves=(6, 7), slots=(11, 13), kinds=3, colors=4, fill=(0.55, 0.95)),
}
QTYPES = ["count_type", "count_shelf", "empty_slots", "most_shelf", "compare", "restock", "stock_value"]
PRICES = [40, 60, 75, 120, 150, 200, 250, 300]  # rupees per item

SLOT_W, SHELF_H, LEFT, TOP = 64, 92, 90, 50


def make_spec(rng: random.Random, difficulty: str) -> dict:
    lv = LEVELS[difficulty]
    n_sh, n_sl = rng.randint(*lv["shelves"]), rng.randint(*lv["slots"])
    kinds = rng.sample(KINDS, lv["kinds"])
    colors = rng.sample(list(COLORS), lv["colors"])
    shelves = []
    for _ in range(n_sh):
        fill = rng.uniform(*lv["fill"])
        shelves.append([dict(kind=rng.choice(kinds), color=rng.choice(colors)) if rng.random() < fill else None
                        for _ in range(n_sl)])
    prices = dict(zip(kinds, rng.sample(PRICES, len(kinds))))
    return dict(shelves=shelves, slots=n_sl, kinds=kinds, colors=colors, prices=prices)


def _font(size):
    return typeface.font("bold", size)


def _draw_item(d, x, y, item):
    """x,y = top-left of the slot interior (SLOT_W-8 wide, SHELF_H-20 tall)."""
    col = COLORS[item["color"]]
    w, h = SLOT_W - 14, SHELF_H - 30
    x0, y0 = x + 3, y + (SHELF_H - 20 - h)
    if item["kind"] == "box":
        d.rectangle([x0, y0, x0 + w, y0 + h], fill=col, outline="black", width=2)
        d.line([x0 + w / 2, y0, x0 + w / 2, y0 + h], fill="#F5F5DC", width=4)  # tape stripe
    elif item["kind"] == "barrel":
        d.rounded_rectangle([x0 + 4, y0, x0 + w - 4, y0 + h], radius=12, fill=col, outline="black", width=2)
        for yy in (y0 + h * 0.3, y0 + h * 0.7):
            d.line([x0 + 4, yy, x0 + w - 4, yy], fill="black", width=2)  # hoops
    else:  # crate
        d.rectangle([x0, y0, x0 + w, y0 + h], fill=col, outline="black", width=2)
        d.line([x0, y0, x0 + w, y0 + h], fill="black", width=3)
        d.line([x0 + w, y0, x0, y0 + h], fill="black", width=3)


def render(spec: dict, path: str):
    n_sh, n_sl = len(spec["shelves"]), spec["slots"]
    W, H = max(LEFT + n_sl * SLOT_W + 30, 520), TOP + n_sh * SHELF_H + 40
    img = Image.new("RGB", (W, H), "#EDEDED")
    d = ImageDraw.Draw(img)
    f, fs = _font(18), _font(14)
    d.text((LEFT, 12), "Rack A", fill="black", font=f)
    price_txt = "Price list:  " + "   ".join(f"{k} ₹{v}" for k, v in spec["prices"].items())
    d.text((LEFT + 90, 15), price_txt, fill="#1A1A1A", font=fs)
    for s, shelf in enumerate(spec["shelves"]):
        y = TOP + s * SHELF_H
        d.text((12, y + SHELF_H / 2 - 10), f"Shelf {s + 1}", fill="black", font=fs)
        for k, item in enumerate(shelf):
            x = LEFT + k * SLOT_W
            # empty bay outline (dashed look via short segments)
            for xx in range(int(x + 2), int(x + SLOT_W - 4), 8):
                d.line([xx, y + 8, xx + 4, y + 8], fill="#9A9A9A")
            d.line([x + 2, y + 8, x + 2, y + SHELF_H - 12], fill="#B0B0B0")
            if item:
                _draw_item(d, x + 2, y + 8, item)
        d.rectangle([LEFT - 6, y + SHELF_H - 12, LEFT + n_sl * SLOT_W + 4, y + SHELF_H - 4],
                    fill="#7A5230")  # shelf board
    d.rectangle([LEFT - 14, TOP - 4, LEFT - 6, TOP + n_sh * SHELF_H], fill="#555555")
    d.rectangle([LEFT + n_sl * SLOT_W + 4, TOP - 4, LEFT + n_sl * SLOT_W + 12, TOP + n_sh * SHELF_H],
                fill="#555555")
    img.save(path)


def _items(shelf, kind=None, color=None):
    return sum(1 for it in shelf if it and (kind is None or it["kind"] == kind)
               and (color is None or it["color"] == color))


LEGEND = "Shelves are numbered from the top. Items are boxes (with a tape stripe), barrels (with hoops) or crates (with an X)."


def make_question(rng: random.Random, spec: dict, qtype: str):
    sh, n_sl = spec["shelves"], spec["slots"]
    n = len(sh)
    if qtype == "count_type":
        kind, color = rng.choice(spec["kinds"]), rng.choice(spec["colors"])
        ans = sum(_items(s, kind, color) for s in sh)
        return f"How many {color} {PLURAL[kind]} are on the whole rack?", ans, "int", None
    if qtype == "count_shelf":
        k = rng.randrange(n)
        return f"How many items (of any kind) are on Shelf {k + 1}?", _items(sh[k]), "int", None
    if qtype == "empty_slots":
        k = rng.randrange(n)
        return (f"Each shelf has outlined slots. How many slots on Shelf {k + 1} are empty?",
                n_sl - _items(sh[k]), "int", None)
    if qtype == "most_shelf":
        kind = rng.choice(spec["kinds"])
        counts = [_items(s, kind) for s in sh]
        top = sorted(counts, reverse=True)
        if top[0] == top[1]:
            raise Rejected("tie for most")
        return (f"Which shelf holds the most {PLURAL[kind]}? Answer with the shelf number.",
                counts.index(top[0]) + 1, "int", None)
    if qtype == "compare":
        if len(spec["kinds"]) < 2:
            raise Rejected("needs two kinds")
        a, b = rng.sample(spec["kinds"], 2)
        k = rng.randrange(n)
        ca, cb = _items(sh[k], a), _items(sh[k], b)
        if ca == cb:
            raise Rejected("equal counts")
        return f"On Shelf {k + 1}, are there more {PLURAL[a]} than {PLURAL[b]}?", ca > cb, "bool", None
    if qtype == "restock":
        if n < 2:
            raise Rejected("needs two shelves")
        i, j = sorted(rng.sample(range(n), 2))
        ans = (n_sl - _items(sh[i])) + (n_sl - _items(sh[j]))
        return (f"Every slot should hold one item. How many items are needed in total to completely "
                f"fill Shelf {i + 1} and Shelf {j + 1}?", ans, "int", None)
    if qtype == "stock_value":
        k = rng.randrange(n)
        if _items(sh[k]) == 0:
            raise Rejected("empty shelf")
        ans = sum(spec["prices"][it["kind"]] for it in sh[k] if it)
        return (f"Using the price list at the top, what is the total value in rupees of all items "
                f"on Shelf {k + 1}?", ans, "int", None)
    raise ValueError(qtype)


def generate(rng: random.Random, task_id: str, difficulty: str, out_dir: str,
             qtype: str | None = None) -> Task:
    spec = make_spec(rng, difficulty)
    qtype = qtype or rng.choice(QTYPES)
    q, ans, atype, choices = make_question(rng, spec, qtype)
    path = f"{out_dir}/{task_id}.png"
    render(spec, path)
    return Task(id=task_id, family="warehouse", question_type=qtype, difficulty=difficulty,
                question=f"{LEGEND} {q}", answer=ans, answer_type=atype, choices=choices,
                image_path=path, spec=spec)
