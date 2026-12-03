"""Model adapters. Every adapter takes (task, use_image) and returns raw text.

- oracle      : returns the reference answer (tests that the scoring pipeline is wired correctly)
- random      : guesses — the chance-level floor every real model must beat
- vertex      : Gemini on Google Cloud Vertex AI (service-account file; uses Google Cloud credits)
- groq / gemini / openai / openrouter / ollama / requesty / omniroute : OpenAI-compatible chat endpoints (see PROVIDERS)
  Keys come from <PROVIDER>_API_KEY, or from a file named in <PROVIDER>_KEY_FILE.
- anthropic   : Anthropic Messages API (set ANTHROPIC_API_KEY)

Swap in the organisers' API by editing / adding an adapter here — nothing else needs to change.
Keys are read from the environment only. Never commit them.
"""
from __future__ import annotations

import base64
import json
import os
import random
import re
import time
import urllib.request

from .task import Task

ANSWER_FORMAT = {
    "label": "a single word or name",
    "int": "an integer",
    "float": "a number",
    "bool": "true or false",
}


def build_prompt(task: Task, use_image: bool) -> str:
    lines = []
    if not use_image:
        lines.append("(No image is provided. Answer as best you can.)")
    lines.append(task.question)
    if task.choices:
        lines.append(f"Choose from: {', '.join(task.choices)}.")
    lines.append(f'Reply with only JSON: {{"answer": <{ANSWER_FORMAT[task.answer_type]}>}}')
    return "\n".join(lines)


def _b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _post(url, headers, body, retries=6, timeout=120):
    import urllib.error
    data = json.dumps(body).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers={**headers, "content-type": "application/json",
                                                                  "user-agent": "visual-task-factory/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            daily = e.code == 429 and ("per-day" in detail or "per day" in detail.lower())
            if e.code == 402 or daily:   # out of credit / daily free quota: retrying won't help today
                raise RuntimeError(redact(f"HTTP {e.code}: {detail}")) from None
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                wait = float(e.headers.get("retry-after") or 0) or 5 * (attempt + 1)  # rate limit: wait, then retry
                time.sleep(min(wait, 60))
                continue
            raise RuntimeError(redact(f"HTTP {e.code}: {detail}")) from None
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)


class Oracle:
    name = "oracle"
    def __call__(self, task, use_image=True):
        return json.dumps({"answer": task.answer})


class RandomGuess:
    name = "random"
    def __init__(self, seed=0):
        self.rng = random.Random(seed)
    def __call__(self, task, use_image=True):
        if task.choices:
            a = self.rng.choice(task.choices)
        elif task.answer_type == "bool":
            a = self.rng.choice([True, False])
        else:
            a = self.rng.randint(0, 20)
        return json.dumps({"answer": a})


PROVIDERS = {
    # prefix: (API key env var, base URL env var, default base URL)
    "openai": ("OPENAI_API_KEY", "OPENAI_BASE_URL", "https://api.openai.com/v1"),
    "groq":   ("GROQ_API_KEY",   "GROQ_BASE_URL",   "https://api.groq.com/openai/v1"),
    "gemini": ("GEMINI_API_KEY", "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"),
    "openrouter": ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    "ollama": ("OLLAMA_API_KEY", "OLLAMA_BASE_URL", "http://localhost:11434/v1"),  # free, runs locally
    # one key, hundreds of models incl. open-weight vision models (Gemma, Qwen, Llama, Mistral, GLM, ...)
    "requesty": ("REQUESTY_API_KEY", "REQUESTY_BASE_URL", "https://router.requesty.ai/v1"),
    # OmniRoute (github.com/diegosouzapw/OmniRoute, MIT): a self-hosted gateway, one OpenAI-compatible endpoint in
    # front of 60+ providers incl. free tiers (NVIDIA NIM, Groq, Cerebras, Qwen ...). Start it with `omniroute`,
    # connect providers in its dashboard (http://localhost:20128), then use model ids like omniroute:<alias>/<model>.
    "omniroute": ("OMNIROUTE_API_KEY", "OMNIROUTE_BASE_URL", "http://localhost:20128/v1"),
}
LOCAL_PROVIDERS = {"ollama", "omniroute"}   # run on this machine; a placeholder key is fine unless you set one

