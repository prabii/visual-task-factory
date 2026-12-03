# Validation evidence

This file covers how we know the tasks are correct, the evidence behind that, what went wrong during development, and what we fixed. Everything here can be reproduced with `sh run_pipeline.sh`. The outputs are copied to [`evidence/`](evidence/).

## 1. Validation matrix

| Check | What it proves | Where | Result |
|---|---|---|---|
| Ambiguity guards | No task has two defensible answers | generators raise `Rejected` | 2,906 specs rejected, counted by reason in [`evidence/generation_stats.json`](evidence/generation_stats.json) |
| Independent re-derivation | The reference answer is right (recomputed by separate code) | `vtf/validators.py` | runs on all 920 tasks; 0 mismatches shipped |
| Render determinism | The image matches the spec and is reproducible | `check_determinism` | all 920 tasks re-render to identical pixels |
| Image sanity | The image exists, has the right size and isn't blank | `check_image` | all 920 pass |
| Seeded regeneration | The whole bank is reproducible | `generate` twice, compare | same 920 ids, questions and answers |
| Oracle model | Scoring is wired correctly | `evaluate --model oracle` | **100%** (920/920) |
| Random model | Chance floor | `evaluate --model random` | 16.8% |
| Blind baseline | Questions need the image | `--no-image-baseline` | Gemini: 22–25% blind vs 97–99% with the image |
| Mutation testing | The checks above really reject broken tasks | `factory.py mutate` | see section 2 |
| Unit tests | Solvers, scoring, determinism, key redaction | `pytest -q` | 52 passed |

## 2. Mutation testing

A check only means something if it fails when the task is wrong, so we break the factory on purpose. The full report is in [`evidence/mutation_report.md`](evidence/mutation_report.md).

**Generator bugs (7 of 7 killed).** Each bug is patched into a generator, tasks are generated with the bug in place, and the normal `validate()` runs on them:

| Injected bug | Family | Caught by |
|---|---|---|
| shortest path counts the start cell (off-by-one) | grid_path | Bellman-Ford re-derivation |
| parallel resistors added as if in series | circuit | Kirchhoff nodal solve |
| NAND evaluated as AND | logic | independent truth tables |
| needle drawn one tick away from the answer-key value | gauge | needle-angle re-read |
| counter ignores the colour filter | warehouse | separate counting code |
| triangle area computed with the square formula | shapes_spatial | separate area formulas |
| difference computed as B − A | bar_chart | question-text parser + re-derivation |

A bug only changes some tasks. For example, "parallel as series" has no effect on a circuit with no parallel bank, so the unchanged tasks are rightly accepted. Every bug was caught on the tasks it actually changed.

**Wrong reference answers: 261/261 caught.** Every task's stored answer was replaced with a plausible wrong one (int ±1, flipped yes/no, another allowed label, a float outside the tolerance). Re-derivation rejected all of them. The scorer also marks a correct answer wrong against the corrupted key in 261/261 cases.

**Tampered images: 84/84 caught.** We tried a painted-over patch, a left-right mirror and a blank page. Determinism caught all of them, and the image check caught the blank pages as well.

## 3. Failure cases and fixes made during development

Nothing in the task bank was edited by hand. Every task comes from `generate` and every result from `evaluate`. These are the problems we found and fixed in the code:

1. **Bracket error in the circuit nodal solver (caught by our own validator).** The bug made the Kirchhoff solver disagree with every circuit answer. A mismatch rejects the task, so those tasks were rejected and no wrong circuit task was shipped. We fixed the solver. It's now covered by `test_circuit_formula_matches_nodal_analysis` and a hand-computed example (`test_circuit_known_example`).
2. **Ω and ₹ drawn as empty boxes.** The first benchmark images were drawn before a font fix, so resistor units and prices showed as boxes. We bundled the DejaVu fonts (`vtf/fonts/`), added `test_fonts_are_bundled_not_system`, regenerated the images and re-ran the benchmark on the fixed images. Early results were set aside and aren't in the report (for example, an early Groq Qwen 3.8 27B run: 44 image answers, 81.8%).
3. **Spatial questions had no independent check (found by mutation testing).** Corrupted answers for `left_of` and `above` went unnoticed (18 of 261). We added a bounding-box solver to `validators.py`, after which 261/261 were caught. A mutation test now keeps it that way. We confirmed that regenerating with the new check produces the same 920 tasks, so the saved model answers stay valid.
4. **"Thinking" models broke the JSON answer format.** Some open models put a `<think>…</think>` block before their answer. We strip it before parsing (`test_requesty_adapter_strips_thinking`) and raised the token limit for those models.
5. **Rate limits on free APIs.** Free tiers returned HTTP 429 for most requests: for example, 57 of 58 for Particle-1 and 34–38 of 58 for the other OpenRouter free models. Failed calls are stored as errors, **excluded from scoring** and retried on the next run instead of being counted as wrong answers. Those models therefore have small samples, which [findings](evidence/findings.md) flags rather than draws conclusions from.
6. **Parse errors are separated from wrong answers.** Dots3 Note returned empty replies 4 times and Nemotron 3.5 Super VL twice. These are counted as `parse_error`, so a formatting failure isn't mistaken for a reasoning failure.
7. **Windows image paths.** Task banks built on Windows stored `output\images\…`. The web app normalises these paths, and new banks write forward slashes on every OS.
8. **Leaked keys in error messages.** Provider errors can echo the request headers. All errors pass through `redact()` (tested in `test_errors_never_contain_api_keys` and `test_requesty_keys_are_redacted`) before they're printed or saved.

## 4. Model results (with confidence)

The full tables are in [`evidence/findings.md`](evidence/findings.md) and [`evidence/report.md`](evidence/report.md). The raw answers for every model are in [`evidence/results/`](evidence/results/).

| model | n (image) | with image (95% CI) | blind |
|---|---|---|---|
| Gemini 3.8 Flash | 282 | 98.9% (96.9–99.6) | 22.3% |
| Gemini 3.5 Flash | 281 | 97.2% (94.5–98.6) | 24.5% |
| random | 920 | 16.8% | 18.4% |

**Weak spots across both Gemini models:** counting **empty** slots (75% and 92%), restock planning (92% for both), reading a gauge needle (Gemini 3.8 Flash: 87.5%) and left-of relations (Gemini 3.5 Flash: 2/3). Both models are perfect on circuits, logic boards and charts. Camera looks cost Gemini 3.5 Flash about 3 points compared with the same questions in the clean look (97.1% → 94.3%, paired, n = 70). Counting what is **missing** is the consistent weakness.
