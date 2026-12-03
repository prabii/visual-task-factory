"""Visual styles: the SAME spec (and therefore the same correct answer) drawn in different looks.

  clean   – crisp digital drawing (the original renderers)
  sketch  – circuits drawn by hand: wobbly pencil strokes, handwritten labels, graph-paper notebook,
            then photographed (tilt, perspective, uneven light, blur)
  camera  – the drawing captured by a phone / CCTV camera: perspective, lighting falloff, sensor noise,
            JPEG compression, timestamp overlay
  scan    – document scanner: slight rotation, paper tint, blur, noise

Everything is seeded from spec["style_seed"], so a style render is reproducible pixel-for-pixel
(the determinism validator re-renders it and compares hashes).
"""
from __future__ import annotations

import io
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: F401

from .typeface import font

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
HAND_FONT = os.path.join(FONT_DIR, "PatrickHand-Regular.ttf")

STYLES = ("clean", "sketch", "camera", "scan")


# ----------------------------------------------------------------------------- pens

class Pen:
    """Drawing helper so a renderer can be written once and drawn clean or hand-drawn."""

    def __init__(self, draw: ImageDraw.ImageDraw, sketch: bool = False, rng: random.Random | None = None):
        self.d, self.sketch, self.rng = draw, sketch, rng or random.Random(0)
        self.ink = (38, 42, 56) if sketch else (0, 0, 0)

    def font(self, size, bold=False):
        if self.sketch:
            return font("hand", int(size * 1.35))
        return font("bold" if bold else "sans", size)

    def _wobble(self, pts, amp):
        """Subdivide a polyline and push points sideways with smooth noise (a hand never draws straight)."""
        out = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            length = math.hypot(x2 - x1, y2 - y1)
            n = max(2, int(length / 14))
            nx, ny = (-(y2 - y1) / length, (x2 - x1) / length) if length else (0, 0)
            phase, freq = self.rng.uniform(0, 6.3), self.rng.uniform(0.6, 1.4)
            for i in range(n + (1 if (x2, y2) == pts[-1] else 0)):
                t = i / n
                off = amp * (math.sin(phase + t * 3.1 * freq) * 0.7 + self.rng.uniform(-0.3, 0.3))
                off *= math.sin(math.pi * t) ** 0.3  # pinned at the ends so wires still meet
                out.append((x1 + (x2 - x1) * t + nx * off, y1 + (y2 - y1) * t + ny * off))
        return out

    def line(self, pts, width=3, fill=None):
        pts = [tuple(p) for p in (pts if isinstance(pts[0], (tuple, list)) else zip(pts[::2], pts[1::2]))]
        fill = fill or self.ink
        if not self.sketch:
            self.d.line(pts, fill=fill, width=width, joint="curve")
            return
        for k in range(2):  # pencil goes over the line twice
            jit = [(x + self.rng.uniform(-0.8, 0.8), y + self.rng.uniform(-0.8, 0.8)) for x, y in pts]
            shade = tuple(min(255, c + 25 * k) for c in fill)
            self.d.line(self._wobble(jit, 1.6), fill=shade, width=max(2, width - 1 - k), joint="curve")

    def dot(self, x, y, r=5, fill=None):
        fill = fill or self.ink
        if self.sketch:
            x, y, r = x + self.rng.uniform(-1, 1), y + self.rng.uniform(-1, 1), r + self.rng.uniform(-0.5, 1)
        self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def text(self, xy, s, size=16, fill=None, anchor="ms", bold=False):
        x, y = xy
        if self.sketch:
            x, y = x + self.rng.uniform(-2, 2), y + self.rng.uniform(-2, 2)
            fill = {"#B00020": (150, 30, 40), "#0B5394": (25, 60, 140)}.get(fill, self.ink) if isinstance(fill, str) else (fill or self.ink)
        self.d.text((x, y), s, fill=fill or self.ink, font=self.font(size, bold), anchor=anchor)


# ----------------------------------------------------------------------------- paper + camera

def graph_paper(size, rng):
    w, h = size
    base = np.full((h, w, 3), (246, 243, 232), dtype=np.float32)  # warm notebook paper
    base += rng.normal(0, 3.0, (h, w, 1))  # paper grain
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    step = 24
    for x in range(0, w, step):
        d.line([x, 0, x, h], fill=(205, 218, 232) if x % (step * 5) else (180, 198, 222), width=1)
    for y in range(0, h, step):
        d.line([0, y, w, y], fill=(205, 218, 232) if y % (step * 5) else (180, 198, 222), width=1)
    return img