# Open-weight vision models benchmarked through Requesty (price per 1M tokens in/out, Nov 2026).
_REQUESTY_MODELS = [
    ("google/gemma-4-31b-it", "Gemma 4 31B", "Google", "free"),
    ("mistral/leanstral-1-5", "Leanstral 1.5", "Mistral", "free"),
    ("deepinfra/Qwen/Qwen3.5-2B", "Qwen 3.5 2B", "Alibaba", "$0.02 / $0.10"),
    ("runware/qwen3.5-9b", "Qwen 3.5 9B", "Alibaba", "$0.09 / $0.13"),
    ("deepinfra/Qwen/Qwen3.5-35B-A3B:flex", "Qwen 3.5 35B-A3B", "Alibaba", "$0.11 / $0.80"),
    ("deepinfra/qwen3.8-27b", "Qwen 3.8 27B", "Alibaba", "$0.20 / $2.50"),
    ("deepinfra/Qwen/Qwen3.5-397B-A17B:flex", "Qwen 3.5 397B", "Alibaba", "$0.36 / $2.40"),
    ("xiaomi/mimo-v2.6-flash", "MiMo V2.6 Flash", "Xiaomi", "$0.14 / $0.28"),
    ("mistral/mistral-small-2603", "Mistral Small", "Mistral", "$0.17 / $0.66"),
    ("novita/meta-llama/llama-4-maverick-17b-128e-instruct-fp8", "Llama 4 Maverick", "Meta", "$0.20 / $0.85"),
    ("deepinfra/meta-llama/Llama-3.2-90B-Vision-Instruct", "Llama 3.2 90B Vision", "Meta", "$0.35 / $0.40"),
    ("nebius/nemotron-3.5-super-vl", "Nemotron 3.5 Super VL", "NVIDIA", "$0.30 / $0.90"),
    ("melious/glm-5.3-flash", "GLM 5.3 Flash", "Zhipu", "$0.12 / $0.46"),
    ("novita/stepfun/step-3.7-flash", "Step 3.7 Flash", "StepFun", "$0.20 / $1.15"),
    ("tencent/hy3", "Hunyuan 3", "Tencent", "$0.13 / $0.53"),
]
# OpenRouter ':free' vision models: $0, but 20 requests/min and 50/day per account (1000/day once $10 was ever bought)
_OPENROUTER_FREE = [
    ("google/gemma-4-26b-a4b-it:free", "Gemma 4 26B-A4B", "Google", "free"),
    ("nvidia/nemotron-3.5-super-vl:free", "Nemotron 3.5 Super VL", "NVIDIA", "free"),
    ("nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free", "Nemotron 3 Nano Omni", "NVIDIA", "free"),
    ("inclusionai/ling-3.2-flash:free", "Ling 3.2 Flash", "inclusionAI", "free"),
    ("dots-studio/dots-3-note-preview:free", "Dots3 Note", "Dots Studio", "free"),
    ("particle-ai/particle-1:free", "Particle-1", "Particle AI", "free"),
]
OPEN_MODELS = {"requesty": _REQUESTY_MODELS, "openrouter": _OPENROUTER_FREE}


_SECRET = re.compile(r"rqsty-sk-[A-Za-z0-9+/=_\-]{8,}|(Bearer\s+|x-api-key[\"':\s]+|key=)[A-Za-z0-9_\-\.+/=]{8,}|gsk_[A-Za-z0-9]{8,}|sk-[A-Za-z0-9_\-]{8,}|AIza[0-9A-Za-z_\-]{20,}")


def redact(text: str) -> str:
    """Remove API keys / bearer tokens from any message that might be shown or logged."""
    return _SECRET.sub(lambda mt: (mt.group(1) or "") + "[redacted]", str(text))


