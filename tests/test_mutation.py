"""Mutation tests: the validity checks must reject deliberately broken tasks.
(The full report with counts is produced by `python factory.py mutate`.)"""
import pytest

from vtf import mutation


@pytest.fixture(scope="module")
def generator_results():
    return {m["mutant"]: m for m in mutation.run_generator_mutants(per_qtype=2)}


@pytest.mark.parametrize("name", [m[0] for m in mutation.GENERATOR_MUTANTS])
def test_generator_bug_is_killed(generator_results, name):
    m = generator_results[name]
    assert m["tasks"] > 0
    assert m["killed"], f"bug '{m['bug']}' slipped through validation"


def test_every_wrong_answer_is_caught():
    rows = mutation.run_answer_mutants(per_qtype=1)
    assert rows
    assert all(r["has_independent_solver"] for r in rows), \
        sorted({r["family"] + "/" + r["question_type"] for r in rows if not r["has_independent_solver"]})
    assert all(r["killed_by_validator"] for r in rows)
    assert all(r["scorer_detects"] for r in rows)


def test_tampered_images_are_caught():
    rows = mutation.run_image_mutants(per_family=1)
    assert rows and all(r["killed"] for r in rows)
