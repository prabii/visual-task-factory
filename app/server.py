"""Web API + static site for the Visual Task Factory.

  uvicorn app.server:app --port 8080        (from the project root)

Endpoints
  GET  /api/overview          counts, rejections, styles, validation summary
  GET  /api/leaderboard       per-model accuracy (with / without image, by family, style, difficulty)
  GET  /api/tasks             browse tasks (filters: family, style, difficulty, q, offset, limit)
  GET  /api/task/{id}         one task + every model's answer
  POST /api/generate          make a brand-new task live (free, CPU only) with a step-by-step trace
  POST /api/ask               ask a real model a task live (rate limited + daily cap)
  GET  /api/models            which live models are available right now
"""
from __future__ import annotations

import json
import os
import random
import sys
import threading
import time
from collections import Counter, OrderedDict, defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import factory  # noqa: E402  (loads .env helper)
from vtf.generators import QTYPES, REGISTRY  # noqa: E402
from vtf.models import OPEN_MODELS, get_model, redact  # noqa: E402
from vtf.scoring import score  # noqa: E402
from vtf.styles import render as styled_render  # noqa: E402
from vtf.task import Rejected, Task  # noqa: E402
from vtf.validators import validate  # noqa: E402

factory.load_dotenv(os.path.join(ROOT, ".env"))
DATA = os.environ.get("VTF_DATA", os.path.join(ROOT, "output"))
LIVE_DIR = os.environ.get("VTF_LIVE_DIR", "/tmp/vtf_live")
os.makedirs(LIVE_DIR, exist_ok=True)

import re  # noqa: E402
OPEN_INFO = {f"{prov}:{mid}": dict(label=lab + (" (OpenRouter)" if prov == "openrouter" and "Gemma 4 31B" in lab else ""),
                                     maker=mk, price=pr, free=(pr == "free"), open=True)
             for prov, lst in OPEN_MODELS.items() for mid, lab, mk, pr in lst}


def _expand_live(specs):
    """'requesty:auto' / 'openrouter:auto' -> every curated open model that passed the image probe."""
    out = []
    for m in specs:
        prov, _, rest = m.partition(":")
        if rest == "auto" and prov in OPEN_MODELS:
            probe = os.path.join(DATA, f"available_models_{prov}.json")
            if not os.path.exists(probe):     # never probed = no key configured: don't offer these models
                continue
            ok = {r["model"] for r in json.load(open(probe)) if r["vision"]}
            out += [f"{prov}:{mid}" for mid, *_ in OPEN_MODELS[prov] if mid in ok]
        else:
            out.append(m)
    return out


LIVE_MODELS = _expand_live([m.strip() for m in re.split(r"[,;]", os.environ.get(
    "VTF_LIVE_MODELS", "vertex:gemini-3.5-flash;requesty:auto;openrouter:auto")) if m.strip()])
# a 'compare all models' click is one call per model, so the per-minute limit leaves room for that
PER_IP_PER_MIN = int(os.environ.get("VTF_RATE_PER_MIN", "40"))
PER_IP_PER_DAY = int(os.environ.get("VTF_RATE_PER_DAY", "300"))
GLOBAL_PER_DAY = int(os.environ.get("VTF_GLOBAL_PER_DAY", "5000"))      # all live calls (open models cost ~₹0.02 each)
PAID_PER_DAY = int(os.environ.get("VTF_PAID_PER_DAY", "600"))           # Gemini calls: caps the worst case near ₹300/day
STYLE_FOR = {"circuit": ["clean", "sketch"], "warehouse": ["clean", "camera"], "gauge": ["clean", "camera"],
             "logic": ["clean", "camera"], "bar_chart": ["clean", "scan"], "grid_path": ["clean"],
             "shapes_spatial": ["clean"]}

app = FastAPI(title="Visual Task Factory", docs_url="/api/docs")


# ----------------------------------------------------------------------------- data

