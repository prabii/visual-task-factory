"""Grid / maze navigation tasks.

Reasoning types: reachability (bool), shortest path length (int).
Ground truth computed by BFS on the spec. Difficulty knobs: grid size, wall density.
"""
from __future__ import annotations

import random
from collections import deque

from PIL import Image, ImageDraw, ImageFont

from .. import typeface
from ..task import Rejected, Task

LEVELS = {
    "easy":   dict(size=5,  walls=0.15),
    "medium": dict(size=7,  walls=0.25),
    "hard":   dict(size=10, walls=0.30),
}
CELL = 48


def bfs(grid, start, end):
    n = len(grid)
    q, seen = deque([(start, 0)]), {start}
    while q:
        (r, c), d = q.popleft()
        if (r, c) == end:
            return d
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n and not grid[nr][nc] and (nr, nc) not in seen:
                seen.add((nr, nc))
                q.append(((nr, nc), d + 1))
    return None


def make_spec(rng: random.Random, difficulty: str) -> dict:
    lv = LEVELS[difficulty]
    n = lv["size"]
    grid = [[rng.random() < lv["walls"] for _ in range(n)] for _ in range(n)]
    free = [(r, c) for r in range(n) for c in range(n) if not grid[r][c]]
    if len(free) < 2:
        raise Rejected("no free cells")
    start, end = rng.sample(free, 2)
    return dict(size=n, grid=grid, start=list(start), end=list(end))


def render(spec: dict, path: str):
    n = spec["size"]
    img = Image.new("RGB", (n * CELL + 2, n * CELL + 2), "white")
    d = ImageDraw.Draw(img)
    font = typeface.font("bold", 26)
    for r in range(n):
        for c in range(n):
            x, y = c * CELL + 1, r * CELL + 1
            fill = "#222222" if spec["grid"][r][c] else "white"
            d.rectangle([x, y, x + CELL, y + CELL], fill=fill, outline="#999999")
    for label, (r, c), col in (("S", spec["start"], "#2E8B57"), ("E", spec["end"], "#C0392B")):
        x, y = c * CELL + 1, r * CELL + 1
        d.rectangle([x + 3, y + 3, x + CELL - 3, y + CELL - 3], fill=col)
        d.text((x + CELL / 2, y + CELL / 2), label, fill="white", font=font, anchor="mm")
    img.save(path)


RULES = ("Black cells are walls. You may move one cell up, down, left or right "
         "(no diagonals) and cannot pass through walls.")


QTYPES = ["reachable", "shortest_path"]


def generate(rng: random.Random, task_id: str, difficulty: str, out_dir: str,
             qtype: str | None = None) -> Task:
    spec = make_spec(rng, difficulty)
    dist = bfs(spec["grid"], tuple(spec["start"]), tuple(spec["end"]))
    qtype = qtype or rng.choice(QTYPES)
    if qtype == "reachable":
        q, ans, atype = f"{RULES} Can you get from S to E?", dist is not None, "bool"
    else:
        if dist is None:
            raise Rejected("unreachable; path length undefined")
        if dist < 2:
            raise Rejected("trivial path")
        q, ans, atype = (f"{RULES} What is the minimum number of moves needed to get from S to E?",
                         dist, "int")
    path = f"{out_dir}/{task_id}.png"
    render(spec, path)
    return Task(id=task_id, family="grid_path", question_type=qtype, difficulty=difficulty,
                question=q, answer=ans, answer_type=atype, image_path=path, spec=spec)
