# Visual Task Factory

**Innodata AI Hackathon, Track 2 (Visual Problem & Model Evaluation), team aurange.**

A pipeline that generates visual question-answering tasks with answers that are **provably correct**, rejects any task that would be ambiguous, checks every task with independent code, then evaluates vision-language models on the tasks and reports where they fail.

| | |
|---|---|
| Task bank | 920 tasks: 7 image families, 30 question types, 4 difficulty levels, 4 image looks |
| Validity | 2,906 ambiguous specs rejected, **0** tasks shipped that failed validation |
| Mutation testing | 7/7 deliberately injected generator bugs caught; 261/261 corrupted answers and 84/84 tampered images rejected |
| Results | Gemini 3.8 Flash 98.9% and Gemini 3.5 Flash 97.2% with the image; about 22–25% without it |
| Tests | 52 automated tests (`pytest -q`) |

Live demo app (Google Cloud Run): https://visual-task-factory-iqg4m73ooq-el.a.run.app · Solution deck: [docs/solution_deck.pdf](docs/solution_deck.pdf)

![Head-to-head comparison in the web app](docs/screenshots/head_to_head.png)

## The problem

Vision models are already being asked to read stock levels from photos of storage racks, read electronic schematics and read plant control panels. Public benchmarks for this (ChartQA, VQA v2, CLEVR) use fixed images that models may have seen during training, and some of their answer labels are wrong. We need **fresh, unlimited, provably correct** tasks in these real-world domains, so we can measure what models really get right and where they break.

## Core idea: answer first, image second

Every task starts as a structured **spec**, for example the contents of each shelf slot, a resistor netlist or a gauge needle value. The reference answer is **computed from the spec in code** before the image is drawn. No AI model ever writes an answer, so the answers are correct by construction.

```
spec (seeded) ─► answer (computed) ─► ambiguity guards ─► image (rendered) ─► looks (sketch / camera / scan)
                                                              │
                independent re-derivation + image checks ◄────┘      (any failure: task discarded, reason counted)
                                   │
        model(image + question) ─► parse ─► score ─► report ─► findings
        model(question only)    ─► blind baseline (does the question really need the image?)
```

Everything needed to answer is **visible in the image**: the price list for stock value, the battery voltage for current, axis labels for charts. This is the organisers' validity rule.

## Task families and variation strategy

Tasks differ in **what reasoning they need**, not just in wording. Variation happens on four independent axes:

1. **Family (domain)**: 7 kinds of image with different visual grammars.
2. **Question type**: 30 types, from single-step reads to multi-step reasoning (counting, comparison, spatial relations, path-finding, Ohm's law, logic simulation, money arithmetic).
3. **Difficulty**: easy → medium → hard → expert, driven by family-specific settings (more shelves and slots, more resistors and parallel banks, finer gauge ticks, more gates, bigger mazes).
4. **Look**: the same spec drawn as a clean image or as a hand-drawn sketch, a camera capture or a scanned printout. The question and answer stay the same, so a drop in accuracy is caused by the picture, not the logic.

| Family | Real-world use | Question types (reasoning tested) | Looks |
|---|---|---|---|
| `warehouse` | Inventory check from a photo of a storage rack | count by type and colour, count per shelf, **empty slots**, shelf with most, compare kinds, **restock** (multi-step), **stock value in ₹** from a printed price list | clean, camera |
| `circuit` | Reading electronic schematics | count components, largest value, series vs parallel, equivalent resistance, battery current (Ohm's law) | clean, hand-drawn sketch |
| `gauge` | Plant control panels | read a needle, inside the red zone?, which gauge is most full | clean, camera |
| `logic` | Electronics logic boards | circuit output, output gate type, gate count, does flipping a switch change the output? | clean, camera |
| `bar_chart` | Business and hospital charts | highest, lowest, compare, difference (read off the axis when hard), count above a threshold | clean, scan |
| `grid_path` | Maps and floor plans | reachable?, shortest path length | clean |
| `shapes_spatial` | General spatial reasoning baseline | count by attribute, left of, above, largest by area | clean |

## Validity measures (guards and checkpoints)

1. **Ambiguity rejection.** A spec is thrown away if its question would be ambiguous: bars too close to tell apart, ties for "most", a non-unique referent ("the red circle" when there are two), unclear spatial relations, a needle at the edge of the red zone. Every rejection is counted by reason in `generation_stats.json`.
2. **Sufficient evidence.** Objects never overlap, have minimum sizes and sit fully inside the frame.
3. **Independent re-derivation.** `vtf/validators.py` recomputes **every** question type with separate code and rejects any mismatch:
   - circuits: the generator uses series/parallel formulas; the validator solves the netlist with **Kirchhoff nodal analysis** (a matrix solve)
   - grids: the generator uses BFS; the validator uses Bellman-Ford relaxation
   - gauges: the validator re-reads the value from the **drawn needle angle**, not the stored value
   - logic: separate truth tables, evaluated gate by gate
   - spatial: re-solved from bounding boxes (added after mutation testing found this gap, see [VALIDATION.md](VALIDATION.md))
   - warehouse, charts and shapes: separate counting code that parses the question text
4. **Render determinism.** Re-rendering a spec must reproduce identical pixels.
5. **Image sanity.** The image exists, isn't too small and isn't blank.
6. **Balanced answers.** Question types rotate evenly and yes/no answers are balanced 50/50.
7. **Blind baseline.** `--no-image-baseline` asks every question without the image.
8. **Sanity models.** `oracle` must score 100% (scoring is wired correctly) and `random` gives the chance floor.
9. **Mutation testing.** `python factory.py mutate` injects bugs and corrupts answers and images to prove that checks 3–5 really reject broken tasks.

Details, failure cases and every fix are in **[VALIDATION.md](VALIDATION.md)**.

## Scoring

Models must reply in JSON, as `{"answer": ...}`.
- **label**: case-insensitive exact match, and the answer must be one of the allowed choices.
- **int**: exact match.
- **float**: within the stated tolerance (only used where a value is read off an axis or dial).
- **bool**: true/false or yes/no.

Unparseable replies count as wrong and are reported separately as `parse_error`, so format failures aren't confused with reasoning failures.

## Setup and run

Requires Python 3.10+. No API key is needed for the full pipeline; keys are only needed to benchmark real models.

```bash
pip install -r requirements.txt
sh run_pipeline.sh            # Windows: run_pipeline.bat
```
`run_pipeline.sh` runs: generate → tests (including mutation tests) → oracle and random → report → findings → mutation report → export to `samples/` and `evidence/`. It ends with `PIPELINE OK`.

**With Docker** (clean environment):
```bash
docker build -f Dockerfile.pipeline -t vtf-pipeline .
docker run --rm -v "$PWD/output:/app/output" vtf-pipeline
```

**Step by step:**
```bash
python factory.py generate                       # -> output/tasks.jsonl + images (same seed -> same 920 tasks)
python -m pytest -q
python factory.py evaluate --model oracle        # must be 100%
python factory.py evaluate --model random --no-image-baseline
python factory.py report                         # -> output/report.md + chart
python factory.py findings                       # -> output/findings.md (strengths/weaknesses, 95% CIs)
python factory.py mutate                         # -> output/mutation_report.md
python factory.py export                         # -> samples/ and evidence/
```

**Benchmark real models:**
```bash
cp .env.example .env                             # fill in keys locally; never commit .env
python factory.py evaluate --model gemini:gemini-2.5-flash --no-image-baseline --limit 200
python factory.py bench --models vertex:gemini-3.5-flash,requesty:auto --limit 200
```
Answers are cached in `output/results/`, so a re-run only asks what's missing. `--limit 200` picks a deterministic sample balanced over family, difficulty and question type, with the other looks of each picked task included so look comparisons are paired.

Supported providers: `vertex:` (Gemini on Google Cloud), `gemini:`, `groq:`, `openai:`, `openrouter:`, `requesty:`, `ollama:` (local), `omniroute:` (local gateway) and `anthropic:`. Any OpenAI-compatible endpoint can be added with one line in `PROVIDERS` in `vtf/models.py`.

**Many models through OmniRoute.** [OmniRoute](https://github.com/diegosouzapw/OmniRoute) is a self-hosted gateway with one OpenAI-compatible endpoint in front of 60+ providers, including free tiers:
```bash
npm install -g omniroute && omniroute            # dashboard at http://localhost:20128: connect providers there
python factory.py probe --provider omniroute     # keeps only models that can actually see an image
python factory.py bench --models omniroute:auto --limit 200
```

**Realistic images (optional).** `python factory.py realistic` asks Nano Banana (Vertex AI) to redraw our images in a photo style. A human approves each one in `review.html` / `review.csv`, and only approved images become tasks. Answers still come from the spec. This step was not used for the reported results.

**Web app.** `uvicorn app.server:app` serves the site used for the live demo (`Dockerfile` is the Cloud Run image): a 3D walk through the factory, a leaderboard with 95% confidence ranges and each model's weakest skill, a **head-to-head** view (two models on the same questions, with the tasks where only one was right), a task explorer, and "ask a model live". Every model with saved results in `output/results/` appears automatically.

## Repository layout

| Path | What |
|---|---|
| `factory.py` | CLI: generate, evaluate, bench, report, findings, mutate, export, probe, realistic |
| `vtf/generators/` | one module per family: spec → answer → image |
| `vtf/validators.py` | independent re-derivation, determinism and image checks |
| `vtf/styles.py` | sketch, camera and scan looks |
| `vtf/models.py` | model adapters (key handling, retries, redaction) |
| `vtf/mutation.py` | mutation testing |
| `vtf/findings.py` | strengths and weaknesses with confidence intervals |
| `tests/` | unit and mutation tests |
| `samples/` | 40 sample tasks covering every family, difficulty and look; browse `samples/README.md` |
| `evidence/` | report, findings, mutation report, generation stats, raw model answers |
| `app/`, `web/` | web app (leaderboard, head to head, task explorer, live asks) |
| `docs/` | solution deck (PDF), app screenshots |
| `tools/build_deck.py` | rebuilds the deck from the results (`--template <organisers' pptx> --pdf`) |

## Models and tools used (declared)

- **Evaluated models:** Gemini 3.5 Flash and Gemini 3.8 Flash (Google Vertex AI); Gemma 4 31B (via Requesty); Nemotron 3 Nano Omni, Nemotron 3.5 Super VL, Dots3 Note and Particle-1 (OpenRouter free tier, small samples only).
- **Optional:** Nano Banana (Gemini image model) for photo-style variants, gated by human review; OmniRoute as a gateway to more providers.
- **Libraries:** Pillow, NumPy, matplotlib, PyYAML, pytest, google-genai; FastAPI and Uvicorn (web app); three.js (3D web view); DejaVu and Patrick Hand fonts (bundled, with licences in `vtf/fonts/`).
- **Coding assistants:** AI coding assistants were used while building the pipeline. No AI model creates task answers.

All task logic, generators, validators and scoring are original.

## Limitations

- The images are synthetic. The camera, sketch and scan looks are simulated, not real photos, so transfer to real-world images isn't shown.
- Circuits are series-parallel resistor networks with one battery (no bridges, capacitors or transistors).
- Warehouse items are drawn as clean icons, with no occlusion or stacking.
- The strongest model is near the ceiling (98.9%), so the hard levels need to get harder. The `expert` level is the first step.
- Most free models were tested on small samples (fewer than 50 tasks), so their scores have wide confidence intervals and are listed but not used for conclusions.
- The blind baseline flags guessable questions, but yes/no questions are right 50% of the time by chance.