def _rel_image(path: str) -> str:
    return "/data/images/" + os.path.basename(path.replace("\\", "/"))


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.load()

    def load(self):
        tp = os.path.join(DATA, "tasks.jsonl")
        self.tasks = OrderedDict()
        if os.path.exists(tp):
            for line in open(tp, encoding="utf-8"):
                t = Task.from_dict(json.loads(line))
                # task banks made on Windows store "output\\images\\x.png": point at the real file here
                t.image_path = os.path.join(DATA, "images", os.path.basename(t.image_path.replace("\\", "/")))
                self.tasks[t.id] = t
        self.stats = json.load(open(os.path.join(DATA, "generation_stats.json"))) \
            if os.path.exists(os.path.join(DATA, "generation_stats.json")) else {}
        self.results = defaultdict(dict)  # model -> {(id, with_image): row}
        rdir = os.path.join(DATA, "results")
        if os.path.isdir(rdir):
            for fn in sorted(os.listdir(rdir)):
                if fn.endswith(".jsonl"):
                    name = fn[:-6]
                    for line in open(os.path.join(rdir, fn), encoding="utf-8", errors="replace"):
                        try:
                            r = json.loads(line)
                        except ValueError:      # a half-written line from an interrupted run
                            continue
                        if r.get("id") in self.tasks and not r.get("error"):
                            self.results[name][(r["id"], r["with_image"])] = r
        self.live = OrderedDict()  # id -> Task (most recent 400)


store = Store()


_FILE_TO_SPEC = {s.replace(":", "_").replace("/", "_"): s for s in OPEN_INFO}


KNOWN_MODELS = {   # results-file stem fragment -> display info, for models not in OPEN_MODELS
    "groq_qwen_qwen3.8-27b": dict(label="Qwen 3.8 27B (Groq)", maker="Alibaba", price="free tier", free=True, open=True),
}


def model_info(name: str) -> dict:
    """name is a live spec ('requesty:google/gemma-4-31b-it') or a results file stem."""
    spec = _FILE_TO_SPEC.get(name, name)
    if spec in OPEN_INFO:
        return {"spec": spec, **OPEN_INFO[spec]}
    if name in ("oracle", "random"):
        return {"spec": name, "label": {"oracle": "Oracle (answer key)", "random": "Random guesser"}[name],
                "maker": "baseline", "price": "", "free": True, "open": True}
    for key, info in KNOWN_MODELS.items():
        if key in name:
            return {"spec": spec, **info}
    label = name.replace("vertex_", "").replace("vertex:", "").replace("groq_qwen_", "Qwen ").replace("_", " ")
    if name.startswith(("omniroute_", "omniroute:")):   # omniroute_<alias>_<model> -> "<model> (via OmniRoute)"
        rest = re.split(r"[_:/]", name, maxsplit=2)[-1]
        return {"spec": spec, "label": rest.replace("_", "/").split("/")[-1] + " (OmniRoute)", "maker": "",
                "price": "via OmniRoute", "free": False, "open": False}
    if "gemini" in label:
        label = label.replace("gemini-", "Gemini ").replace("-flash", " Flash").replace("-pro", " Pro")
    return {"spec": spec, "label": label, "maker": "Google" if "gemini" in name else "",
            "price": "paid (Google Cloud credits)" if "gemini" in name else "", "free": False, "open": False}


def pretty_model(name: str) -> str:
    return model_info(name)["label"]


def task_public(t: Task, with_spec=False) -> dict:
    d = {"id": t.id, "family": t.family, "style": t.style, "difficulty": t.difficulty,
         "question_type": t.question_type, "question": t.question, "answer": t.answer,
         "answer_type": t.answer_type, "tolerance": t.tolerance, "choices": t.choices,
         "image": t.image_path if t.image_path.startswith("/live/") else _rel_image(t.image_path)}
    if with_spec:
        d["validation"] = t.validation
        d["spec"] = t.spec
    return d


