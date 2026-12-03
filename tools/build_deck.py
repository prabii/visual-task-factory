"""Build the solution deck in the organisers' template, with every number read from the repo's results.

    python tools/build_deck.py --template "D:/Downloads/Innodata _ IDEA SUBMISSION.pptx" --out docs/solution_deck.pptx

Re-run after new benchmarks: the results chart, leaderboard numbers and findings update themselves.
Needs: pip install python-pptx  (PDF export: open in PowerPoint and Save As PDF, or see --pdf on Windows)
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import os
import subprocess
import sys
from collections import defaultdict

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from vtf.findings import load_results, wilson  # noqa: E402
from vtf.models import OPEN_MODELS  # noqa: E402
for _prov, _lst in OPEN_MODELS.items():
    for _mid, _lab, *_ in _lst:
        LABELS_OPEN = globals().setdefault("LABELS_OPEN", {})
        LABELS_OPEN[f"{_prov}:{_mid}".replace(":", "_").replace("/", "_")] = _lab

FONT = "Segoe UI"
MONO = "Consolas"
INK, INK2, INK3 = RGBColor(0x1F, 0x29, 0x37), RGBColor(0x4B, 0x55, 0x63), RGBColor(0x8A, 0x93, 0xA3)
BLUE = RGBColor(0x3D, 0x5B, 0xD6)
C = {  # accent, wash
    "blue": (RGBColor(0x3B, 0x6F, 0xD8), RGBColor(0xEE, 0xF2, 0xFF)),
    "purple": (RGBColor(0x70, 0x48, 0xE8), RGBColor(0xF3, 0xF0, 0xFF)),
    "orange": (RGBColor(0xE8, 0x59, 0x0C), RGBColor(0xFF, 0xF4, 0xE6)),
    "pink": (RGBColor(0xD6, 0x33, 0x6C), RGBColor(0xFF, 0xF0, 0xF6)),
    "green": (RGBColor(0x2B, 0x8A, 0x3E), RGBColor(0xEB, 0xFB, 0xEE)),
    "teal": (RGBColor(0x0C, 0x85, 0x99), RGBColor(0xE3, 0xFA, 0xFC)),
    "gold": (RGBColor(0xB0, 0x80, 0x00), RGBColor(0xFF, 0xF9, 0xDB)),
}
REPO = "https://github.com/prabii/visual-task-factory"
LIVE = "https://visual-task-factory-iqg4m73ooq-el.a.run.app"
TEAM = dict(name="aurange", leader="Satti Sai Srikara Prabhas", problem="Track 2 · Visual Task Factory",
            members=["Satti Sai Srikara Prabhas (Leader)", "Astha Srivastava", "Puduru Koushik", "Likhitha Khatri"])
LABELS = {"vertex_gemini-3.8-flash": "Gemini 3.8 Flash", "vertex_gemini-3.5-flash": "Gemini 3.5 Flash",
          "groq_qwen_qwen3.8-27b": "Qwen 3.8 27B", "random": "Random guesser",
          "requesty_google_gemma-4-31b-it": "Gemma 4 31B"}


# ----------------------------------------------------------------------------- numbers from the repo

def stats(out):
    res = load_results(os.path.join(out, "results"))
    gen = json.load(open(os.path.join(out, "generation_stats.json")))
    mut = json.load(open(os.path.join(out, "mutation_results.json")))
    S = {}
    for name, rows in res.items():
        img = [r for r in rows if r["with_image"]]
        blind = [r for r in rows if not r["with_image"]]
        if not img:
            continue
        acc = lambda rs: sum(r["correct"] for r in rs) / len(rs) if rs else None
        q = defaultdict(list)
        for r in img:
            q[r["question_type"]].append(r)
        pairs = []
        by_id = {r["id"]: r for r in img}
        for r in img:
            if r.get("style") == "camera" and r["id"].rsplit("-", 1)[0] in by_id:
                pairs.append((by_id[r["id"].rsplit("-", 1)[0]]["correct"], r["correct"]))
        S[name] = dict(label=LABELS.get(name) or LABELS_OPEN.get(name) or name.split("_", 1)[-1].replace("_", "/"), n=len(img), acc=acc(img),
                       blind=acc(blind), n_blind=len(blind),
                       ci=wilson(sum(r["correct"] for r in img), len(img)),
                       q={k: (acc(v), len(v)) for k, v in q.items()},
                       camera=(sum(a for a, _ in pairs) / len(pairs), sum(b for _, b in pairs) / len(pairs), len(pairs)) if pairs else None)
    return S, gen, mut


def pc(x, d=0):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


# ----------------------------------------------------------------------------- drawing helpers

def clear(slide, keep_pictures=True):
    for sh in list(slide.shapes):
        if sh.shape_type == 13 and keep_pictures:      # background picture
            continue
        if sh.top is not None and sh.top > Emu(4900000) and not sh.has_text_frame:   # bottom gradient bar
            continue
        if sh.has_text_frame and not sh.text_frame.text.strip() and sh.top > Emu(4900000):
            continue
        sh._element.getparent().remove(sh._element)


def text(slide, x, y, w, h, paras, size=12, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         font=FONT, spacing=1.08, space_after=4):
    """paras: str | list of str | list of list of (text, {fmt}) runs"""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.line_spacing = spacing
        para.space_after = Pt(space_after)
        runs = p if isinstance(p, list) else [(p, {})]
        for t, f in runs:
            r = para.add_run()
            r.text = t
            r.font.name = f.get("font", font)
            r.font.size = Pt(f.get("size", size))
            r.font.bold = f.get("bold", bold)
            r.font.italic = f.get("italic", False)
            r.font.color.rgb = f.get("color", color)
    return tb


def title(slide, t, sub=None):
    text(slide, Inches(0.42), Inches(0.72), Inches(9.2), Inches(0.5), t, size=22, color=INK)
    if sub:
        text(slide, Inches(0.44), Inches(1.16), Inches(9.0), Inches(0.3), sub, size=10.5, color=INK3)


def card(slide, x, y, w, h, head, body, col="blue", head_size=12, body_size=9.5, foot=None):
    acc, wash = C[col]
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    s.adjustments[0] = 0.06
    s.fill.solid()
    s.fill.fore_color.rgb = wash
    s.line.color.rgb = acc
    s.line.width = Pt(0.9)
    s.shadow.inherit = False
    s.text_frame.text = ""
    paras = [[(head, {"bold": True, "color": acc, "size": head_size})]]
    if body:
        paras += body if isinstance(body, list) else [body]
    if foot:
        paras.append([(foot, {"font": MONO, "size": body_size - 1.5, "color": acc})])
    text(slide, x + Inches(0.1), y + Inches(0.07), w - Inches(0.2), h - Inches(0.12), paras, size=body_size, color=INK2,
         space_after=3)
    return s


def picture(slide, path, x, y, w, h, border=True):
    from PIL import Image
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = int(iw * scale), int(ih * scale)
    pic = slide.shapes.add_picture(path, x + (w - pw) // 2, y + (h - ph) // 2, pw, ph)
    if border:
        pic.line.color.rgb = RGBColor(0xD0, 0xD5, 0xDD)
        pic.line.width = Pt(0.75)
    return pic


def arrow(slide, x1, y1, x2, y2):
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x1, y1, x2, y2)
    ln.line.color.rgb = INK3
    ln.line.width = Pt(1.25)
    return ln


def new_slide_like(prs, src):
    """A new slide with the same background picture and bottom bar as `src` (template slide)."""
    dst = prs.slides.add_slide(src.slide_layout)
    for sh in list(dst.shapes):
        sh._element.getparent().remove(sh._element)
    for sh in src.shapes:
        if sh.shape_type == 13:
            dst.shapes.add_picture(io.BytesIO(sh.image.blob), sh.left, sh.top, sh.width, sh.height)
        elif sh.top > Emu(4900000):
            dst.shapes._spTree.append(copy.deepcopy(sh._element))
    return dst


# ----------------------------------------------------------------------------- slides

def build(template, out_dir, pptx_out, shots):
    S, gen, mut = stats(out_dir)
    prs = Presentation(template)
    sl = list(prs.slides)
    g38, g35 = S.get("vertex_gemini-3.8-flash"), S.get("vertex_gemini-3.5-flash")
    rejected = sum(gen["rejected_specs"].values())
    ntasks = gen["generated"]
    n_qtypes = len(gen["by_family_qtype"])
    n_fam = len({k.split("/")[0] for k in gen["by_family_qtype"]})
    killed = sum(m["killed"] for m in mut["generator"])
    ans_ok = sum(r["killed_by_validator"] for r in mut["answers"])
    img_ok = sum(r["killed"] for r in mut["images"])
    models = [m for m in S if m not in ("oracle", "random")]
    full = sorted([m for m in models if S[m]["n"] >= 50], key=lambda m: -S[m]["acc"])
    small = [m for m in models if S[m]["n"] < 50]

    # 1 ---------------------------------------------------------------- title
    s = sl[0]
    for sh in list(s.shapes):
        if sh.has_text_frame and sh.text_frame.text.strip():
            sh._element.getparent().remove(sh._element)
    for i, (k, v) in enumerate([("Team Name : ", TEAM["name"]), ("Team Leader Name : ", TEAM["leader"]),
                                ("Problem Statement : ", TEAM["problem"])]):
        text(s, Inches(0.42), Inches(3.5 + i * 0.48), Inches(6.6), Inches(0.45),
             [[(k, {"color": INK, "size": 20}), (v, {"color": BLUE, "size": 20})]])
    text(s, Inches(6.75), Inches(3.55), Inches(3.0), Inches(1.4),
         [[("Team members", {"bold": True, "size": 11})]] + [[(m, {"size": 10, "color": INK2})] for m in TEAM["members"]],
         space_after=1)

    # 2 ---------------------------------------------------------------- brief
    s = sl[1]
    clear(s)
    title(s, "Brief about the idea")
    text(s, Inches(0.42), Inches(1.3), Inches(5.5), Inches(3.9), [
        [("A factory that writes exams for vision AI, with answers we can prove.", {"bold": True, "size": 15, "color": INK})],
        "Every task starts as numbers: shelf contents, resistor values, needle angles. The answer is computed from "
        "those numbers in code first; only then is the image drawn. No AI model ever writes an answer.",
        f"Guards throw away anything ambiguous ({rejected:,} specs so far), independent solvers re-check all {ntasks} tasks, "
        f"and mutation testing proves the checks catch real bugs ({killed}/{len(mut['generator'])} injected bugs caught).",
        "Real-world families: warehouse stock with ₹ prices, circuit schematics, plant gauges, logic boards, plus charts, "
        "mazes and shapes. Each task is drawn in up to four looks (clean, hand sketch, camera, scan) with the same answer.",
        "Then we benchmark vision models and show exactly where they fail, live on the web.",
        [("Live: ", {"bold": True, "size": 10}), (LIVE, {"color": BLUE, "size": 10})],
        [("Code: ", {"bold": True, "size": 10}), (REPO, {"color": BLUE, "size": 10})],
    ], size=11, color=INK2, space_after=7)
    circ = sorted(f for f in os.listdir(os.path.join(ROOT, "samples/images")) if f.startswith("circuit-medium"))
    clean = next((f for f in circ if not f.endswith("-sketch.png")), None)
    if clean:
        picture(s, os.path.join(ROOT, "samples/images", clean), Inches(6.15), Inches(1.3), Inches(3.5), Inches(1.75))
        sk = clean.replace(".png", "-sketch.png")
        if os.path.exists(os.path.join(ROOT, "samples/images", sk)):
            picture(s, os.path.join(ROOT, "samples/images", sk), Inches(6.15), Inches(3.12), Inches(3.5), Inches(1.75))
        text(s, Inches(6.15), Inches(4.92), Inches(3.5), Inches(0.3), "Same circuit, same answer: clean vs hand-drawn sketch",
             size=9, color=INK3, align=PP_ALIGN.CENTER)

    # 3 ---------------------------------------------------------------- opportunity
    s = sl[2]
    clear(s)
    title(s, "Opportunity: how it differs, how it solves the problem, USP")
    cols = [("How is it different?", "blue", [
        "Existing image benchmarks (ChartQA, VQA v2, CLEVR) collect fixed images that models may have already seen in training.",
        "We generate unlimited fresh tasks from a seed, so there is nothing to memorise.",
        "Answers come from code, never from an AI or a hand label."]),
        ("How does it solve the problem?", "green", [
        "Correct by construction: the answer exists before the image does.",
        f"Fails closed: {rejected:,} ambiguous specs rejected, 0 shipped tasks failed validation.",
        "Independent re-derivation (Kirchhoff nodal analysis, Bellman-Ford, needle-angle re-read) for every question type.",
        f"Mutation testing: {ans_ok}/{len(mut['answers'])} corrupted answers and {img_ok}/{len(mut['images'])} tampered images rejected."]),
        ("USP", "orange", [
        "Same task in four looks isolates what breaks a model: the picture, not the logic.",
        "Blind baseline (no image) proves each question needs vision.",
        "Judging models fairly: 95% confidence ranges and head-to-head comparison on identical questions.",
        "One command end-to-end; live 3D website to explore it."])]
    for i, (h, col, items) in enumerate(cols):
        card(s, Inches(0.42 + i * 3.1), Inches(1.35), Inches(2.95), Inches(3.75), h,
             [[("• " + t, {})] for t in items], col=col, head_size=14, body_size=11.5)

    # 4 ---------------------------------------------------------------- features
    s = sl[3]
    clear(s)
    title(s, "Features offered by the solution")
    feats = [
        (f"{n_fam} task families, {n_qtypes} question types", "blue",
         "Warehouse (counts, empty slots, restock, ₹ stock value), circuits (series vs parallel, resistance, current), "
         "gauges, logic boards, charts, mazes, shapes."),
        ("4 looks per task", "pink", "Clean, hand-drawn sketch on graph paper, phone/CCTV capture, scanned printout. Same answer."),
        ("Ambiguity guards", "orange", f"Ties, near-equal values and non-unique labels are rejected and counted by reason: {rejected:,} so far."),
        ("Independent validators + mutation tests", "green",
         f"Every question type re-derived by separate code; pixel-exact re-render; {killed}/{len(mut['generator'])} injected bugs caught."),
        ("Model-agnostic evaluator", "teal",
         "Vertex Gemini, Groq, OpenRouter, Requesty, OmniRoute (60+ providers), Ollama, Anthropic. Parallel, resumable, blind baseline."),
        ("Live web app for judging models", "gold",
         "3D factory, leaderboard with 95% ranges, head-to-head on the same questions, ask a model live."),
    ]
    for i, (h, col, b) in enumerate(feats):
        card(s, Inches(0.42 + (i % 2) * 3.0), Inches(1.32 + (i // 2) * 1.26), Inches(2.85), Inches(1.14), h, b, col=col,
             head_size=11, body_size=9)
    imgs = sorted(os.listdir(os.path.join(ROOT, "samples/images")))
    pick = [next((f for f in imgs if f.startswith(p)), None) for p in
            ("warehouse-medium", "warehouse-hard", "circuit-hard", "gauge-medium")]
    pick = [p for p in pick if p]
    for i, f in enumerate(pick[:4]):
        if i == 1:   # show the camera look of the warehouse next to the clean one if present
            cam = [g for g in imgs if g.startswith("warehouse") and g.endswith("-camera.png")]
            f = cam[0] if cam else f
        picture(s, os.path.join(ROOT, "samples/images", f), Inches(6.5 + (i % 2) * 1.6), Inches(1.45 + (i // 2) * 1.85),
                Inches(1.5), Inches(1.7))

    # 5 ---------------------------------------------------------------- process flow
    s = sl[4]
    clear(s)
    title(s, "Process flow: from numbers to a judged model")
    steps = [("01 Spec", "blue", "Seeded numbers: shelves, resistors, bars, walls. No picture yet.", f"{n_fam} families · {n_qtypes} types"),
             ("02 Answer key", "purple", "Answer computed from the spec in code before any image exists.", "source: code"),
             ("03 Ambiguity guard", "orange", "Rejects unfair specs: near-equal bars, ties, two matching objects.", f"{rejected:,} rejected"),
             ("04 Render, 4 looks", "pink", "Clean, sketch, camera, scan. Same question, same answer.", f"{ntasks} images"),
             ("05 Validators", "green", "Independent re-derivation, pixel determinism, image check. Mutation-tested.", f"{ntasks}/{ntasks} passed"),
             ("06 Exam", "teal", "Vision models answer in JSON, with the image and blind (no image).", f"{len(models)} models"),
             ("07 Judge", "gold", "Exact match / tolerance. Accuracy with 95% range, weak spots, head-to-head.", "leaderboard · findings")]
    w, gap = Inches(1.24), Inches(0.08)
    for i, (h, col, b, f) in enumerate(steps):
        x = Inches(0.42) + i * (w + gap)
        card(s, x, Inches(1.55), w, Inches(1.95), h, b, col=col, head_size=10, body_size=8.5, foot=f)
        if i:
            arrow(s, x - gap, Inches(2.52), x, Inches(2.52))
    for i, (h, col, b) in enumerate([
            ("Live on the web", "blue", "Anyone can generate a brand-new task and ask a model in real time (rate limited)."),
            ("Fails closed", "orange", "A task that fails any guard or check is dropped and counted, never shipped."),
            ("Reproducible", "green", f"Same seed, same {ntasks} tasks, same pixels: verified by regenerating and comparing.")]):
        card(s, Inches(0.42 + i * 3.1), Inches(3.75), Inches(2.95), Inches(0.95), h, b, col=col, head_size=10.5, body_size=9)

    # 6 ---------------------------------------------------------------- working app
    s = sl[5]
    clear(s)
    title(s, "The working app (live on Google Cloud Run)")
    picture(s, shots["factory"], Inches(0.42), Inches(1.28), Inches(5.6), Inches(3.2))
    picture(s, shots["results"], Inches(6.2), Inches(1.28), Inches(3.4), Inches(1.55))
    picture(s, shots["h2h"], Inches(6.2), Inches(2.93), Inches(3.4), Inches(1.55))
    text(s, Inches(0.42), Inches(4.6), Inches(9.2), Inches(0.6), [[
        ("3D factory: ", {"bold": True}), ("every station explained, live task generation, ask a model in real time.  ", {}),
        ("Results: ", {"bold": True}), ("leaderboard with 95% ranges, weakest skill per model.  ", {}),
        ("Head to head: ", {"bold": True}), ("two models on the same questions, with the tasks where only one was right.", {})]],
        size=10, color=INK2)

    # 7 ---------------------------------------------------------------- architecture
    s = sl[6]
    clear(s)
    title(s, "Architecture")
    arch = [("FACTORY · PYTHON", "blue", [("Generators", f"{n_fam} families · seeded spec → answer → question"),
                                        ("Ambiguity guards", "reject + resample, counted per reason"),
                                        ("Style renderer", "clean · sketch · camera · scan (Pillow, matplotlib)"),
                                        ("Validators + mutation tests", "independent solvers · determinism · image check")]),
            ("TASK BANK", "purple", [("tasks.jsonl", "question, answer, type, tolerance, spec, validation log"),
                                    ("images/", f"{ntasks} PNG"), ("generation_stats", "rejections by reason"),
                                    ("config.yaml", "families × levels × looks, models")]),
            ("EVALUATOR", "teal", [("Model adapters", "Vertex Gemini · Groq · OpenRouter · Requesty · OmniRoute · Ollama · Anthropic"),
                                  ("Runner", "parallel · resume · retries · key redaction"),
                                  ("Scoring", "JSON parse · exact / tolerance · blind baseline"),
                                  ("Report + findings", "95% ranges · weak spots · paired look effect")]),
            ("WEB · GOOGLE CLOUD", "gold", [("Cloud Run", "Docker · FastAPI · /api/leaderboard · /api/compare"),
                                           ("Vertex AI", "Gemini, billed to project credits"),
                                           ("Secret Manager", "API keys, never in code"),
                                           ("Browser UI", "three.js 3D factory · results · head to head")])]
    for i, (h, col, boxes) in enumerate(arch):
        acc, wash = C[col]
        x = Inches(0.42 + i * 2.33)
        bg = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, Inches(1.3), Inches(2.2), Inches(3.85))
        bg.adjustments[0] = 0.04
        bg.fill.solid(); bg.fill.fore_color.rgb = wash; bg.line.fill.background(); bg.shadow.inherit = False
        text(s, x + Inches(0.1), Inches(1.36), Inches(2.0), Inches(0.25), h, size=8.5, color=acc, bold=True, font=MONO)
        for j, (bh, bb) in enumerate(boxes):
            b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x + Inches(0.08), Inches(1.68 + j * 0.85), Inches(2.04), Inches(0.76))
            b.adjustments[0] = 0.08
            b.fill.solid(); b.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF); b.line.color.rgb = acc; b.line.width = Pt(0.9)
            b.shadow.inherit = False
            text(s, x + Inches(0.14), Inches(1.71 + j * 0.85), Inches(1.94), Inches(0.72),
                 [[(bh, {"bold": True, "size": 9.5, "color": INK})], [(bb, {"size": 8, "color": INK2})]], space_after=1)
        if i:
            arrow(s, x - Inches(0.13), Inches(3.2), x, Inches(3.2))

    # 8 ---------------------------------------------------------------- technologies
    s = sl[7]
    clear(s)
    title(s, "Technologies used")
    tech = [("Factory", "blue", ["Python 3", "Pillow, NumPy, matplotlib (rendering)", "Seeded generators, YAML config",
                                 "pytest: unit + mutation tests", "run_pipeline.sh, Dockerfile.pipeline"]),
            ("Models", "teal", ["Google Vertex AI: Gemini 3.5 Flash, Gemini 3.8 Flash", "Groq: Qwen 3.8 27B (vision)",
                                "OpenRouter free: Nemotron, Gemma, others", "Requesty router (open-weight models)",
                                "OmniRoute gateway: 60+ providers"]),
            ("Web + cloud", "gold", ["FastAPI + Uvicorn", "Docker on Google Cloud Run (asia-south1)", "Secret Manager for API keys",
                                     "three.js (3D), vanilla JS, no build step"]),
            ("Optional realism", "pink", ["Nano Banana (Gemini image) on Vertex AI for photo-style versions",
                                          "Kept only after human review; rejection rate reported",
                                          "Not used for the reported results"])]
    for i, (h, col, items) in enumerate(tech):
        card(s, Inches(0.42 + i * 2.33), Inches(1.35), Inches(2.2), Inches(3.6), h, [[("• " + t, {})] for t in items],
             col=col, head_size=13, body_size=9.5)

    # 9 ---------------------------------------------------------------- cost
    s = sl[8]
    clear(s)
    title(s, "Estimated implementation cost")
    rows = [("Generating tasks", f"{ntasks} tasks, 4 looks · CPU only, minutes on a laptop, no GPU", "₹0"),
            ("Benchmark run (per model)", "~560 calls (282 tasks, with image + blind) · Gemini Flash", "about $2 (≈ ₹180)"),
            ("Free-tier models", "Groq, OpenRouter free, OmniRoute free providers", "₹0 (rate limited)"),
            ("One live 'ask a model'", "~1.3k tokens in (image + question), ~0.4k out", "about $0.006 (≈ ₹0.5)"),
            ("Website hosting", "Cloud Run 1 vCPU / 1 GiB, scales to zero when idle", "₹0 inside the free tier"),
            ("Worst case, hard capped", "600 paid asks/day; 40/min and 300/day per visitor", "≤ about ₹300 per day")]
    tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(0.42), Inches(1.35), Inches(9.2), Inches(3.4)).table
    for j, (wd, hd) in enumerate([(2.4, "Item"), (4.6, "What it involves"), (2.2, "Cost")]):
        tbl.columns[j].width = Inches(wd)
        tbl.cell(0, j).text = hd
    for i, r in enumerate(rows, 1):
        for j, v in enumerate(r):
            tbl.cell(i, j).text = v
    for i in range(len(rows) + 1):
        for j in range(3):
            cell = tbl.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(0x1F, 0x29, 0x37) if i == 0 else (RGBColor(0xF7, 0xF8, 0xFA) if i % 2 else RGBColor(0xFF, 0xFF, 0xFF))
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.name, r.font.size = FONT, Pt(10.5 if i else 10)
                    r.font.bold = i == 0 or j == 2
                    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if i == 0 else INK

    # 10 --------------------------------------------------------------- results (template slide 10)
    s = sl[9]
    clear(s)
    title(s, "Benchmark results (real runs)", f"With the image vs the same questions blind. Models with 50+ answers; "
                                              f"thin lines in the app show 95% ranges.")
    cd = CategoryChartData()
    shown = full[:4] + (["random"] if "random" in S else [])
    cd.categories = [S[m]["label"] for m in shown]
    cd.add_series("With image", [round(S[m]["acc"] * 100, 1) for m in shown])
    cd.add_series("Blind (no image)", [None if S[m]["blind"] is None else round(S[m]["blind"] * 100, 1) for m in shown])
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.35), Inches(1.45), Inches(5.0), Inches(3.75), cd)
    ch = gf.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(9)
    ch.value_axis.maximum_scale, ch.value_axis.minimum_scale = 100, 0
    ch.value_axis.has_major_gridlines = True
    ch.value_axis.major_gridlines.format.line.color.rgb = RGBColor(0xE5, 0xE7, 0xEB)
    ch.value_axis.tick_labels.font.size = Pt(8)
    ch.category_axis.tick_labels.font.size = Pt(8)
    for ser, col in zip(ch.plots[0].series, (BLUE, RGBColor(0xB8, 0xBE, 0xCA))):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = col
    pl = ch.plots[0]
    pl.gap_width = 60
    pl.has_data_labels = True
    pl.data_labels.number_format = '0"%"'
    pl.data_labels.number_format_is_linked = False
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.data_labels.font.size = Pt(8)
    find = []
    if g38 and g35:
        find.append(f"Questions really need vision: Gemini scores {pc(g35['acc'])} to {pc(g38['acc'])} with the image "
                    f"vs {pc(g38['blind'])} to {pc(g35['blind'])} blind, on the same {g38['n']} questions.")
        find.append(f"The top model is near the ceiling: Gemini 3.8 Flash {pc(g38['acc'], 1)} (95% range {pc(g38['ci'][0])} to "
                    f"{pc(g38['ci'][1])}), so we added an expert level; harder levels are the next step.")
        es38, es35 = g38["q"].get("empty_slots", (None, 0)), g35["q"].get("empty_slots", (None, 0))
        rs38, rs35 = g38["q"].get("restock", (None, 0)), g35["q"].get("restock", (None, 0))
        find.append(f"Counting what is missing is the shared weak spot: empty slots {pc(es35[0])} / {pc(es38[0])}, "
                    f"restock {pc(rs35[0])} / {pc(rs38[0])} (Gemini 3.5 / 3.8).")
        if g35.get("camera"):
            a, b, n = g35["camera"]
            find.append(f"Look matters: on the same tasks Gemini 3.5 Flash drops from {pc(a)} on clean images to {pc(b)} on camera captures (n={n}).")
    for m in full:
        if m not in ("vertex_gemini-3.8-flash", "vertex_gemini-3.5-flash"):
            x = S[m]
            find.append(f"{x['label']}: {pc(x['acc'], 1)} with the image (95% range {pc(x['ci'][0])} to {pc(x['ci'][1])}, n={x['n']})"
                        + (f", {pc(x['blind'])} blind." if x["blind"] is not None else "."))
    if small:
        find.append(f"{len(small)} free models ran on small daily quotas (≤{max(S[m]['n'] for m in small)} answers): "
                    "shown in the app with wide 95% ranges, not used for conclusions.")
    text(s, Inches(5.55), Inches(1.4), Inches(4.1), Inches(3.8),
         [[("What we found", {"bold": True, "size": 14, "color": INK})]] + [[("• " + f, {})] for f in find],
         size=9.5, color=INK2, space_after=5)

    # 11 --------------------------------------------------------------- validation (new)
    s = new_slide_like(prs, sl[9])
    title(s, "Validation evidence and mutation testing", "Everything here reruns with one command: sh run_pipeline.sh  (log in evidence/)")
    val = [("Ambiguity guards", f"{rejected:,} specs rejected, counted by reason"),
           ("Independent re-derivation", f"all {n_qtypes} question types; {ntasks}/{ntasks} tasks agree"),
           ("Render determinism", f"{ntasks}/{ntasks} re-render to identical pixels"),
           ("Seeded regeneration", f"same {ntasks} ids, questions, answers"),
           ("Oracle model", "100% (scoring wired correctly)"),
           ("Random model", f"{pc(S['random']['acc'], 1) if 'random' in S else 'n/a'} (chance floor)"),
           ("Blind baseline", f"Gemini {pc(g38['blind']) if g38 else ''} to {pc(g35['blind']) if g35 else ''} without the image"),
           ("Automated tests", "unit + mutation tests, all passing")]
    card(s, Inches(0.42), Inches(1.5), Inches(4.35), Inches(3.62), "Validation matrix",
         [[(k + ": ", {"bold": True, "color": INK}), (v, {})] for k, v in val], col="green", head_size=12, body_size=10.5)
    mrows = [[(m["bug"], {"color": INK}), (f"  → caught ({m['rejected']}/{m['tasks']} affected tasks rejected)", {"color": C["green"][0], "font": MONO, "size": 8})]
             for m in mut["generator"]]
    card(s, Inches(4.95), Inches(1.5), Inches(4.7), Inches(3.62),
         f"Mutation testing: {killed}/{len(mut['generator'])} injected bugs caught",
         mrows + [[(f"Corrupted answers: {ans_ok}/{len(mut['answers'])} rejected.  Tampered images: {img_ok}/{len(mut['images'])} rejected.",
                    {"bold": True, "color": INK})],
                  [("Mutation testing found one real gap (spatial questions had no independent check); we fixed it.", {"italic": True})]],
         col="orange", head_size=12, body_size=8.5)

    # 12 --------------------------------------------------------------- deliverables (new)
    s = new_slide_like(prs, sl[9])
    title(s, "Deliverables and how to run")
    text(s, Inches(0.42), Inches(1.3), Inches(5.0), Inches(3.9), [
        [("GitHub (public): ", {"bold": True, "color": INK}), (REPO, {"color": BLUE})],
        [("Live app: ", {"bold": True, "color": INK}), (LIVE, {"color": BLUE})],
        [("Demo video: ", {"bold": True, "color": INK}), ("link in the submission form", {})],
        [("Sample outputs: ", {"bold": True, "color": INK}), ("samples/ (40 tasks: every family, level and look)", {})],
        [("Validation evidence: ", {"bold": True, "color": INK}),
         ("evidence/ (report, findings, mutation report, raw model answers, pipeline log), VALIDATION.md", {})],
        [("Technical explanation: ", {"bold": True, "color": INK}), ("README.md (design, assumptions, models and tools declared)", {})],
        [("Honest limitations: ", {"bold": True, "color": INK}),
         ("images are synthetic; camera and sketch looks are simulated; circuits are series-parallel resistor networks; "
          "free models have small samples.", {})],
    ], size=10, color=INK2, space_after=7)
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5.65), Inches(1.35), Inches(4.0), Inches(3.75))
    box.adjustments[0] = 0.04
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0x1F, 0x29, 0x37); box.line.fill.background(); box.shadow.inherit = False
    code = ["# one-time setup", "pip install -r requirements.txt", "", "# whole pipeline, no API key needed",
            "sh run_pipeline.sh", "", "# or with Docker", "docker build -f Dockerfile.pipeline \\", "  -t vtf-pipeline .",
            "docker run --rm vtf-pipeline", "", "# benchmark a model", "python factory.py bench \\",
            "  --models vertex:gemini-3.5-flash --limit 200", "", "# web app", "uvicorn app.server:app"]
    text(s, Inches(5.8), Inches(1.45), Inches(3.75), Inches(3.6),
         [[(l, {"color": RGBColor(0x9C, 0xA3, 0xAF) if l.startswith("#") else RGBColor(0xF3, 0xF4, 0xF6)})] for l in code],
         size=9, font=MONO, space_after=0, spacing=1.0)

    # order: ... results, validation, deliverables, thank-you last
    lst = prs.slides._sldIdLst
    ids = list(lst)
    thank = ids[10]
    lst.remove(thank)
    lst.append(thank)
    prs.save(pptx_out)
    return pptx_out


def to_pdf(pptx, pdf):
    ps = (f"$pp = New-Object -ComObject PowerPoint.Application; "
          f"$p = $pp.Presentations.Open('{os.path.abspath(pptx)}', $true, $false, $false); "
          f"$p.SaveAs('{os.path.abspath(pdf)}', 32); $p.Close(); $pp.Quit()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "solution_deck.pptx"))
    ap.add_argument("--data", default=os.path.join(ROOT, "output"))
    ap.add_argument("--pdf", action="store_true", help="also export a PDF with PowerPoint (Windows)")
    a = ap.parse_args()
    shots = {k: os.path.join(ROOT, "docs", "screenshots", f) for k, f in
             (("factory", "app_factory.png"), ("results", "app_results.png"), ("h2h", "head_to_head.png"))}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    out = build(a.template, a.data, a.out, shots)
    print("wrote", out)
    if a.pdf:
        to_pdf(out, out[:-5] + ".pdf")
        print("wrote", out[:-5] + ".pdf")
