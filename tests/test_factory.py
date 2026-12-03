import json
import random

import pytest

from vtf.generators import REGISTRY, circuit, grid_path
from vtf.models import Oracle
from vtf.scoring import score
from vtf.task import Rejected, Task
from vtf.validators import validate, _grid_dist_relax, _nodal_solve


def _gen(fam, level, tmp_path, seed=0, n=15):
    rng, out = random.Random(seed), []
    while len(out) < n:
        try:
            out.append(REGISTRY[fam](rng, f"t{len(out)}", level, str(tmp_path)))
        except Rejected:
            pass
    return out


@pytest.mark.parametrize("fam", list(REGISTRY))
@pytest.mark.parametrize("level", ["easy", "medium", "hard"])
def test_generated_tasks_pass_validation(fam, level, tmp_path):
    for t in _gen(fam, level, tmp_path):
        v = validate(t)
        assert v["passed"], (t.id, v)


@pytest.mark.parametrize("fam", list(REGISTRY))
def test_same_seed_same_tasks(fam, tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    a = _gen(fam, "medium", tmp_path / "a", seed=7, n=5)
    b = _gen(fam, "medium", tmp_path / "b", seed=7, n=5)
    assert [(x.question, x.answer) for x in a] == [(y.question, y.answer) for y in b]


def test_bfs_matches_independent_solver():
    rng = random.Random(1)
    for _ in range(200):
        try:
            s = grid_path.make_spec(rng, "hard")
        except Rejected:
            continue
        assert grid_path.bfs(s["grid"], tuple(s["start"]), tuple(s["end"])) == \
            _grid_dist_relax(s["grid"], s["start"], s["end"])


def test_oracle_scores_100(tmp_path):
    for fam in REGISTRY:
        for t in _gen(fam, "easy", tmp_path, n=5):
            assert score(t, Oracle()(t))["correct"]


def _t(atype, ans, **kw):
    return Task(id="x", family="f", question_type="q", difficulty="easy",
                question="?", answer=ans, answer_type=atype, **kw)


def test_scoring_rules():
    assert score(_t("bool", True), '{"answer": "yes"}')["correct"]
    assert not score(_t("bool", True), '{"answer": false}')["correct"]
    assert score(_t("int", 7), 'Sure! {"answer": 7}')["correct"]
    assert not score(_t("int", 7), '{"answer": 7.5}')["correct"]
    assert score(_t("float", 10, tolerance=4), '{"answer": 13}')["correct"]
    assert not score(_t("float", 10, tolerance=4), '{"answer": 15}')["correct"]
    assert score(_t("label", "North", choices=["North", "South"]), '{"answer": "north"}')["correct"]
    assert score(_t("label", "North", choices=["North"]), "I can't tell")["parse_error"]


def test_task_roundtrip(tmp_path):
    t = _gen("bar_chart", "easy", tmp_path, n=1)[0]
    assert Task.from_dict(json.loads(t.to_json())).answer == t.answer


def test_circuit_formula_matches_nodal_analysis():
    """Series/parallel reduction (generator) must agree with Kirchhoff nodal solve (validator)."""
    rng = random.Random(2)
    for _ in range(300):
        s = circuit.make_spec(rng, rng.choice(["easy", "medium", "hard"]))
        total, _ = _nodal_solve(s["netlist"], s["volts"])
        assert abs(s["volts"] / total - circuit.equivalent_resistance(s)) < 1e-6


def test_circuit_known_example():
    # 9 V, (40 || 80 || 120) + (150 || 40) + 10  = 63.40 ohm (checked by hand)
    s = dict(volts=9, blocks=[dict(type="parallel", resistors=["R1", "R2", "R3"]),
                               dict(type="parallel", resistors=["R4", "R5"]),
                               dict(type="single", resistors=["R6"])],
             netlist=[dict(name="R1", ohms=40, a=1, b=2), dict(name="R2", ohms=80, a=1, b=2),
                      dict(name="R3", ohms=120, a=1, b=2), dict(name="R4", ohms=150, a=2, b=3),
                      dict(name="R5", ohms=40, a=2, b=3), dict(name="R6", ohms=10, a=3, b=0)])
    assert round(circuit.equivalent_resistance(s), 2) == 63.40


def test_warehouse_answers_bounded(tmp_path):
    for t in _gen("warehouse", "hard", tmp_path, n=40):
        if t.question_type in ("count_shelf", "empty_slots"):
            assert 0 <= t.answer <= t.spec["slots"]


def test_styles_keep_answer_and_are_deterministic(tmp_path):
    import hashlib
    from vtf.styles import render
    for fam, style in (("circuit", "sketch"), ("warehouse", "camera"), ("bar_chart", "scan")):
        t = _gen(fam, "medium", tmp_path, n=1)[0]
        t.spec["style_seed"] = 7
        a, b = tmp_path / f"{fam}a.png", tmp_path / f"{fam}b.png"
        render(fam, t.spec, style, str(a))
        render(fam, t.spec, style, str(b))
        assert hashlib.md5(a.read_bytes()).digest() == hashlib.md5(b.read_bytes()).digest()
        t2 = Task.from_dict(json.loads(t.to_json()))
        t2.style, t2.image_path = style, str(a)
        assert validate(t2)["passed"]


def test_errors_never_contain_api_keys():
    from vtf.models import redact
    fake = "gsk_" + "FAKEFAKEFAKE0000"
    assert fake not in redact(f"Invalid header value b'Bearer {fake}\\n'")
    assert "sk-test-0000aaaa" not in redact("x-api-key: sk-test-0000aaaa")


def test_key_is_stripped(monkeypatch):
    from vtf.models import OpenAICompat
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-123\n")
    assert OpenAICompat("m", "groq").key == "fake-key-123"


def test_fonts_are_bundled_not_system():
    """Images must not depend on the machine's fonts (Windows lacked DejaVu: Ω and ₹ became boxes)."""
    import os
    from vtf import typeface
    for kind, fn in typeface.FILES.items():
        assert os.path.exists(os.path.join(typeface.FONT_DIR, fn)), fn
        f = typeface.font(kind, 20)
        assert f.getbbox("Ω ₹")[2] > 20 if kind != "hand" else True


def test_logic_known_example():
    from vtf.generators import logic
    spec = {"inputs": {"A": 1, "B": 0, "C": 1}, "gates": [
        {"name": "G1", "type": "NAND", "src": ["A", "B"]}, {"name": "G2", "type": "NOT", "src": ["C"]},
        {"name": "G3", "type": "XOR", "src": ["G1", "G2"]}]}
    assert logic.evaluate(spec) == 1          # NAND(1,0)=1, NOT(1)=0, XOR(1,0)=1


def test_gauge_needle_angle_roundtrip():
    from vtf.generators import gauge
    for v, vmax in [(0, 100), (50, 100), (37.5, 160), (100, 100)]:
        a = gauge.value_to_angle(v, vmax)
        assert abs((225.0 - a) / 270.0 * vmax - v) < 1e-9


def test_requesty_keys_are_redacted():
    from vtf.models import redact
    fake = "rqsty-sk-FAKEfake/1234+abcd=="
    assert "FAKE" not in redact(f"401 bad key {fake}") and "FAKE" not in redact(f"Bearer {fake}")


def test_requesty_adapter_strips_thinking(monkeypatch, tmp_path):
    import vtf.models as M
    from vtf.generators import REGISTRY
    monkeypatch.setenv("REQUESTY_API_KEY", "rqsty-sk-FAKE")
    seen = {}
    def fake_post(url, headers, body, retries=6, timeout=120):
        seen.update(url=url, model=body["model"], max_tokens=body["max_tokens"])
        return {"choices": [{"message": {"content": "<think>count the gates</think>\n{\"answer\": 1}"}}]}
    monkeypatch.setattr(M, "_post", fake_post)
    t = REGISTRY["logic"](random.Random(1), "x", "easy", str(tmp_path), qtype="output")
    m = M.get_model("requesty:google/gemma-4-31b-it")
    assert m(t) == '{"answer": 1}'
    assert seen["url"].startswith("https://router.requesty.ai/v1") and seen["model"] == "google/gemma-4-31b-it"
    assert seen["max_tokens"] >= 1000