# ----------------------------------------------------------------------------- read APIs

@app.get("/api/overview")
def overview():
    ts = list(store.tasks.values())
    rej = store.stats.get("rejected_specs", {})
    reasons = Counter()
    for k, v in rej.items():
        fam, _, why = k.partition(": ")
        reasons[(fam, why)] += v
    checks = Counter()
    for t in ts:
        for name, res in (t.validation or {}).items():
            if isinstance(res, dict):
                checks[(name, res.get("ok", False))] += 1
    return {
        "tasks": len(ts),
        "by_family": Counter(t.family for t in ts),
        "by_style": Counter(t.style for t in ts),
        "by_difficulty": Counter(t.difficulty for t in ts),
        "question_types": {f: q for f, q in QTYPES.items()},
        "rejected_total": sum(rej.values()),
        "rejected_reasons": [{"family": f, "reason": r, "count": c} for (f, r), c in reasons.most_common()],
        "failed_validation": store.stats.get("failed_validation_count", 0),
        "checks": [{"check": k[0], "passed": k[1], "count": c} for k, c in checks.items()],
        "styles": STYLE_FOR,
        "expert_families": list(EXPERT_FAMILIES),
        "live_models": LIVE_MODELS,
    }


def _acc(rows):
    return round(sum(r["correct"] for r in rows) / len(rows), 4) if rows else None


def _wilson(rows, z=1.96):
    """95% Wilson interval: how far the true accuracy could be from the measured one, given n."""
    n = len(rows)
    if not n:
        return None, None
    p = sum(r["correct"] for r in rows) / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)


@app.get("/api/leaderboard")
def leaderboard():
    out = []
    for name, rows in store.results.items():
        img = [r for (i, w), r in rows.items() if w]
        noimg = [r for (i, w), r in rows.items() if not w]
        if len(img) < 10:     # too few answers to rank fairly (e.g. a free quota ran out)
            continue

        def by(key, src=None):
            g = defaultdict(list)
            for r in (img if src is None else src):
                g[r.get(key) or getattr(store.tasks[r["id"]], key, "clean")].append(r)
            return {k: {"acc": _acc(v), "n": len(v)} for k, v in sorted(g.items())}

        # paired style comparison: same underlying task, clean vs other look
        pairs = defaultdict(lambda: {"clean": [], "other": []})
        for r in img:
            t = store.tasks[r["id"]]
            base = t.id.rsplit("-", 1)[0] if t.style != "clean" else t.id
            other = (base, True) if t.style != "clean" else None
            if t.style != "clean" and (base, True) in rows:
                pairs[t.style]["clean"].append(rows[(base, True)])
                pairs[t.style]["other"].append(r)
        out.append({
            "model": name, "label": pretty_model(name), "maker": model_info(name)["maker"],
            "open": model_info(name)["open"], "free": model_info(name)["free"],
            "kind": "baseline" if name in ("oracle", "random") else "model",
            "acc_image": _acc(img), "acc_no_image": _acc(noimg), "n": len(img), "n_no_image": len(noimg),
            "ci": _wilson(img),
            "parse_errors": sum(r.get("parse_error", False) for r in img),
            "by_family": by("family"), "by_style": by("style"), "by_difficulty": by("difficulty"),
            "by_question_type": by("question_type"),
            "blind": {k: by(k.replace("by_", ""), noimg) for k in ("by_family", "by_style", "by_difficulty", "by_question_type")} if noimg else {},
            "style_pairs": {s: {"clean": _acc(p["clean"]), "styled": _acc(p["other"]), "n": len(p["other"])}
                            for s, p in pairs.items()},
        })
    # full benchmark runs first; models with only a small free-quota sample are listed after them
    for m in out:
        m["small_sample"] = m["kind"] == "model" and m["n"] < 100
        qs = [(v["acc"], k) for k, v in m["by_question_type"].items() if v["n"] >= 3]
        m["weakest"] = min(qs)[1] if qs and min(qs)[0] < 1 else None
    out.sort(key=lambda m: (m["kind"] != "model", m["small_sample"], -(m["acc_image"] or 0)))
    return out


