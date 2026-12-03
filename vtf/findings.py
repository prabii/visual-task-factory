"""Turn saved model answers (output/results/*.jsonl) into findings: strengths, weaknesses, and how sure we are.

- 95% Wilson confidence intervals, so a 100% on 20 questions isn't read as "perfect".
- Models with fewer than MIN_N image answers are listed but not used for conclusions.
- Vision gain = accuracy with the image minus accuracy without it (blind baseline).
- Look effect is PAIRED: the same question in the clean image vs its sketch / camera / scan version.
- Weak spots = question types where a model is clearly below its own overall accuracy.
"""
from __future__ import annotations

import json
import math
import os
from collections import defaultdict

MIN_N = 50
SANITY = {"oracle", "random"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def _pct(x):
    return "-" if x is None or x != x else f"{x:.0%}" if x in (0, 1) else f"{x:.1%}"


def _acc(rows):
    return sum(r["correct"] for r in rows) / len(rows) if rows else None


def load_results(rdir):
    res = {}
    for fn in sorted(os.listdir(rdir)):
        if not fn.endswith(".jsonl"):
            continue
        rows = []
        for line in open(os.path.join(rdir, fn), encoding="utf-8", errors="replace"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not r.get("error"):
                rows.append(r)
        if rows:
            res[fn[:-6]] = rows
    return res


def build(out="output") -> str:
    results = load_results(os.path.join(out, "results"))
    tasks = {}
    tp = os.path.join(out, "tasks.jsonl")
    if os.path.exists(tp):
        for line in open(tp, encoding="utf-8"):
            d = json.loads(line)
            tasks[d["id"]] = d

    md = ["# Findings: where vision models succeed and fail", "",
          f"Built by `python factory.py findings` from the saved answers in `{out}/results/`. "
          f"Conclusions use only models with at least {MIN_N} image answers; intervals are 95% Wilson intervals.", ""]

    # ---------------- leaderboard
    md += ["## Leaderboard", "", "| model | n (image) | accuracy with image | 95% CI | blind (no image) | vision gain | parse errors |",
           "|---|---|---|---|---|---|---|"]
    real = {}
    rows_lb = []
    for name, rows in results.items():
        img = [r for r in rows if r["with_image"]]
        blind = [r for r in rows if not r["with_image"]]
        if not img:
            continue
        a, b = _acc(img), _acc(blind)
        lo, hi = wilson(sum(r["correct"] for r in img), len(img))
        rows_lb.append((a, f"| {name}{'' if len(img) >= MIN_N or name in SANITY else ' *(small sample)*'} | {len(img)} | "
                           f"**{_pct(a)}** | {_pct(lo)}-{_pct(hi)} | {_pct(b)} | "
                           f"{'-' if b is None else f'{(a - b) * 100:+.0f} pts'} | {sum(r['parse_error'] for r in img)} |"))
        if name not in SANITY and len(img) >= MIN_N:
            real[name] = img
    md += [r for _, r in sorted(rows_lb, key=lambda x: -x[0])]
    md += ["", "`oracle` returns the answer key (must be 100%: proves scoring is wired correctly). "
               "`random` guesses (the chance floor).", ""]

    if not real:
        md.append(f"_No model has {MIN_N}+ answers yet: run `python factory.py bench --limit 200`._")
        return "\n".join(md)

    # ---------------- hardest question types across models
    md += ["## What is hard for every model", "",
           "Question types ranked by average accuracy over the models above (with image).", "",
           "| family / question type | " + " | ".join(real) + " | average |",
           "|---|" + "---|" * (len(real) + 1)]
    qt = sorted({(r["family"], r["question_type"]) for rows in real.values() for r in rows})
    ranked = []
    for f, q in qt:
        accs = []
        cells = []
        for name, rows in real.items():
            sub = [r for r in rows if r["family"] == f and r["question_type"] == q]
            a = _acc(sub)
            cells.append("-" if a is None else f"{_pct(a)} ({len(sub)})")
            if a is not None:
                accs.append(a)
        if accs:
            ranked.append((sum(accs) / len(accs), f"| {f} / {q} | " + " | ".join(cells) + f" | {_pct(sum(accs) / len(accs))} |"))
    ranked.sort(key=lambda x: x[0])
    md += [r for _, r in ranked]
    md.append("")

    # ---------------- per model: strengths, weaknesses, look and difficulty effect
    for name, img in real.items():
        overall = _acc(img)
        md += [f"## {name}", "", f"Overall with image: **{_pct(overall)}** (n={len(img)}).", ""]
        groups = defaultdict(list)
        for r in img:
            groups[(r["family"], r["question_type"])].append(r)
        weak = sorted([(k, v) for k, v in groups.items() if _acc(v) < overall and len(v) >= 3],
                      key=lambda kv: _acc(kv[1]))
        strong = [k for k, v in groups.items() if _acc(v) == 1 and len(v) >= 6]
        if weak:
            md.append("**Weak spots** (below its own average):")
            md += [f"- {f} / {q}: {_pct(_acc(v))} ({sum(r['correct'] for r in v)}/{len(v)})" for (f, q), v in weak[:6]]
        if strong:
            md.append(f"\n**Never wrong** (6+ questions each): " + ", ".join(f"{f}/{q}" for f, q in sorted(strong)))
        # difficulty
        by_lv = {lv: [r for r in img if r["difficulty"] == lv] for lv in ("easy", "medium", "hard", "expert")}
        md.append("\n**By difficulty:** " + ", ".join(f"{lv} {_pct(_acc(v))} (n={len(v)})" for lv, v in by_lv.items() if v))
        # paired look comparison: same base task, clean vs other style
        by_id = {r["id"]: r for r in img}
        pairs = defaultdict(lambda: [0, 0, 0])   # style -> [pairs, clean right, styled right]
        for r in img:
            if r.get("style", "clean") == "clean":
                continue
            base = by_id.get(r["id"].rsplit("-", 1)[0])
            if base:
                p = pairs[r["style"]]
                p[0] += 1
                p[1] += base["correct"]
                p[2] += r["correct"]
        if pairs:
            md.append("\n**Same question, different look (paired):** " + "; ".join(
                f"{s}: clean {_pct(c / n)} -> {s} {_pct(v / n)} (n={n})" for s, (n, c, v) in sorted(pairs.items())))
        # example failures
        wrong = [r for r in img if not r["correct"]][:4]
        if wrong:
            md += ["", "Example mistakes:", "", "| task | question | correct | model said |", "|---|---|---|---|"]
            for r in wrong:
                q = tasks.get(r["id"], {}).get("question", "")
                q = q.split(". ")[-1] if len(q) > 140 else q          # drop the long legend
                md.append(f"| {r['id']} | {q.replace('|', '/')[:120]} | {r['answer']} | {str(r['pred'])[:40]} |")
        md.append("")

    # ---------------- blind baseline: which questions can be guessed
    md += ["## Do the questions need the image?", ""]
    for name, rows in results.items():
        if name in SANITY:
            continue
        blind = [r for r in rows if not r["with_image"]]
        if len(blind) < MIN_N:
            continue
        by_t = defaultdict(list)
        for r in blind:
            by_t[r["question_type"]].append(r)
        top = sorted(by_t.items(), key=lambda kv: -_acc(kv[1]))[:3]
        md.append(f"- **{name}** without the image: {_pct(_acc(blind))} (n={len(blind)}). Most guessable types: "
                  + ", ".join(f"{q} {_pct(_acc(v))}" for q, v in top)
                  + ". Yes/no questions are ~50% by chance, which is why answers are balanced.")
    md.append("")
    return "\n".join(md)
