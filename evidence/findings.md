# Findings: where vision models succeed and fail

Built by `python factory.py findings` from the saved answers in `output/results/`. Conclusions use only models with at least 50 image answers; intervals are 95% Wilson intervals.

## Leaderboard

| model | n (image) | accuracy with image | 95% CI | blind (no image) | vision gain | parse errors |
|---|---|---|---|---|---|---|
| groq_qwen_qwen3.8-27b *(small sample)* | 31 | **100%** | 89.0%-100.0% | 23.5% | +76 pts | 0 |
| openrouter_nvidia_nemotron-3-nano-omni-30b-a3b-reasoning_free *(small sample)* | 20 | **100%** | 83.9%-100% | - | - | 0 |
| openrouter_particle-ai_particle-1_free *(small sample)* | 1 | **100%** | 20.7%-100% | - | - | 0 |
| oracle | 920 | **100%** | 99.6%-100% | - | - | 0 |
| requesty_google_gemma-4-31b-it *(small sample)* | 15 | **100%** | 79.6%-100% | 6.7% | +93 pts | 0 |
| vertex_gemini-3.8-flash | 282 | **98.9%** | 96.9%-99.6% | 22.3% | +77 pts | 0 |
| vertex_gemini-3.5-flash | 281 | **97.2%** | 94.5%-98.6% | 24.5% | +73 pts | 0 |
| openrouter_nvidia_nemotron-3.5-super-vl_free | 76 | **88.2%** | 79.0%-93.6% | - | - | 9 |
| openrouter_dots-studio_dots-3-note-preview_free *(small sample)* | 24 | **83.3%** | 64.1%-93.3% | - | - | 4 |
| random | 920 | **16.8%** | 14.6%-19.4% | 18.4% | -2 pts | 0 |

`oracle` returns the answer key (must be 100%: proves scoring is wired correctly). `random` guesses (the chance floor).

## What is hard for every model

Question types ranked by average accuracy over the models above (with image).

| family / question type | openrouter_nvidia_nemotron-3.5-super-vl_free | vertex_gemini-3.5-flash | vertex_gemini-3.8-flash | average |
|---|---|---|---|---|
| grid_path / reachable | 0% (1) | 83.3% (6) | 100% (6) | 61.1% |
| gauge / most_full | 0% (1) | 100% (4) | 100% (4) | 66.7% |
| circuit / total_r | 40.0% (5) | 100% (14) | 100% (14) | 80.0% |
| shapes_spatial / left_of | - | 66.7% (3) | 100% (3) | 83.3% |
| warehouse / empty_slots | - | 75.0% (12) | 91.7% (12) | 83.3% |
| bar_chart / difference | 66.7% (6) | 100% (6) | 100% (6) | 88.9% |
| circuit / current | 75.0% (8) | 100% (16) | 100% (16) | 91.7% |
| warehouse / restock | - | 91.7% (12) | 91.7% (12) | 91.7% |
| warehouse / stock_value | - | 90.0% (10) | 100% (10) | 95.0% |
| gauge / read | 100% (1) | 100% (8) | 87.5% (8) | 95.8% |
| gauge / in_red | 100% (1) | 91.7% (12) | 100% (12) | 97.2% |
| bar_chart / argmax | 100% (12) | 100% (12) | 100% (12) | 100% |
| bar_chart / argmin | 100% (8) | 100% (8) | 100% (8) | 100% |
| bar_chart / compare | 100% (6) | 100% (6) | 100% (6) | 100% |
| bar_chart / count_above | 100% (6) | 100% (6) | 100% (6) | 100% |
| circuit / count | 100% (10) | 100% (20) | 100% (20) | 100% |
| circuit / largest | 100% (5) | 100% (14) | 100% (14) | 100% |
| circuit / relation | 100% (6) | 100% (13) | 100% (14) | 100% |
| grid_path / shortest_path | - | 100% (4) | 100% (4) | 100% |
| logic / flip | - | 100% (12) | 100% (12) | 100% |
| logic / gate_count | - | 100% (4) | 100% (4) | 100% |
| logic / output | - | 100% (8) | 100% (8) | 100% |
| logic / output_gate | - | 100% (6) | 100% (6) | 100% |
| shapes_spatial / above | - | 100% (6) | 100% (6) | 100% |
| shapes_spatial / count | - | 100% (4) | 100% (4) | 100% |
| shapes_spatial / largest | - | 100% (3) | 100% (3) | 100% |
| warehouse / compare | - | 100% (14) | 100% (14) | 100% |
| warehouse / count_shelf | - | 100% (14) | 100% (14) | 100% |
| warehouse / count_type | - | 100% (12) | 100% (12) | 100% |
| warehouse / most_shelf | - | 100% (12) | 100% (12) | 100% |

## openrouter_nvidia_nemotron-3.5-super-vl_free

Overall with image: **88.2%** (n=76).