@app.get("/api/compare")
def compare(a: str, b: str, limit: int = 24):
    """Two models on the SAME questions (with the image): per family / question type, and the tasks where
    exactly one of them was right."""
    if a not in store.results or b not in store.results:
        raise HTTPException(404, "unknown model")
    ra, rb = store.results[a], store.results[b]
    shared = [k for k in ra if k[1] and k in rb]

    def split(key):
        g = defaultdict(lambda: [[], []])
        for k in shared:
            t = store.tasks.get(k[0])
            if t is None:
                continue
            g[getattr(t, key)][0].append(ra[k])
            g[getattr(t, key)][1].append(rb[k])
        return {c: {"a": _acc(x), "b": _acc(y), "n": len(x)} for c, (x, y) in sorted(g.items())}

    disagree = []
    for k in shared:
        if ra[k]["correct"] != rb[k]["correct"] and k[0] in store.tasks:
            t = store.tasks[k[0]]
            disagree.append({**task_public(t), "a": {"correct": ra[k]["correct"], "pred": ra[k]["pred"]},
                             "b": {"correct": rb[k]["correct"], "pred": rb[k]["pred"]}})
    disagree.sort(key=lambda d: (d["a"]["correct"], d["family"], d["id"]))   # B-wins first, then A-wins
    return {"a": a, "b": b, "label_a": pretty_model(a), "label_b": pretty_model(b), "shared": len(shared),
            "acc_a": _acc([ra[k] for k in shared]), "acc_b": _acc([rb[k] for k in shared]),
            "a_only": sum(1 for d in disagree if d["a"]["correct"]), "b_only": sum(1 for d in disagree if d["b"]["correct"]),
            "by_family": split("family"), "by_question_type": split("question_type"),
            "disagreements": disagree[:limit]}


EXPERT_FAMILIES = ("warehouse", "circuit")   # families with the extra-hard level
FAMILY_WORDS = {"warehouse": "warehouse logistics rack shelf stock inventory", "circuit": "circuit electrical resistor resistance schematic",
                "gauge": "gauge gauges dial meter factory plant pressure", "logic": "logic board gate gates electronics pcb",
                "bar_chart": "chart bar graph business sales", "grid_path": "maze grid path robot robotics navigation",
                "shapes_spatial": "shapes shape geometry basics"}
STYLE_WORDS = {"clean": "clean diagram", "sketch": "sketch hand drawn pencil", "camera": "camera photo cctv", "scan": "scan scanned printout"}


def _search_text(t: Task) -> str:
    """everything a visitor might type: question, id, family / industry words, look, difficulty, question type"""
    return " ".join([t.question.lower(), t.id.lower(), FAMILY_WORDS.get(t.family, t.family), STYLE_WORDS.get(t.style, t.style),
                     t.difficulty, t.question_type.replace("_", " ")])


@app.get("/api/tasks")
def tasks(family: str = "", style: str = "", difficulty: str = "", q: str = "",
          offset: int = 0, limit: int = 48):
    words = q.lower().split()
    ts = [t for t in store.tasks.values()
          if (not family or t.family == family) and (not style or t.style == style)
          and (not difficulty or t.difficulty == difficulty)
          and all(w in _search_text(t) for w in words)]
    page = ts[offset: offset + min(limit, 200)]
    res = []
    for t in page:
        d = task_public(t)
        d["models"] = {m: {"correct": rows[(t.id, True)]["correct"], "pred": rows[(t.id, True)]["pred"]}
                       for m, rows in store.results.items() if (t.id, True) in rows and m not in ("oracle",)}
        res.append(d)
    return {"total": len(ts), "offset": offset, "items": res}


