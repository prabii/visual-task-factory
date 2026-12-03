"""Validity checks run on every generated task.

1. Image sanity   – file exists, right size, not blank.
2. Independent re-derivation – the answer is recomputed from the spec with SEPARATE code
   from the generator, so a generator bug can't silently produce wrong references.
3. Render determinism – re-rendering the same spec gives the same pixels (reproducibility).
(The 'no-image leakage' check needs a model, so it lives in evaluate.py.)
"""
from __future__ import annotations

import hashlib
import os
import re
import tempfile

import numpy as np
from PIL import Image

from .generators import RENDERERS
from .task import Task


def _img_hash(path):
    return hashlib.sha256(np.asarray(Image.open(path).convert("RGB")).tobytes()).hexdigest()


def check_image(task: Task) -> dict:
    if not os.path.exists(task.image_path):
        return {"ok": False, "reason": "missing image"}
    arr = np.asarray(Image.open(task.image_path).convert("L"), dtype=float)
    if min(arr.shape) < 200:
        return {"ok": False, "reason": "image too small"}
    if arr.std() < 5:
        return {"ok": False, "reason": "image nearly blank"}
    return {"ok": True}


# ---------- independent solvers (deliberately not reusing generator code) ----------

def _grid_dist_relax(grid, s, e):
    """Bellman-Ford style relaxation — a different algorithm from the generator's BFS."""
    n, INF = len(grid), 10 ** 9
    dist = [[INF] * n for _ in range(n)]
    dist[s[0]][s[1]] = 0
    for _ in range(n * n):
        changed = False
        for r in range(n):
            for c in range(n):
                if grid[r][c] or dist[r][c] == INF:
                    continue
                for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                    if 0 <= nr < n and 0 <= nc < n and not grid[nr][nc] and dist[r][c] + 1 < dist[nr][nc]:
                        dist[nr][nc] = dist[r][c] + 1
                        changed = True
        if not changed:
            break
    d = dist[e[0]][e[1]]
    return None if d == INF else d


def _nodal_solve(netlist, volts):
    """Kirchhoff current law on the netlist (node 1 = +V, node 0 = ground).
    Returns (total current, {resistor name: current}). Independent of the block structure."""
    nodes = sorted(({r["a"] for r in netlist} | {r["b"] for r in netlist}) - {0, 1})
    idx = {n: i for i, n in enumerate(nodes)}
    fixed = {0: 0.0, 1: float(volts)}
    G = np.zeros((len(nodes), len(nodes)))
    I = np.zeros(len(nodes))
    for r in netlist:
        g = 1.0 / r["ohms"]
        for p, q in ((r["a"], r["b"]), (r["b"], r["a"])):
            if p in idx:
                G[idx[p], idx[p]] += g
                if q in idx:
                    G[idx[p], idx[q]] -= g
                else:
                    I[idx[p]] += g * fixed[q]
    V = dict(fixed)
    if nodes:
        for n, val in zip(nodes, np.linalg.solve(G, I)):
            V[n] = val
    cur = {r["name"]: abs(V[r["a"]] - V[r["b"]]) / r["ohms"] for r in netlist}
    total = sum((V[1] - V[r["b"] if r["a"] == 1 else r["a"]]) / r["ohms"]
                for r in netlist if 1 in (r["a"], r["b"]))
    return total, cur


