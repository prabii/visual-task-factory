"""Mutation testing: break the factory on purpose and prove the validity checks notice.

A validity check is only worth something if it fails when the task is wrong. Three kinds of mutant:

1. GENERATOR BUGS - realistic bugs patched into the generators (off-by-one, wrong formula, wrong
   truth table, sign error ...). The factory then generates tasks with the bug in place.
   A mutant is KILLED if `validate()` rejects at least one task it produced. Tasks the bug didn't
   change (e.g. a "parallel counted as series" bug on a circuit with no parallel block) are
   correctly accepted - those are equivalent tasks, not misses.
2. WRONG REFERENCE ANSWERS - each task's stored answer is replaced by a plausible wrong one
   (int +-1, flipped bool, a different allowed label, float off by more than the tolerance).
   It must be KILLED by the independent re-derivation and score as wrong for an oracle that
   gives the true answer.
3. TAMPERED IMAGES - the image no longer matches the spec (part erased, mirrored, blanked).
   Must be KILLED by the determinism / image checks.

Nothing here touches output/: mutants generate into a temporary folder.
"""
from __future__ import annotations

import contextlib
import json
import random
import shutil
import tempfile
from collections import defaultdict
from unittest import mock

from PIL import Image, ImageDraw, ImageOps

from .generators import QTYPES, QTYPES_FOR, REGISTRY
from .generators import bar_chart, circuit, gauge, grid_path, logic, shapes_spatial, warehouse
from .scoring import score
from .task import Rejected, Task
from .validators import validate, rederive

LEVELS = ("easy", "medium", "hard")


# ---------------------------------------------------------------- 1. generator bugs

def _bfs_off_by_one(grid, start, end):
    d = _ORIG["bfs"](grid, start, end)
    return None if d is None else d + 1            # counts the start cell as a step


def _parallel_as_series(spec):
    return sum(r["ohms"] for r in spec["netlist"])  # forgets the 1/R rule for parallel banks


def _nand_as_and(spec, inputs=None):
    bad = {**spec, "gates": [{**g, "type": "AND" if g["type"] == "NAND" else g["type"]} for g in spec["gates"]]}
    return _ORIG["logic_eval"](bad, inputs)        # truth table missing the inversion


def _gauge_needle_off(rng, difficulty):
    spec = _ORIG["gauge_spec"](rng, difficulty)
    for g in spec["gauges"]:                        # needle drawn one small tick away from the stored value
        g["needle_deg"] = round(gauge.value_to_angle(g["value"] + g["step"], g["vmax"]), 4)
    return spec


def _items_ignores_colour(shelf, kind=None, color=None):
    return _ORIG["items"](shelf, kind=kind)         # "how many RED boxes" counts every box


def _difference_sign_error(rng, spec, qtype):
    q, ans, atype, tol, choices = _ORIG["bar_q"](rng, spec, qtype)
    if qtype == "difference":
        ans = -ans                                  # B - A instead of A - B
    return q, ans, atype, tol, choices


_ORIG = {"bfs": grid_path.bfs, "logic_eval": logic.evaluate, "items": warehouse._items,
         "bar_q": bar_chart.make_question, "gauge_spec": gauge.make_spec}

GENERATOR_MUTANTS = [
    # (name, family, description, context-manager factory)
    ("grid_bfs_off_by_one", "grid_path", "shortest path counts the start cell (off-by-one)",
     lambda: mock.patch.object(grid_path, "bfs", _bfs_off_by_one)),
    ("circuit_parallel_as_series", "circuit", "parallel resistors added as if in series",
     lambda: mock.patch.object(circuit, "equivalent_resistance", _parallel_as_series)),
    ("logic_nand_as_and", "logic", "NAND gate evaluated as AND (missing inversion)",
     lambda: mock.patch.object(logic, "evaluate", _nand_as_and)),
    ("gauge_needle_off_by_tick", "gauge", "needle drawn one tick away from the value in the answer key",
     lambda: mock.patch.object(gauge, "make_spec", _gauge_needle_off)),
    ("warehouse_ignores_colour", "warehouse", "item counter ignores the colour filter",
     lambda: mock.patch.object(warehouse, "_items", _items_ignores_colour)),
    ("shapes_triangle_area", "shapes_spatial", "triangle area uses the square formula",
     lambda: mock.patch.dict(shapes_spatial.AREA_FACTOR, {"triangle": 4.0})),
    ("bar_difference_sign", "bar_chart", "difference computed as B - A instead of A - B",
     lambda: mock.patch.object(bar_chart, "make_question", _difference_sign_error)),
]