@app.get("/api/task/{tid}")
def task(tid: str):
    t = store.tasks.get(tid) or store.live.get(tid)
    if not t:
        raise HTTPException(404, "unknown task")
    d = task_public(t, with_spec=True)
    d["answers"] = [{"model": m, "label": pretty_model(m), "with_image": w, **{k: r[k] for k in ("pred", "correct", "raw")}}
                    for m, rows in store.results.items() for (i, w), r in rows.items() if i == tid]
    siblings = [x.id for x in store.tasks.values() if x.id != tid and
                (x.id.startswith(tid + "-") or tid.startswith(x.id + "-") or
                 (x.id.rsplit("-", 1)[0] == tid.rsplit("-", 1)[0] and x.style != "clean" and t.style != "clean"))]
    d["siblings"] = siblings
    return d


@app.get("/api/models")
def models():
    today = time.strftime("%Y-%m-%d")
    return {"live": LIVE_MODELS, "info": [{**model_info(m), "resting": _resting.get(m) == today} for m in LIVE_MODELS],
            "recommended": [m for m in LIVE_MODELS if m.startswith("vertex:") or m.startswith("requesty:google/gemma")],
            "limits": {"per_minute": PER_IP_PER_MIN, "per_day": PER_IP_PER_DAY,
                                            "global_per_day": GLOBAL_PER_DAY, "paid_per_day": PAID_PER_DAY}}


# ----------------------------------------------------------------------------- live generation

class GenReq(BaseModel):
    family: str = "circuit"
    difficulty: str = "medium"
    style: str = "clean"
    question_type: str | None = None
    seed: int | None = None


@app.post("/api/generate")
def generate(req: GenReq):
    levels = ("easy", "medium", "hard") + (("expert",) if req.family in EXPERT_FAMILIES else ())
    if req.family not in REGISTRY or req.difficulty not in levels:
        raise HTTPException(400, "unknown family or difficulty")
    if req.style not in STYLE_FOR[req.family]:
        raise HTTPException(400, f"style must be one of {STYLE_FOR[req.family]}")
    if req.question_type and req.question_type not in QTYPES[req.family]:
        raise HTTPException(400, "unknown question type")
    seed = req.seed if req.seed is not None else random.randrange(1 << 30)
    rng = random.Random(seed)
    trace, t0 = [], time.time()
    tid = f"live-{req.family}-{seed:x}"
    clean_path = os.path.join(LIVE_DIR, f"{tid}.png")
    for attempt in range(300):
        try:
            t = REGISTRY[req.family](rng, tid, req.difficulty, LIVE_DIR, qtype=req.question_type)
            break
        except Rejected as e:
            trace.append({"step": "rejected", "reason": str(e)})
    else:
        raise HTTPException(500, "could not make an unambiguous task, try again")
    t.image_path = clean_path
    if req.style != "clean":
        t.spec["style_seed"] = seed % 100000
        t.style = req.style
        t.id = f"{tid}-{req.style}"
        t.image_path = os.path.join(LIVE_DIR, f"{t.id}.png")
        styled_render(req.family, t.spec, req.style, t.image_path)
    t.validation = validate(t)
    t.image_path = "/live/" + os.path.basename(t.image_path)
    store.live[t.id] = t
    while len(store.live) > 400:
        store.live.popitem(last=False)
    d = task_public(t, with_spec=True)
    d["trace"] = {"rejected": trace[:12], "rejected_count": len(trace), "ms": int((time.time() - t0) * 1000),
                  "seed": seed}
    return d


# ----------------------------------------------------------------------------- live model calls

_hits = defaultdict(deque)  # ip -> timestamps
_day = {"date": time.strftime("%Y-%m-%d"), "count": 0, "paid": 0}
_rl_lock = threading.Lock()


