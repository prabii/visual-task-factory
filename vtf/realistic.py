"""Realistic image variants with Nano Banana (Gemini image model on Vertex AI).

Why a separate, reviewed set: image generators often change counts ("5 boxes" -> 6 boxes),
which would make the answer key wrong. So we never trust them blindly:

  1. Start from OUR code-drawn image (answer already known from the spec).
  2. Ask Nano Banana to EDIT it into a realistic photo while keeping every item, colour,
     empty slot and label exactly as it is (image-to-image keeps the layout far better
     than text-to-image).
  3. A human compares original vs realistic side by side (review.html) and marks each
     one yes/no in review.csv.
  4. Only approved images become tasks. The rejection rate is itself a reported finding:
     "image generators fail to preserve counts X% of the time".
"""
from __future__ import annotations

import csv
import html
import json
import os
import random
import time

from .task import Task

PROMPTS = {
    "warehouse": (
        "Turn this diagram into a realistic photograph of a metal warehouse storage rack, "
        "shot straight on with even lighting. Keep EXACTLY the same layout: the same number of shelves, "
        "the same number of slots per shelf, and every item in the same slot with the same type and colour "
        "(boxes with a tape stripe = cardboard boxes, barrels with hoops = plastic drums, crates with an X = "
        "wooden crates painted that colour). Empty slots must stay empty. Do not add, remove, merge or move any item. "
        "Keep the shelf labels 'Shelf 1', 'Shelf 2'... and the price list text exactly as written, as printed signs."
    ),
    "circuit": (
        "Redraw this circuit as a neat hand-drawn schematic on white engineering paper, photographed from above. "
        "Keep EXACTLY the same components, connections, junction dots and every label text (R1 = 20 Ω etc., battery voltage). "
        "Do not add, remove or reconnect anything."
    ),
}


def _image_bytes(response):
    for cand in response.candidates or []:
        for part in (cand.content.parts if cand.content else []) or []:
            if getattr(part, "inline_data", None) and part.inline_data.data:
                return part.inline_data.data
    return None