def _make(fam, level, qtype, rng, tid, out_dir, tries=300):
    for _ in range(tries):
        try:
            return REGISTRY[fam](rng, tid, level, out_dir, qtype=qtype)
        except Rejected:
            continue
    return None


def run_generator_mutants(per_qtype=3, seed=0):
    out = []
    for name, fam, desc, patcher in GENERATOR_MUTANTS:
        rng = random.Random(seed)
        made = caught = 0
        caught_by_q = defaultdict(int)
        with tempfile.TemporaryDirectory() as tmp, patcher():
            for level in LEVELS:
                for qtype in QTYPES_FOR[fam].get(level, QTYPES[fam]):
                    for k in range(per_qtype):
                        t = _make(fam, level, qtype, rng, f"{name}-{level}-{qtype}-{k}", tmp)
                        if t is None:
                            continue
                        made += 1
                        if not validate(t)["passed"]:
                            caught += 1
                            caught_by_q[qtype] += 1
        out.append({"mutant": name, "family": fam, "bug": desc, "tasks": made, "rejected": caught,
                    "killed": caught > 0, "rejected_by_question_type": dict(caught_by_q)})
    return out


# ---------------------------------------------------------------- 2. wrong reference answers

def wrong_answer(t: Task):
    a = t.answer
    if t.answer_type == "bool":
        return not a
    if t.answer_type == "int":
        return a + 1 if a <= 0 or (t.id.__hash__() % 2) else a - 1
    if t.answer_type == "float":
        return round(a + max(1.0, 2 * t.tolerance + 1), 4)
    others = [c for c in (t.choices or []) if str(c).lower() != str(a).lower()]
    return others[0] if others else f"{a}_x"


def run_answer_mutants(per_qtype=3, seed=1):
    rows = []
    rng = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        for fam in REGISTRY:
            for level in LEVELS:
                for qtype in QTYPES_FOR[fam].get(level, QTYPES[fam]):
                    for k in range(per_qtype):
                        t = _make(fam, level, qtype, rng, f"ans-{fam}-{level}-{qtype}-{k}", tmp)
                        if t is None:
                            continue
                        true = t.answer
                        bad = Task.from_dict(json.loads(t.to_json()))
                        bad.answer = wrong_answer(t)
                        has_solver = rederive(t) is not None
                        killed_by_validator = not validate(bad)["passed"]
                        # an oracle that knows the TRUE answer must be marked wrong against the bad key
                        scored_wrong = not score(bad, json.dumps({"answer": true}))["correct"]
                        rows.append({"family": fam, "question_type": qtype, "level": level,
                                     "has_independent_solver": has_solver,
                                     "killed_by_validator": killed_by_validator, "scorer_detects": scored_wrong})
    return rows


# ---------------------------------------------------------------- 3. tampered images