def rederive(task: Task):
    """Return the answer recomputed independently, or None if no solver applies."""
    s, q = task.spec, task.question
    if task.family == "grid_path":
        d = _grid_dist_relax(s["grid"], s["start"], s["end"])
        return (d is not None) if task.question_type == "reachable" else d
    if task.family == "bar_chart":
        vals = dict(zip(s["names"], s["values"]))
        if task.question_type == "argmax":
            return max(vals, key=vals.get)
        if task.question_type == "argmin":
            return min(vals, key=vals.get)
        named = [n for n in s["names"] if f" {n} " in f" {q.replace('?', ' ')} "]
        if task.question_type in ("compare", "difference"):
            # parse order of appearance in the question text
            a, b = sorted(named, key=q.index)[:2]
            return vals[a] > vals[b] if task.question_type == "compare" else vals[a] - vals[b]
        if task.question_type == "count_above":
            thr = int(q.rstrip("?").split()[-1])
            return sum(v > thr for v in vals.values())
    if task.family == "circuit":
        net = s["netlist"]
        if task.question_type == "count":
            return len(net)
        if task.question_type == "largest":
            return max(net, key=lambda r: r["ohms"])["name"]
        total, cur = _nodal_solve(net, s["volts"])
        if task.question_type == "total_r":
            return s["volts"] / total   # compared with tolerance below
        if task.question_type == "current":
            return total
        if task.question_type == "relation":
            a, b = re.findall(r"R\d+", q)[:2]
            ra = next(r for r in net if r["name"] == a)
            rb = next(r for r in net if r["name"] == b)
            if {ra["a"], ra["b"]} == {rb["a"], rb["b"]}:
                return "parallel"
            # series <=> both carry the full battery current
            if abs(cur[a] - total) < 1e-9 and abs(cur[b] - total) < 1e-9:
                return "series"
            return "neither"
    if task.family == "warehouse":
        shelves = s["shelves"]
        singular = {"boxes": "box", "barrels": "barrel", "crates": "crate"}
        nums = [int(x) for x in re.findall(r"Shelf (\d+)", q)]
        filled = lambda sh: len([it for it in sh if it is not None])
        if task.question_type == "count_type":
            m = re.search(r"How many (\w+) (\w+) are on", q)
            return len([it for sh in shelves for it in sh
                        if it and it["color"] == m.group(1) and it["kind"] == singular[m.group(2)]])
        if task.question_type == "count_shelf":
            return filled(shelves[nums[0] - 1])
        if task.question_type == "empty_slots":
            return s["slots"] - filled(shelves[nums[0] - 1])
        if task.question_type == "restock":
            return sum(s["slots"] - filled(shelves[k - 1]) for k in nums)
        if task.question_type == "stock_value":
            return sum(s["prices"][it["kind"]] for it in shelves[nums[0] - 1] if it)
        if task.question_type == "most_shelf":
            kind = singular[re.search(r"most (\w+)\?", q).group(1)]
            counts = [len([it for it in sh if it and it["kind"] == kind]) for sh in shelves]
            return counts.index(max(counts)) + 1
        if task.question_type == "compare":
            a, b = (singular[x] for x in re.search(r"more (\w+) than (\w+)\?", q).groups())
            sh = shelves[nums[0] - 1]
            return (len([i for i in sh if i and i["kind"] == a]) >
                    len([i for i in sh if i and i["kind"] == b]))
    if task.family == "shapes_spatial":
        objs = s["objects"]
        if task.question_type == "count":
            words = q.split()
            col, shp = words[2], words[3].rstrip("s")
            return len([o for o in objs if o["color"] == col and o["shape"] == shp])
        if task.question_type == "largest":
            # independent area computation (pixel-geometry formulas, not the generator's helper)
            import math
            def a(o):
                r = o["r"]
                return {"circle": math.pi * r * r, "square": (2 * r) ** 2, "triangle": 0.5 * (2 * r) * (2 * r)}[o["shape"]]
            return max(objs, key=a)["color"]
        # spatial questions: re-solved from bounding boxes (added after mutation testing showed these
        # two question types had no independent check)
        refs = [next((o for o in objs if o["color"] == c and o["shape"] == sh), None)
                for c, sh in re.findall(r"the (\w+) (circle|square|triangle)", q)]
        box = lambda o: (o["x"] - o["r"], o["y"] - o["r"], o["x"] + o["r"], o["y"] + o["r"])  # x0, y0, x1, y1
        if task.question_type in ("left_of", "above") and (not refs or not all(refs)):
            return "unresolved referent"   # never None: None would mean "no solver" and skip the check
        if task.question_type == "left_of":
            ax0, ay0, _, ay1 = box(refs[0])
            # entirely left of the anchor's box, and the two boxes share some vertical extent
            cands = [o for o in objs if box(o)[2] < ax0 and box(o)[1] < ay1 and box(o)[3] > ay0]
            return min(cands, key=lambda o: ax0 - box(o)[2])["color"] if cands else "nothing to the left"
        if task.question_type == "above":
            a, b = box(refs[0]), box(refs[1])
            if a[3] <= b[1]:
                return True        # a's bottom edge is above b's top edge
            if b[3] <= a[1]:
                return False
            return "ambiguous"     # boxes overlap vertically -> the question should not exist
    if task.family == "gauge":
        # re-read every needle from its drawn ANGLE (not the stored value), using the dial geometry
        gs = s["gauges"]
        read = {g["name"]: (225.0 - g["needle_deg"]) / 270.0 * g["vmax"] for g in gs}
        if task.question_type == "read":
            name = re.search(r"'(.+?)'", q).group(1)
            return round(read[name], 4)
        if task.question_type == "in_red":
            name = re.search(r"'(.+?)'", q).group(1)
            g = next(g for g in gs if g["name"] == name)
            return read[name] >= g["red_from"] - 1e-9
        if task.question_type == "most_full":
            return max(gs, key=lambda g: read[g["name"]] / g["vmax"])["name"]
    if task.family == "logic":
        # independent truth tables, evaluated gate by gate
        table = {"AND": lambda a, b: int(a and b), "OR": lambda a, b: int(a or b), "XOR": lambda a, b: int(a != b),
                 "NAND": lambda a, b: int(not (a and b)), "NOR": lambda a, b: int(not (a or b))}
        def run(inp):
            v = dict(inp)
            for g in s["gates"]:
                x = [v[k] for k in g["src"]]
                v[g["name"]] = int(not x[0]) if g["type"] == "NOT" else table[g["type"]](*x)
            return v[s["gates"][-1]["name"]]
        if task.question_type == "output":
            return run(s["inputs"])
        if task.question_type == "gate_count":
            return len(s["gates"])
        if task.question_type == "output_gate":
            return s["gates"][-1]["type"]
        if task.question_type == "flip":
            k = re.search(r"switch (\w)", q).group(1)
            f = dict(s["inputs"]); f[k] = 1 - f[k]
            return run(f) != run(s["inputs"])
    return None


def check_rederive(task: Task) -> dict:
    alt = rederive(task)
    if alt is None:
        return {"ok": True, "note": "no independent solver for this question type"}
    if task.answer_type == "float":
        ok = abs(float(alt) - float(task.answer)) <= max(task.tolerance / 10, 0.01)
    else:
        ok = alt == task.answer
    return {"ok": ok, "independent_answer": alt}


def check_determinism(task: Task) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "x.png")
        from .styles import render as styled_render
        styled_render(task.family, task.spec, task.style, p)
        return {"ok": _img_hash(p) == _img_hash(task.image_path)}


def validate(task: Task) -> dict:
    res = {"image": check_image(task), "rederive": check_rederive(task),
           "determinism": check_determinism(task)}
    res["passed"] = all(v["ok"] for v in res.values())
    return res