def _read_key_file(path):
    """Read a key from a file (e.g. GROQ_KEY_FILE=D:/Oracle/groq-key.txt) so secrets aren't copied around."""
    if path and os.path.exists(path):
        return open(path, encoding="utf-8").read().strip()
    return None


class OpenAICompat:
    """Any provider with an OpenAI-compatible chat endpoint (OpenAI, Groq, Gemini, OpenRouter, Ollama)."""
    def __init__(self, model, provider="openai"):
        key_env, base_env, default_base = PROVIDERS[provider]
        self.name, self.model = f"{provider}:{model}", model
        self.key = (os.environ.get(key_env) or "").strip() \
            or _read_key_file(os.environ.get(key_env.replace("_API_KEY", "_KEY_FILE"))) \
            or (provider if provider in LOCAL_PROVIDERS else None)
        if not self.key:
            raise SystemExit(f"Set {key_env} in your .env file to use {provider} models.")
        self.base = os.environ.get(base_env, default_base).rstrip("/")
        self.max_tokens = 1500 if provider in ("requesty", "openrouter", "omniroute") else 100
        self.retries, self.timeout = 6, 120      # the website lowers these so a visitor never waits minutes   # some open models think before answering
    def __call__(self, task, use_image=True):
        content = [{"type": "text", "text": build_prompt(task, use_image)}]
        if use_image:
            content.insert(0, {"type": "image_url",
                               "image_url": {"url": f"data:image/png;base64,{_b64(task.image_path)}"}})
        r = _post(f"{self.base}/chat/completions", {"authorization": f"Bearer {self.key}"},
                  {"model": self.model, "temperature": 0, "max_tokens": self.max_tokens,
                   "messages": [{"role": "user", "content": content}]}, retries=self.retries, timeout=self.timeout)
        out = r["choices"][0]["message"].get("content") or ""
        return re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()


class Anthropic:
    def __init__(self, model):
        self.name, self.model = f"anthropic:{model}", model
        self.key = os.environ["ANTHROPIC_API_KEY"].strip()
    def __call__(self, task, use_image=True):
        content = [{"type": "text", "text": build_prompt(task, use_image)}]
        if use_image:
            content.insert(0, {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                           "data": _b64(task.image_path)}})
        r = _post("https://api.anthropic.com/v1/messages",
                  {"x-api-key": self.key, "anthropic-version": "2023-06-01"},
                  {"model": self.model, "max_tokens": 100, "temperature": 0,
                   "messages": [{"role": "user", "content": content}]})
        return "".join(b.get("text", "") for b in r["content"])


def _get(url, headers):
    req = urllib.request.Request(url, headers={**headers, "user-agent": "visual-task-factory/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


# a 64x64 solid red PNG, used to check whether a model can see images
def _probe_png():
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (220, 20, 20)).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


SKIP_WORDS = ("whisper", "tts", "guard", "embed", "playai", "orpheus", "distil", "compound")


def probe_provider(provider: str) -> list[dict]:
    """List every model the key can use and test which ones accept an image and see it correctly."""
    key_env, base_env, default_base = PROVIDERS[provider]
    probe = OpenAICompat("probe", provider)  # resolves key + base url
    hdr = {"authorization": f"Bearer {probe.key}"}
    if provider in OPEN_MODELS:   # routers list hundreds of models; test our curated open-weight vision set
        ids = [m[0] for m in OPEN_MODELS[provider]]
    else:
        ids = sorted(m["id"] for m in _get(f"{probe.base}/models", hdr).get("data", []))
    img = _probe_png()
    out = []
    for mid in ids:
        if any(w in mid.lower() for w in SKIP_WORDS):
            out.append({"model": mid, "vision": False, "note": "skipped (audio/safety/embedding model)"})
            continue
        try:
            r = _post(f"{probe.base}/chat/completions", hdr, {
                "model": mid, "temperature": 0, "max_tokens": probe.max_tokens if provider in OPEN_MODELS else 20, "messages": [{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img}"}},
                    {"type": "text", "text": "What colour is this image? Answer with one word."}]}]}, retries=2)
            ans = re.sub(r"<think>.*?</think>", "", r["choices"][0]["message"].get("content") or "", flags=re.S).strip()
            out.append({"model": mid, "vision": "red" in ans.lower(), "note": ans[:40]})
        except Exception as e:
            out.append({"model": mid, "vision": False, "note": str(e)[:80]})
        print(f"  {mid:45s} vision={out[-1]['vision']}  ({out[-1]['note']})")
    return out


