#!/usr/bin/env python3
"""Visual Task Factory — CLI.

  python factory.py generate --config config.yaml
  python factory.py evaluate --model openai:gpt-4o-mini [--no-image-baseline]
  python factory.py report
  python factory.py findings                                (strengths / weaknesses per model)
  python factory.py export                                  (samples/ + evidence/ for the repo)
  python factory.py mutate                                  (mutation testing of the validity checks)
  python factory.py probe --provider groq                   (which Groq models can see images)
  python factory.py bench --limit 30                        (all models in config.yaml)
  python factory.py realistic --family warehouse --n 10     (Nano Banana, then human review)
  python factory.py realistic-accept
  python factory.py evaluate --model vertex:gemini-3.5-flash --tasks output/realistic/tasks.jsonl --tag realistic
"""
from __future__ import annotations

import argparse
import json
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from collections import Counter, defaultdict
from itertools import zip_longest

import yaml

from vtf.generators import QTYPES, QTYPES_FOR, REGISTRY
from vtf.models import get_model
from vtf.scoring import score
from vtf.task import Rejected, Task
from vtf.validators import validate
from vtf.styles import render as styled_render


def load_dotenv(path=".env"):
    """Read KEY=value lines from .env into the environment (no extra package needed).
    Variables already set in the shell win. Keys never leave your machine except to the API you call."""
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def cmd_generate(args):
    cfg = yaml.safe_load(open(args.config))
    out, rng = cfg["output_dir"], random.Random(cfg["seed"])
    img_dir = os.path.join(out, "images")
    os.makedirs(img_dir, exist_ok=True)
    tasks, rejections, failed = [], Counter(), []
    # main bank first, then the extra "expert" set from its own config section, so adding expert tasks
    # never changes the tasks (and saved answers) of the main bank
    plan = [(fam, level, n) for fam, per_level in cfg["families"].items() for level, n in per_level.items()]
    plan += [(fam, "expert", n) for fam, n in (cfg.get("expert") or {}).items()]
    for fam, level, n in plan:
        if True:
            made = attempts = slot_tries = skip = 0
            while made < n:
                attempts += 1
                if attempts > n * 400:
                    raise RuntimeError(f"{fam}/{level}: rejection rate too high")
                slot_tries += 1
                if slot_tries > 150:  # this question type can't be made at this level -> move on
                    skip, slot_tries = skip + 1, 0
                tid = f"{fam}-{level}-{made:04d}"
                qlist = QTYPES_FOR[fam].get(level, QTYPES[fam])
                qtype = qlist[(made + skip) % len(qlist)]  # rotate -> balanced mix
                try:
                    t = REGISTRY[fam](rng, tid, level, img_dir, qtype=qtype)
                except Rejected as e:
                    rejections[f"{fam}: {e}"] += 1
                    continue
                # balance yes/no answers so "always answer yes" can't score well
                if t.answer_type == "bool" and t.answer != ((made // len(qlist)) % 2 == 0):
                    rejections[f"{fam}: rebalancing yes/no answers"] += 1
                    continue
                t.validation = validate(t)
                if not t.validation["passed"]:
                    failed.append(t.id)
                    continue
                tasks.append(t)
                # same task, other looks: identical question + answer, different image
                for style in cfg.get("styles", {}).get(fam, []):
                    if style == "clean":
                        continue
                    v = Task.from_dict(json.loads(t.to_json()))
                    v.id, v.style = f"{t.id}-{style}", style
                    v.spec["style_seed"] = made * 31 + len(fam)
                    v.image_path = f"{img_dir}/{v.id}.png"   # forward slashes on every OS
                    styled_render(fam, v.spec, style, v.image_path)
                    v.validation = validate(v)
                    if v.validation["passed"]:
                        tasks.append(v)
                    else:
                        failed.append(v.id)
                made += 1
                slot_tries = 0
    with open(os.path.join(out, "tasks.jsonl"), "w") as f:
        for t in tasks:
            f.write(t.to_json() + "\n")
    stats = {"generated": len(tasks), "failed_validation_count": len(failed),
             "failed_validation_examples": sorted(set(failed))[:20],
             "rejected_specs": dict(rejections),
             "by_family_qtype": Counter(f"{t.family}/{t.question_type}" for t in tasks),
             "by_style": Counter(f"{t.family}/{t.style}" for t in tasks)}
    json.dump(stats, open(os.path.join(out, "generation_stats.json"), "w"), indent=2)
    print(f"Generated {len(tasks)} tasks -> {out}/tasks.jsonl "
          f"({sum(rejections.values())} ambiguous specs rejected, {len(failed)} failed validation)")


def load_tasks(out, path=None):
    return [Task.from_dict(json.loads(l)) for l in open(path or os.path.join(out, "tasks.jsonl"), encoding="utf-8")]


def balanced_sample(tasks, n):
    """Pick ~n tasks spread evenly over (family, difficulty, question type) instead of the first n,
    and keep each picked task's other looks (sketch / camera / scan) so style comparisons are paired.
    Deterministic, so every model gets the same questions. The small expert set is always included in full."""
    expert = [t for t in tasks if t.difficulty == "expert"]
    tasks = [t for t in tasks if t.difficulty != "expert"]
    variants = defaultdict(list)
    for t in tasks:
        if t.style != "clean":
            variants[t.id.rsplit("-", 1)[0]].append(t)
    base = [t for t in tasks if t.style == "clean"]
    per = len(tasks) / max(1, len(base))           # average images per clean task
    picked = _balanced(base, max(1, round(n / per)))
    out = []
    for t in picked:
        out.append(t)
        out += variants.get(t.id, [])
    return sorted(out + expert, key=lambda t: t.id)


def _balanced(tasks, n):
    groups = defaultdict(list)
    for t in tasks:
        groups[(t.family, t.difficulty, t.question_type)].append(t)
    # order groups so families alternate: fam A grp0, fam B grp0, ..., fam A grp1, ...
    per_family = defaultdict(list)
    for k in sorted(groups, key=lambda k: (k[0], ["easy", "medium", "hard"].index(k[1]), k[2])):
        per_family[k[0]].append(k)
    # within a family, alternate difficulty so a small n still covers easy/medium/hard
    for fam, ks in per_family.items():
        by_lv = [[k for k in ks if k[1] == lv] for lv in ("easy", "medium", "hard")]
        per_family[fam] = [k for trio in zip_longest(*by_lv) for k in trio if k]
    order = [k for row in zip_longest(*per_family.values()) for k in row if k]
    out, i = [], 0
    while len(out) < min(n, len(tasks)):
        for k in order:
            if i < len(groups[k]) and len(out) < n:
                out.append(groups[k][i])
        i += 1
    return sorted(out, key=lambda t: t.id)


def cmd_evaluate(args):
    tasks = load_tasks(args.out, args.tasks)
    if args.limit:
        tasks = balanced_sample(tasks, args.limit)
    model = get_model(args.model)
    modes = [True] + ([False] if args.no_image_baseline else [])
    os.makedirs(os.path.join(args.out, "results"), exist_ok=True)
    tag = f"__{args.tag}" if args.tag else ""
    fname = os.path.join(args.out, "results", model.name.replace(":", "_").replace("/", "_") + tag + ".jsonl")
    # resume: keep answers we already paid for (re-running only redoes missing/failed ones)
    done = {}
    if os.path.exists(fname) and not args.fresh:
        for l in open(fname, encoding="utf-8", errors="replace"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if not r.get("error"):
                done[(r["id"], r["with_image"])] = r
    if done:
        print(f"  resuming: {len(done)} answers already saved, skipping them")
    jobs = [(t, w) for t in tasks for w in modes]
    lock = threading.Lock()
    counter = {"n": 0}

    def run(job):
        t, use_image = job
        if (t.id, use_image) in done:
            return done[(t.id, use_image)]
        t0 = time.time()
        try:
            raw, err = model(t, use_image=use_image), None
        except Exception as e:  # keep going; record the failure
            from vtf.models import redact
            raw, err = None, redact(repr(e))[:300]
        s = score(t, raw)
        with lock:
            counter["n"] += 1
            print(f"  [{counter['n']}/{len(jobs) - len(done)}] {t.id} img={use_image} "
                  f"{'OK ' if s['correct'] else ('ERR' if err else 'X  ')} {time.time() - t0:5.1f}s "
                  f"pred={str(s['pred'])[:30]!r}" + (f" {err[:90]}" if err else ""), flush=True)
        return {"id": t.id, "family": t.family, "question_type": t.question_type, "style": t.style,
                "difficulty": t.difficulty, "with_image": use_image, "answer": t.answer, "raw": raw,
                "error": err, "seconds": round(time.time() - t0, 2), **s}

    with open(fname, "w", encoding="utf-8") as f, ThreadPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(run, jobs):          # map keeps the original order
            f.write(json.dumps(row, default=str) + "\n")
            f.flush()  # save every answer immediately
    print(f"Wrote {fname}")


def _acc(rows):
    return (sum(r["correct"] for r in rows) / len(rows)) if rows else float("nan")


def cmd_report(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rdir = os.path.join(args.out, "results")
    md = ["# Evaluation report\n"]
    summary, leaderboard = {}, []
    for fn in sorted(os.listdir(rdir)):
        if not fn.endswith(".jsonl"):
            continue
        rows = []
        for l in open(os.path.join(rdir, fn), encoding="utf-8", errors="replace"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if not r.get("error"):
                rows.append(r)
        name = fn[:-6]
        img = [r for r in rows if r["with_image"]]
        noimg = [r for r in rows if not r["with_image"]]
        md.append(f"## {name}\n")
        md.append(f"- Accuracy with image: **{_acc(img):.1%}** (n={len(img)})")
        if noimg:
            md.append(f"- Accuracy without image (leakage baseline): {_acc(noimg):.1%}")
        md.append(f"- Parse errors: {sum(r['parse_error'] for r in img)}\n")
        for key in ("family", "style", "difficulty", "question_type"):
            groups = defaultdict(list)
            for r in img:
                groups[r.get(key, "clean")].append(r)
            md.append(f"| {key} | n | accuracy |\n|---|---|---|")
            md += [f"| {k} | {len(v)} | {_acc(v):.1%} |" for k, v in sorted(groups.items())]
            md.append("")
        # tasks answered correctly WITHOUT the image are suspicious -> flag for review
        if noimg:
            leaks = [r["id"] for r in noimg if r["correct"]]
            md.append(f"Tasks answered correctly without the image (review for leakage / chance): {len(leaks)}\n")
        leaderboard.append((name, _acc(img), _acc(noimg) if noimg else None, len(img)))
        summary[name] = {lv: _acc([r for r in img if r["difficulty"] == lv]) for lv in ("easy", "medium", "hard")}

    if leaderboard:
        lb = ["## Leaderboard\n", "| model | with image | without image | n |", "|---|---|---|---|"]
        lb += [f"| {n} | {a:.1%} | {'' if b is None else f'{b:.1%}'} | {k} |"
               for n, a, b, k in sorted(leaderboard, key=lambda x: -x[1])]
        md[1:1] = lb + [""]
    if summary:
        fig, ax = plt.subplots(figsize=(6, 4))
        for name, d in summary.items():
            ax.plot(list(d), list(d.values()), marker="o", label=name)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("accuracy")
        ax.set_title("Accuracy by difficulty")
        ax.legend()
        fig.tight_layout()
        fig.savefig(os.path.join(args.out, "accuracy_by_difficulty.png"))
        md.append("![accuracy by difficulty](accuracy_by_difficulty.png)\n")
    open(os.path.join(args.out, "report.md"), "w").write("\n".join(md))
    print(f"Wrote {args.out}/report.md")


def cmd_probe(args):
    from vtf.models import probe_provider
    res = probe_provider(args.provider)
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, f"available_models_{args.provider}.json")
    json.dump(res, open(path, "w"), indent=2)
    vis = [r["model"] for r in res if r["vision"]]
    print(f"\n{len(vis)} of {len(res)} {args.provider} models can see images: {vis}")
    print(f"Saved to {path}. 'bench' uses them automatically via '{args.provider}:auto' in config.yaml.")


def _expand_models(cfg, out):
    models = []
    for m in cfg.get("models", []):
        if m.endswith(":auto"):
            prov = m.split(":")[0]
            path = os.path.join(out, f"available_models_{prov}.json")
            if not os.path.exists(path):
                print(f"  ({m}: run 'python factory.py probe --provider {prov}' first; skipping)")
                continue
            models += [f"{prov}:{r['model']}" for r in json.load(open(path)) if r["vision"]]
        else:
            models.append(m)
    return models


def cmd_bench(args):
    """Run every model in config.yaml (or --models), several at once with --parallel, then build the report."""
    cfg = yaml.safe_load(open(args.config))
    if args.models:
        cfg = {**cfg, "models": [m.strip() for m in args.models.split(",") if m.strip()]}
    models = _expand_models(cfg, args.out)
    print(f"Benchmarking {len(models)} models ({args.parallel} at a time): {models}")

    def one(spec):
        print(f"\n=== {spec} ===", flush=True)
        ns = argparse.Namespace(model=spec, out=args.out, limit=args.limit, tasks=None, tag="", fresh=args.fresh,
                                workers=args.workers, no_image_baseline=not args.skip_baseline)
        try:
            cmd_evaluate(ns)
        except SystemExit as e:
            print(f"  skipped {spec}: {e}", flush=True)
        except Exception as e:
            from vtf.models import redact
            print(f"  {spec} failed: {redact(e)}", flush=True)

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as ex:
        list(ex.map(one, models))
    cmd_report(argparse.Namespace(out=args.out))


def cmd_findings(args):
    """Strengths / weaknesses of each model, with confidence intervals -> output/findings.md"""
    from vtf.findings import build
    md = build(args.out)
    open(os.path.join(args.out, "findings.md"), "w", encoding="utf-8").write(md)
    print(f"Wrote {args.out}/findings.md")


def cmd_export(args):
    """Copy a small judge-friendly sample and all evidence out of output/ (which is not committed):
    samples/  : every family x look x difficulty, images + questions + answers + a browsable index
    evidence/ : report, findings, mutation report, generation stats, raw model answers"""
    import shutil
    from vtf.models import redact
    tasks = load_tasks(args.out)
    if os.path.isdir("samples"):
        shutil.rmtree("samples")
    os.makedirs("samples/images")
    # one question per family x difficulty (rotating question types), shown in every look it was rendered in,
    # so the sample also demonstrates "same question, same answer, different image"
    variants = defaultdict(list)
    for t in tasks:
        if t.style != "clean":
            variants[t.id.rsplit("-", 1)[0]].append(t)
    used_q, picked = defaultdict(set), []
    for fam in REGISTRY:
        for lv in ("easy", "medium", "hard", "expert"):
            cands = [t for t in tasks if t.family == fam and t.difficulty == lv and t.style == "clean"]
            if not cands:
                continue
            t = next((c for c in cands if c.question_type not in used_q[fam]), cands[0])
            used_q[fam].add(t.question_type)
            picked += [t] + variants.get(t.id, [])
    gallery = ["# Sample tasks", "", "A fixed slice of the task bank: every family, difficulty and look. "
               "Regenerate the full bank with `python factory.py generate` (same seed, same tasks).", ""]
    with open("samples/tasks_sample.jsonl", "w", encoding="utf-8") as f:
        for t in picked:
            dst = f"samples/images/{os.path.basename(t.image_path)}"
            shutil.copy(t.image_path.replace("\\", "/"), dst)
            d = json.loads(t.to_json())
            d["image_path"] = f"images/{os.path.basename(t.image_path)}"
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
            q = t.question.split(". ")[-1] if t.family == "warehouse" else t.question
            gallery += [f"### {t.id}  ({t.family}, {t.difficulty}, {t.style} look, `{t.question_type}`)", "",
                        f"![{t.id}](images/{os.path.basename(t.image_path)})", "",
                        f"**Q:** {q}  ", f"**Answer:** `{t.answer}`  ",
                        f"**Checks:** independent re-derivation = `{t.validation['rederive'].get('independent_answer', 'n/a')}`, "
                        f"image ok = {t.validation['image']['ok']}, re-render identical = {t.validation['determinism']['ok']}", ""]
    open("samples/README.md", "w", encoding="utf-8").write("\n".join(gallery))
    os.makedirs("evidence/results", exist_ok=True)
    for fn in ("report.md", "findings.md", "mutation_report.md", "mutation_results.json",
               "generation_stats.json", "accuracy_by_difficulty.png"):
        if os.path.exists(os.path.join(args.out, fn)):
            shutil.copy(os.path.join(args.out, fn), os.path.join("evidence", fn))
    for fn in sorted(os.listdir(os.path.join(args.out, "results"))):
        if fn.endswith(".jsonl"):                     # raw answers; keys were never written, redact again anyway
            txt = open(os.path.join(args.out, "results", fn), encoding="utf-8", errors="replace").read()
            open(os.path.join("evidence/results", fn), "w", encoding="utf-8").write(redact(txt))
    print(f"Exported {len(picked)} sample tasks -> samples/, evidence -> evidence/")


def cmd_mutate(args):
    """Mutation testing: break generators / answers / images on purpose and show the checks reject them."""
    from vtf.mutation import run_all, to_markdown
    res = run_all(per_qtype=args.per_qtype)
    os.makedirs(args.out, exist_ok=True)
    json.dump(res, open(os.path.join(args.out, "mutation_results.json"), "w"), indent=2)
    md = to_markdown(res)
    open(os.path.join(args.out, "mutation_report.md"), "w", encoding="utf-8").write(md)
    g = res["generator"]
    print(f"Mutation testing: {sum(m['killed'] for m in g)}/{len(g)} generator bugs killed, "
          f"{sum(r['killed'] for r in res['images'])}/{len(res['images'])} tampered images caught "
          f"-> {args.out}/mutation_report.md")
    if not all(m["killed"] for m in g):
        raise SystemExit("some generator mutants survived")


def cmd_realistic(args):
    from vtf.realistic import make_realistic
    make_realistic(os.path.join(args.out, "tasks.jsonl"), os.path.join(args.out, "realistic"),
                   args.family, args.n, args.model, args.size)


def cmd_realistic_accept(args):
    from vtf.realistic import accept_reviewed
    accept_reviewed(os.path.join(args.out, "tasks.jsonl"), os.path.join(args.out, "realistic"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate"); g.add_argument("--config", default="config.yaml")
    e = sub.add_parser("evaluate"); e.add_argument("--model", required=True)
    e.add_argument("--out", default="output"); e.add_argument("--limit", type=int, default=0)
    e.add_argument("--no-image-baseline", action="store_true",
                   help="also ask every question WITHOUT the image to detect leakage")
    e.add_argument("--fresh", action="store_true", help="ignore saved answers and ask again")
    e.add_argument("--workers", type=int, default=6, help="parallel requests to the model")
    e.add_argument("--tasks", help="evaluate a different task file, e.g. output/realistic/tasks.jsonl")
    e.add_argument("--tag", default="", help="suffix for the results file, e.g. realistic")
    r = sub.add_parser("report"); r.add_argument("--out", default="output")
    pr = sub.add_parser("probe", help="find which models your key can use AND which can see images")
    pr.add_argument("--provider", default="groq"); pr.add_argument("--out", default="output")
    b = sub.add_parser("bench", help="run all models listed in config.yaml, then report")
    b.add_argument("--config", default="config.yaml"); b.add_argument("--out", default="output")
    b.add_argument("--limit", type=int, default=0)
    b.add_argument("--workers", type=int, default=6)
    b.add_argument("--skip-baseline", action="store_true", help="don't also ask without the image")
    b.add_argument("--models", default="", help="comma list instead of config.yaml, e.g. requesty:auto,vertex:gemini-3.5-flash")
    b.add_argument("--parallel", type=int, default=1, help="how many models to run at the same time")
    b.add_argument("--fresh", action="store_true", help="ignore saved answers and ask again")
    rl = sub.add_parser("realistic", help="make Nano Banana photo-style versions for human review")
    rl.add_argument("--family", default="warehouse", choices=["warehouse", "circuit"])
    rl.add_argument("--n", type=int, default=10)
    rl.add_argument("--model", default=os.environ.get("GEMINI_IMAGE_MODEL", "gemini-nano-banana-2.1"))
    rl.add_argument("--size", default="1K", choices=["1K", "2K"])
    rl.add_argument("--out", default="output")
    ex = sub.add_parser("export", help="copy samples + evidence out of output/ for the repository")
    ex.add_argument("--out", default="output")
    fi = sub.add_parser("findings", help="model strengths and weaknesses with confidence intervals")
    fi.add_argument("--out", default="output")
    mu = sub.add_parser("mutate", help="mutation testing: prove the checks reject deliberately broken tasks")
    mu.add_argument("--out", default="output"); mu.add_argument("--per-qtype", type=int, default=3)
    ra = sub.add_parser("realistic-accept", help="turn approved review.csv rows into realistic tasks")
    ra.add_argument("--out", default="output")
    a = p.parse_args()
    load_dotenv()
    {"generate": cmd_generate, "evaluate": cmd_evaluate, "report": cmd_report,
     "realistic": cmd_realistic, "probe": cmd_probe, "bench": cmd_bench, "mutate": cmd_mutate, "findings": cmd_findings, "export": cmd_export, "realistic-accept": cmd_realistic_accept}[a.cmd](a)


if __name__ == "__main__":
    main()