def _check_rate(ip: str, paid: bool = False):
    now = time.time()
    with _rl_lock:
        today = time.strftime("%Y-%m-%d")
        if _day["date"] != today:
            _day.update(date=today, count=0, paid=0)
            _hits.clear()
        if _day["count"] >= GLOBAL_PER_DAY:
            raise HTTPException(429, "The daily budget for live AI calls is used up. Try again tomorrow.")
        if paid and _day["paid"] >= PAID_PER_DAY:
            raise HTTPException(429, "Today's budget for the paid Gemini model is used up. The free open-source models still work.")
        q = _hits[ip]
        while q and now - q[0] > 86400:
            q.popleft()
        if len(q) >= PER_IP_PER_DAY:
            raise HTTPException(429, f"You've used your {PER_IP_PER_DAY} live AI calls for today.")
        if sum(1 for x in q if now - x < 60) >= PER_IP_PER_MIN:
            raise HTTPException(429, f"Slow down: max {PER_IP_PER_MIN} live AI calls per minute.")
        q.append(now)
        _day["count"] += 1
        _day["paid"] += int(paid)


class AskReq(BaseModel):
    task_id: str
    model: str
    with_image: bool = True


_model_cache = {}
_resting = {}   # model -> date its free daily quota ran out


@app.post("/api/ask")
def ask(req: AskReq, request: Request):
    if req.model not in LIVE_MODELS:
        raise HTTPException(400, f"model must be one of {LIVE_MODELS}")
    t = store.live.get(req.task_id) or store.tasks.get(req.task_id)
    if not t:
        raise HTTPException(404, "unknown task (live tasks expire; generate a new one)")
    if _resting.get(req.model) == time.strftime("%Y-%m-%d"):
        raise HTTPException(429, f"{pretty_model(req.model)} has used up today's free quota. Try another model; it resets daily.")
    try:
        model = _model_cache.get(req.model)
        if model is None:
            model = get_model(req.model)
            if hasattr(model, "retries"):       # live visitors: fail fast instead of waiting minutes
                model.retries, model.timeout = 2, 40
            _model_cache[req.model] = model
    except SystemExit as e:
        raise HTTPException(503, f"{req.model} is not configured on this server.")
    ip = (request.headers.get("x-forwarded-for") or request.client.host or "?").split(",")[0].strip()
    _check_rate(ip, paid=req.model not in OPEN_INFO)
    disk_task = Task.from_dict(json.loads(t.to_json()))
    if disk_task.image_path.startswith("/live/"):
        disk_task.image_path = os.path.join(LIVE_DIR, os.path.basename(disk_task.image_path))
    try:
        t0 = time.time()
        raw = model(disk_task, use_image=req.with_image)
        ms = int((time.time() - t0) * 1000)
    except Exception as e:
        msg = redact(repr(e))
        print("ask failed:", req.model, msg[:500], flush=True)   # server log only, redacted
        if "per-day" in msg or "HTTP 402" in msg:
            _resting[req.model] = time.strftime("%Y-%m-%d")     # hide it from the picker for the rest of today
            raise HTTPException(429, f"{pretty_model(req.model)} has used up today's free quota. Try another model; it resets daily.")
        if "HTTP 429" in msg:
            raise HTTPException(429, f"{pretty_model(req.model)} is busy right now (free models allow few requests at once). Try again in a minute.")
        raise HTTPException(502, f"{pretty_model(req.model)} could not answer right now. Please try again.")
    s = score(t, raw)
    return {"model": req.model, "with_image": req.with_image, "raw": raw, "pred": s["pred"],
            "correct": s["correct"], "parse_error": s["parse_error"], "answer": t.answer, "ms": ms}


# ----------------------------------------------------------------------------- static

@app.get("/healthz")
def health():
    return {"ok": True, "tasks": len(store.tasks)}


app.mount("/data/images", StaticFiles(directory=os.path.join(DATA, "images")), name="images")
app.mount("/live", StaticFiles(directory=LIVE_DIR), name="live")
WEB = os.path.join(ROOT, "web")
if os.path.isdir(WEB):
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