class VertexGemini:
    """Gemini on Google Cloud Vertex AI, billed to your Google Cloud credits.
    Auth: service-account JSON in GOOGLE_APPLICATION_CREDENTIALS (role "Vertex AI User").
    Needs: pip install google-genai"""
    def __init__(self, model):
        self.name, self.model = f"vertex:{model}", model
        self.client = vertex_client()

    def __call__(self, task, use_image=True):
        from google.genai import types
        parts = []
        if use_image:
            with open(task.image_path, "rb") as f:
                parts.append(types.Part.from_bytes(data=f.read(), mime_type="image/png"))
        parts.append(types.Part.from_text(text=build_prompt(task, use_image)))
        # Gemini 3.x "thinks" before answering; unlimited thinking made requests hit the 90 s deadline.
        # Same setting as the PerfumeSite project: LOW thinking, room for thinking + answer in the output budget.
        level = os.environ.get("GEMINI_THINKING_LEVEL", "LOW")
        try:
            cfg = types.GenerateContentConfig(temperature=0, max_output_tokens=8192,
                                              thinking_config=types.ThinkingConfig(thinking_level=level))
        except Exception:  # older SDK without thinking_level
            cfg = types.GenerateContentConfig(temperature=0, max_output_tokens=8192)
        for attempt in range(4):
            try:
                r = self.client.models.generate_content(
                    model=self.model, contents=[types.Content(role="user", parts=parts)], config=cfg)
                return r.text or ""
            except Exception as e:  # 429 = busy, timeouts: wait and retry
                if attempt == 3 or not any(s in str(e) for s in ("429", "503", "504", "RESOURCE_EXHAUSTED", "UNAVAILABLE",
                                                                  "DEADLINE", "timed out", "Timeout", "timeout")):
                    raise
                time.sleep(10 * (attempt + 1))


_VERTEX = None


def vertex_client():
    global _VERTEX
    if _VERTEX is None:
        cred = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        has_file = bool(cred) and os.path.exists(cred)
        if not has_file and not os.environ.get("GOOGLE_CLOUD_PROJECT"):
            raise SystemExit("Set GOOGLE_APPLICATION_CREDENTIALS in .env to your service-account JSON file path.")
        if cred and not has_file:
            os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS")  # on Cloud Run: use the service's own identity
        try:
            from google import genai
        except ImportError:
            raise SystemExit("Run: pip install google-genai")
        project = os.environ.get("GOOGLE_CLOUD_PROJECT") or json.load(open(cred))["project_id"]
        from google.genai import types as _t
        _VERTEX = genai.Client(vertexai=True, project=project,
                               location=os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
                               # never wait forever: a stalled request fails after 90 s and is retried / recorded
                               http_options=_t.HttpOptions(timeout=int(os.environ.get("VERTEX_TIMEOUT_MS", "90000"))))
    return _VERTEX


def get_model(spec: str):
    """spec examples: 'oracle', 'random', 'vertex:gemini-3.5-flash', 'groq:<model>', 'gemini:gemini-2.5-flash',
    'openai:gpt-4o-mini', 'ollama:qwen2.5vl', 'omniroute:<alias>/<model>', 'anthropic:<model-id>'"""
    kind, _, name = spec.partition(":")
    if kind == "oracle":
        return Oracle()
    if kind == "random":
        return RandomGuess()
    if kind in PROVIDERS:
        return OpenAICompat(name, kind)
    if kind == "vertex":
        return VertexGemini(name)
    if kind == "anthropic":
        return Anthropic(name)
    raise ValueError(f"unknown model spec {spec}")