**Weak spots** (below its own average):
- circuit / total_r: 40.0% (2/5)
- bar_chart / difference: 66.7% (4/6)
- circuit / current: 75.0% (6/8)

**Never wrong** (6+ questions each): bar_chart/argmax, bar_chart/argmin, bar_chart/compare, bar_chart/count_above, circuit/count, circuit/relation

**By difficulty:** easy 96.8% (n=31), medium 94.1% (n=17), hard 85.7% (n=14), expert 64.3% (n=14)

**Same question, different look (paired):** scan: clean 94.7% -> scan 94.7% (n=19); sketch: clean 86.7% -> sketch 86.7% (n=15)

Example mistakes:

| task | question | correct | model said |
|---|---|---|---|
| bar_chart-hard-0003 | What is the value for East minus the value for Delta? | 39 |  |
| bar_chart-hard-0003-scan | What is the value for East minus the value for Delta? | 39 |  |
| circuit-expert-0003 | What is the total (equivalent) resistance connected to the battery, in ohms? Give a number rounded to one decimal place. | 218.31 |  |
| circuit-expert-0003-sketch | What is the total (equivalent) resistance connected to the battery, in ohms? Give a number rounded to one decimal place. | 218.31 |  |

## vertex_gemini-3.5-flash

Overall with image: **97.2%** (n=281).

**Weak spots** (below its own average):
- shapes_spatial / left_of: 66.7% (2/3)
- warehouse / empty_slots: 75.0% (9/12)
- grid_path / reachable: 83.3% (5/6)
- warehouse / stock_value: 90.0% (9/10)
- gauge / in_red: 91.7% (11/12)
- warehouse / restock: 91.7% (11/12)

**Never wrong** (6+ questions each): bar_chart/argmax, bar_chart/argmin, bar_chart/compare, bar_chart/count_above, bar_chart/difference, circuit/count, circuit/current, circuit/largest, circuit/relation, circuit/total_r, gauge/read, logic/flip, logic/output, logic/output_gate, shapes_spatial/above, warehouse/compare, warehouse/count_shelf, warehouse/count_type, warehouse/most_shelf

**By difficulty:** easy 100% (n=70), medium 98.5% (n=66), hard 90.9% (n=66), expert 98.7% (n=79)

**Same question, different look (paired):** camera: clean 97.1% -> camera 94.3% (n=70); scan: clean 100% -> scan 100% (n=19); sketch: clean 100% -> sketch 100% (n=38)

Example mistakes:

| task | question | correct | model said |
|---|---|---|---|
| gauge-hard-0001 | Is the 'Tank level' needle inside the red danger zone? | True | False |
| grid_path-hard-0002 | Black cells are walls. You may move one cell up, down, left or right (no diagonals) and cannot pass through walls. Can y | False | True |
| shapes_spatial-medium-0001 | There is exactly one object directly to the left of the red square (roughly the same height). What colour is it? | yellow | blue |
| warehouse-expert-0002-camera | How many slots on Shelf 7 are empty? | 2 | 3 |

## vertex_gemini-3.8-flash

Overall with image: **98.9%** (n=282).

**Weak spots** (below its own average):
- gauge / read: 87.5% (7/8)
- warehouse / empty_slots: 91.7% (11/12)
- warehouse / restock: 91.7% (11/12)

**Never wrong** (6+ questions each): bar_chart/argmax, bar_chart/argmin, bar_chart/compare, bar_chart/count_above, bar_chart/difference, circuit/count, circuit/current, circuit/largest, circuit/relation, circuit/total_r, gauge/in_red, grid_path/reachable, logic/flip, logic/output, logic/output_gate, shapes_spatial/above, warehouse/compare, warehouse/count_shelf, warehouse/count_type, warehouse/most_shelf, warehouse/stock_value

**By difficulty:** easy 100% (n=70), medium 100% (n=66), hard 98.5% (n=66), expert 97.5% (n=80)

**Same question, different look (paired):** camera: clean 98.6% -> camera 97.1% (n=70); scan: clean 100% -> scan 100% (n=19); sketch: clean 100% -> sketch 100% (n=39)

Example mistakes:

| task | question | correct | model said |
|---|---|---|---|
| gauge-hard-0000-camera | What does the 'Motor current' gauge read, in A? | 24.0 | 20 |
| warehouse-expert-0002-camera | How many slots on Shelf 7 are empty? | 2 | 4 |
| warehouse-expert-0012 | How many items are needed in total to completely fill Shelf 3 and Shelf 4? | 4 | 5 |

## Do the questions need the image?

- **vertex_gemini-3.5-flash** without the image: 24.5% (n=282). Most guessable types: most_full 75.0%, output 75.0%, in_red 66.7%. Yes/no questions are ~50% by chance, which is why answers are balanced.
- **vertex_gemini-3.8-flash** without the image: 22.3% (n=282). Most guessable types: output 87.5%, in_red 66.7%, reachable 50.0%. Yes/no questions are ~50% by chance, which is why answers are balanced.