def make_realistic(tasks_path: str, out_dir: str, family: str, n: int, model: str, size: str, seed: int = 0):
    from google.genai import types
    from .models import vertex_client

    tasks = [Task.from_dict(json.loads(l)) for l in open(tasks_path, encoding="utf-8")]
    pool = [t for t in tasks if t.family == family]
    if not pool:
        raise SystemExit(f"No {family} tasks in {tasks_path}. Run 'generate' first.")
    random.Random(seed).shuffle(pool)
    # one realistic image per source image (several questions can share it later)
    seen, picked = set(), []
    for t in pool:
        if t.image_path not in seen:
            seen.add(t.image_path)
            picked.append(t)
        if len(picked) == n:
            break

    img_dir = os.path.join(out_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    client = vertex_client()
    rows, usage = [], {"images": 0, "failed": 0, "output_tokens": 0}
    for i, t in enumerate(picked):
        with open(t.image_path, "rb") as f:
            src = f.read()
        out_path = os.path.join(img_dir, f"{t.id}-real.png")
        data = None
        for attempt in range(5):
            try:
                kw = dict(response_modalities=["IMAGE"])
                try:
                    cfg = types.GenerateContentConfig(**kw, image_config=types.ImageConfig(image_size=size))
                except Exception:  # older SDKs without image_config
                    cfg = types.GenerateContentConfig(**kw)
                r = client.models.generate_content(
                    model=model, config=cfg,
                    contents=[types.Content(role="user", parts=[
                        types.Part.from_bytes(data=src, mime_type="image/png"),
                        types.Part.from_text(text=PROMPTS[family])])])
                data = _image_bytes(r)
                um = getattr(r, "usage_metadata", None)
                usage["output_tokens"] += getattr(um, "candidates_token_count", 0) or 0
                if data:
                    break
            except Exception as e:  # 429 means Google's shared capacity is busy: wait, don't give up
                if not any(s in str(e) for s in ("429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE")) or attempt == 4:
                    print(f"  {t.id}: failed ({str(e)[:120]})")
                    break
                time.sleep(15 * (attempt + 1))
        if not data:
            usage["failed"] += 1
            continue
        with open(out_path, "wb") as f:
            f.write(data)
        usage["images"] += 1
        rows.append(dict(id=t.id, original=t.image_path, realistic=out_path, approved=""))
        print(f"  [{i + 1}/{len(picked)}] {out_path}")

    with open(os.path.join(out_dir, "review.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "original", "realistic", "approved"])
        w.writeheader()
        w.writerows(rows)
    _write_review_html(out_dir, rows, tasks)
    json.dump({"model": model, "size": size, **usage}, open(os.path.join(out_dir, "usage.json"), "w"), indent=2)
    print(f"\n{usage['images']} realistic images ({usage['failed']} failed). "
          f"Now open {out_dir}/review.html, compare each pair, and write yes/no in the 'approved' column of review.csv.")


def _write_review_html(out_dir, rows, tasks):
    by_image = {}
    for t in tasks:
        by_image.setdefault(t.image_path, []).append(t)
    cards = []
    for r in rows:
        qs = "".join(f"<li>{html.escape(t.question[-160:])} → <b>{html.escape(str(t.answer))}</b></li>"
                     for t in by_image.get(r["original"], []))
        rel = lambda p: os.path.relpath(p, out_dir).replace(os.sep, "/")
        cards.append(f"""<div class=card><h3>{r['id']}</h3><div class=pair>
<figure><img src="{rel(r['original'])}"><figcaption>original (answer source)</figcaption></figure>
<figure><img src="{rel(r['realistic'])}"><figcaption>Nano Banana</figcaption></figure></div>
<p>Check: same number of items per shelf? same colours/types? empty slots still empty? labels readable?</p>
<ul>{qs}</ul></div>""")
    page = f"""<!doctype html><meta charset=utf-8><title>Review realistic images</title>
<style>body{{font-family:system-ui;margin:24px;background:#fafafa}}.card{{background:#fff;padding:16px;margin:16px 0;border-radius:8px;box-shadow:0 1px 3px #0002}}
.pair{{display:flex;gap:16px}}figure{{margin:0;flex:1}}img{{width:100%;border:1px solid #ddd}}</style>
<h1>Review: approve only images that match the original exactly</h1>
<p>Write <b>yes</b> or <b>no</b> in the <code>approved</code> column of review.csv, then run
<code>python factory.py realistic-accept</code>.</p>{''.join(cards)}"""
    open(os.path.join(out_dir, "review.html"), "w", encoding="utf-8").write(page)


def accept_reviewed(tasks_path: str, out_dir: str):
    """Build realistic/tasks.jsonl from approved rows: same questions and answers, realistic image."""
    rows = list(csv.DictReader(open(os.path.join(out_dir, "review.csv"), encoding="utf-8")))
    decided = [r for r in rows if r["approved"].strip().lower() in ("yes", "y", "no", "n")]
    ok = {r["original"]: r["realistic"] for r in rows if r["approved"].strip().lower() in ("yes", "y")}
    tasks = [Task.from_dict(json.loads(l)) for l in open(tasks_path, encoding="utf-8")]
    n = 0
    with open(os.path.join(out_dir, "tasks.jsonl"), "w", encoding="utf-8") as f:
        for t in tasks:
            if t.image_path in ok:
                t.id, t.image_path = t.id + "-real", ok[t.image_path]
                t.validation = {**t.validation, "human_review": "approved"}
                f.write(t.to_json() + "\n")
                n += 1
    stats = {"reviewed": len(decided), "approved": len(ok),
             "rejected": len(decided) - len(ok),
             "rejection_rate": round((len(decided) - len(ok)) / len(decided), 3) if decided else None,
             "tasks_written": n}
    json.dump(stats, open(os.path.join(out_dir, "review_stats.json"), "w"), indent=2)
    print(f"Approved {len(ok)}/{len(decided)} images -> {n} realistic tasks in {out_dir}/tasks.jsonl")
    print(f"Rejection rate {stats['rejection_rate']} (report this: how often the image model broke the layout)")