def _erase(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    ImageDraw.Draw(im).rectangle([w // 3, h // 3, w // 3 + w // 6, h // 3 + h // 6], fill="white")
    im.save(path)


def _mirror(path):
    ImageOps.mirror(Image.open(path).convert("RGB")).save(path)


def _blank(path):
    Image.new("RGB", Image.open(path).size, "white").save(path)


IMAGE_MUTANTS = [("erase_patch", "a patch of the image painted white", _erase),
                 ("mirror", "image flipped left-right", _mirror),
                 ("blank", "image replaced by a blank page", _blank)]


def run_image_mutants(per_family=4, seed=2):
    rows = []
    rng = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        for fam in REGISTRY:
            for k in range(per_family):
                level = LEVELS[k % 3]
                t = _make(fam, level, None, rng, f"img-{fam}-{k}", tmp)
                if t is None:
                    continue
                for name, desc, fn in IMAGE_MUTANTS:
                    bad = Task.from_dict(json.loads(t.to_json()))
                    bad.image_path = f"{tmp}/img-{fam}-{k}-{name}.png"
                    shutil.copy(t.image_path, bad.image_path)
                    fn(bad.image_path)
                    v = validate(bad)
                    rows.append({"family": fam, "mutant": name, "killed": not v["passed"],
                                 "caught_by": [c for c in ("image", "rederive", "determinism") if not v[c]["ok"]]})
    return rows


# ---------------------------------------------------------------- report

def run_all(per_qtype=3):
    return {"generator": run_generator_mutants(per_qtype),
            "answers": run_answer_mutants(per_qtype),
            "images": run_image_mutants()}


def to_markdown(res) -> str:
    g, a, im = res["generator"], res["answers"], res["images"]
    md = ["# Mutation testing report", "",
          "We break the factory on purpose and check that the validity checks reject the broken tasks. "
          "Reproduce with `python factory.py mutate`.", ""]

    k = sum(m["killed"] for m in g)
    md += [f"## 1. Generator bugs: {k} of {len(g)} mutants killed", "",
           "Each bug is patched into the generator, tasks are generated with the bug, and `validate()` runs as in "
           "production. *Rejected* = tasks the checks threw away. Tasks the bug did not change are rightly accepted.", "",
           "| mutant | family | bug | tasks made | rejected | killed |", "|---|---|---|---|---|---|"]
    md += [f"| `{m['mutant']}` | {m['family']} | {m['bug']} | {m['tasks']} | {m['rejected']} | "
           f"{'yes' if m['killed'] else '**NO**'} |" for m in g]

    solv = [r for r in a if r["has_independent_solver"]]
    nos = [r for r in a if not r["has_independent_solver"]]
    md += ["", f"## 2. Wrong reference answers", "",
           f"- Tasks with an independent solver: **{sum(r['killed_by_validator'] for r in solv)} of {len(solv)}** "
           f"wrong answers caught by re-derivation.",
           f"- Scorer: an oracle giving the true answer is marked wrong against the corrupted key in "
           f"**{sum(r['scorer_detects'] for r in a)} of {len(a)}** cases.",
           f"- Not covered by re-derivation (known gap, listed in Limitations): {len(nos)} tasks of types "
           f"{sorted({r['family'] + '/' + r['question_type'] for r in nos}) or 'none'}.", "",
           "| family | question types | wrong answers | caught |", "|---|---|---|---|"]
    by_f = defaultdict(list)
    for r in a:
        by_f[r["family"]].append(r)
    for f, rs in sorted(by_f.items()):
        md.append(f"| {f} | {len({r['question_type'] for r in rs})} | {len(rs)} | "
                  f"{sum(r['killed_by_validator'] for r in rs)} |")

    md += ["", f"## 3. Tampered images: {sum(r['killed'] for r in im)} of {len(im)} caught", "",
           "| mutant | caught | caught by |", "|---|---|---|"]
    by_m = defaultdict(list)
    for r in im:
        by_m[r["mutant"]].append(r)
    for name, desc, _ in IMAGE_MUTANTS:
        rs = by_m[name]
        checks = sorted({c for r in rs for c in r["caught_by"]})
        md.append(f"| {desc} | {sum(r['killed'] for r in rs)} / {len(rs)} | {', '.join(checks)} |")
    md.append("")
    return "\n".join(md)