def _perspective_coeffs(src, dst):
    a = []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    b = np.array(src).reshape(8)
    return np.linalg.solve(np.array(a, dtype=float), b).tolist()


def camera(img: Image.Image, rng: random.Random, strength=1.0, bg=(70, 72, 78), timestamp=None) -> Image.Image:
    """Make a flat drawing look photographed: tilt + perspective, uneven light, blur, noise, JPEG."""
    w, h = img.size
    pad = int(0.06 * max(w, h))
    canvas = Image.new("RGB", (w + 2 * pad, h + 2 * pad), bg)
    canvas.paste(img, (pad, pad))
    W, H = canvas.size
    j = lambda: rng.uniform(-1, 1) * 0.035 * strength * min(W, H)
    src = [(pad, pad), (pad + w, pad), (pad + w, pad + h), (pad, pad + h)]
    dst = [(pad + j(), pad + j()), (pad + w + j(), pad + j()), (pad + w + j(), pad + h + j()), (pad + j(), pad + h + j())]
    canvas = canvas.transform((W, H), Image.PERSPECTIVE, _perspective_coeffs(src, dst), Image.BICUBIC, fillcolor=bg)
    canvas = canvas.rotate(rng.uniform(-2.5, 2.5) * strength, resample=Image.BICUBIC, fillcolor=bg)

    a = np.asarray(canvas).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    lx, ly = rng.uniform(0.2, 0.8) * W, rng.uniform(0.1, 0.5) * H  # light source
    dist = np.sqrt((xx - lx) ** 2 + (yy - ly) ** 2) / math.hypot(W, H)
    light = 1.06 - 0.42 * strength * dist  # falloff toward the far corner
    warm = np.array([1.0, 0.985, 0.95]) if rng.random() < 0.5 else np.array([0.97, 0.99, 1.02])
    a = a * light[..., None] * warm
    a += np.random.default_rng(rng.randrange(1 << 30)).normal(0, 4.5 * strength, a.shape)  # sensor noise
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.55 * strength))
    if timestamp:
        d = ImageDraw.Draw(out)
        f = font("mono", 15)
        d.text((14, H - 26), timestamp, fill=(235, 235, 210), font=f)
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=int(78 - 10 * strength))  # compression artefacts
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def scan(img: Image.Image, rng: random.Random) -> Image.Image:
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    a = a * np.array([0.985, 0.975, 0.93]) + 4  # yellowed paper
    a += np.random.default_rng(rng.randrange(1 << 30)).normal(0, 3.0, a.shape)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    out = out.rotate(rng.uniform(-1.6, 1.6), resample=Image.BICUBIC, expand=True, fillcolor=(236, 232, 220))
    return out.filter(ImageFilter.GaussianBlur(0.45))


# ----------------------------------------------------------------------------- dispatcher

def render(family: str, spec: dict, style: str, path: str):
    """Render `spec` of `family` in `style` to `path`. The answer never depends on the style."""
    from .generators import RENDERERS, circuit  # local import: generators import this module too
    style = style or "clean"
    rng = random.Random(spec.get("style_seed", 0) * 7919 + STYLES.index(style))
    if style == "clean":
        RENDERERS[family](spec, path)
        return
    if style == "sketch":
        if family != "circuit":
            raise ValueError("sketch style is implemented for circuits")
        flat = circuit.render_image(spec, sketch=True, rng=rng)
        paper = graph_paper(flat.size, np.random.default_rng(rng.randrange(1 << 30)))
        ink = flat.convert("L").point(lambda v: 255 if v < 250 else 0)  # everything drawn = ink mask
        paper.paste(flat, (0, 0), ink)
        camera(paper, rng, strength=0.9, bg=(96, 84, 70)).save(path)  # desk under the notebook
        return
    # camera / scan start from the clean drawing
    tmp = Image.open(_clean_to_memory(RENDERERS[family], spec))
    if style == "camera":
        ts = f"CAM-0{rng.randint(1, 6)}  2026-11-{rng.randint(10, 22):02d} {rng.randint(8, 19):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}"
        camera(tmp.convert("RGB"), rng, strength=1.0, bg=(58, 60, 64), timestamp=ts).save(path)
    elif style == "scan":
        scan(tmp, rng).save(path)
    else:
        raise ValueError(style)


def _clean_to_memory(renderer, spec):
    import tempfile
    fd, p = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    renderer(spec, p)
    data = open(p, "rb").read()
    os.remove(p)
    return io.BytesIO(data)
