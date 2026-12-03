# Evaluation report

## Leaderboard

| model | with image | without image | n |
|---|---|---|---|
| groq_qwen_qwen3.8-27b | 100.0% | 24.2% | 30 |
| openrouter_nvidia_nemotron-3-nano-omni-30b-a3b-reasoning_free | 100.0% |  | 20 |
| openrouter_particle-ai_particle-1_free | 100.0% |  | 1 |
| oracle | 100.0% |  | 920 |
| requesty_google_gemma-4-31b-it | 100.0% | 6.7% | 15 |
| vertex_gemini-3.8-flash | 98.9% | 22.3% | 282 |
| vertex_gemini-3.5-flash | 97.2% | 24.5% | 281 |
| openrouter_nvidia_nemotron-3.5-super-vl_free | 88.2% |  | 76 |
| openrouter_dots-studio_dots-3-note-preview_free | 83.3% |  | 24 |
| random | 16.8% | 18.4% | 920 |

## groq_qwen_qwen3.8-27b

- Accuracy with image: **100.0%** (n=30)
- Accuracy without image (leakage baseline): 24.2%
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| bar_chart | 30 | 100.0% |

| style | n | accuracy |
|---|---|---|
| clean | 14 | 100.0% |
| scan | 16 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 13 | 100.0% |
| hard | 10 | 100.0% |
| medium | 7 | 100.0% |

| question_type | n | accuracy |
|---|---|---|
| argmax | 10 | 100.0% |
| argmin | 8 | 100.0% |
| compare | 5 | 100.0% |
| count_above | 3 | 100.0% |
| difference | 4 | 100.0% |

Tasks answered correctly without the image (review for leakage / chance): 8

## openrouter_dots-studio_dots-3-note-preview_free

- Accuracy with image: **83.3%** (n=24)
- Parse errors: 4

| family | n | accuracy |
|---|---|---|
| bar_chart | 10 | 100.0% |
| circuit | 10 | 90.0% |
| gauge | 1 | 100.0% |
| grid_path | 2 | 0.0% |
| logic | 1 | 0.0% |

| style | n | accuracy |
|---|---|---|
| clean | 14 | 71.4% |
| scan | 5 | 100.0% |
| sketch | 5 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 11 | 81.8% |
| hard | 4 | 100.0% |
| medium | 9 | 77.8% |

| question_type | n | accuracy |
|---|---|---|
| argmax | 6 | 100.0% |
| argmin | 4 | 100.0% |
| count | 6 | 100.0% |
| current | 4 | 75.0% |
| flip | 1 | 0.0% |
| in_red | 1 | 100.0% |
| reachable | 1 | 0.0% |
| shortest_path | 1 | 0.0% |

## openrouter_nvidia_nemotron-3-nano-omni-30b-a3b-reasoning_free

- Accuracy with image: **100.0%** (n=20)
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| bar_chart | 10 | 100.0% |
| circuit | 7 | 100.0% |
| gauge | 2 | 100.0% |
| warehouse | 1 | 100.0% |

| style | n | accuracy |
|---|---|---|
| camera | 2 | 100.0% |
| clean | 10 | 100.0% |
| scan | 5 | 100.0% |
| sketch | 3 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 11 | 100.0% |
| hard | 4 | 100.0% |
| medium | 5 | 100.0% |

| question_type | n | accuracy |
|---|---|---|
| argmax | 6 | 100.0% |
| argmin | 4 | 100.0% |
| count | 5 | 100.0% |
| count_shelf | 1 | 100.0% |
| current | 2 | 100.0% |
| in_red | 1 | 100.0% |
| read | 1 | 100.0% |

## openrouter_nvidia_nemotron-3.5-super-vl_free

- Accuracy with image: **88.2%** (n=76)
- Parse errors: 9

| family | n | accuracy |
|---|---|---|
| bar_chart | 38 | 94.7% |
| circuit | 34 | 85.3% |
| gauge | 3 | 66.7% |
| grid_path | 1 | 0.0% |

| style | n | accuracy |
|---|---|---|
| camera | 2 | 50.0% |
| clean | 37 | 89.2% |
| scan | 19 | 94.7% |
| sketch | 18 | 83.3% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 31 | 96.8% |
| expert | 14 | 64.3% |
| hard | 14 | 85.7% |
| medium | 17 | 94.1% |

| question_type | n | accuracy |
|---|---|---|
| argmax | 12 | 100.0% |
| argmin | 8 | 100.0% |
| compare | 6 | 100.0% |
| count | 10 | 100.0% |
| count_above | 6 | 100.0% |
| current | 8 | 75.0% |
| difference | 6 | 66.7% |
| in_red | 1 | 100.0% |
| largest | 5 | 100.0% |
| most_full | 1 | 0.0% |
| reachable | 1 | 0.0% |
| read | 1 | 100.0% |
| relation | 6 | 100.0% |
| total_r | 5 | 40.0% |

## openrouter_particle-ai_particle-1_free

- Accuracy with image: **100.0%** (n=1)
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| logic | 1 | 100.0% |

| style | n | accuracy |
|---|---|---|
| camera | 1 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| medium | 1 | 100.0% |

| question_type | n | accuracy |
|---|---|---|
| gate_count | 1 | 100.0% |

## oracle

- Accuracy with image: **100.0%** (n=920)
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| bar_chart | 120 | 100.0% |
| circuit | 190 | 100.0% |
| gauge | 120 | 100.0% |
| grid_path | 60 | 100.0% |
| logic | 120 | 100.0% |
| shapes_spatial | 60 | 100.0% |
| warehouse | 250 | 100.0% |

| style | n | accuracy |
|---|---|---|
| camera | 245 | 100.0% |
| clean | 520 | 100.0% |
| scan | 60 | 100.0% |
| sketch | 95 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 280 | 100.0% |
| expert | 80 | 100.0% |
| hard | 280 | 100.0% |
| medium | 280 | 100.0% |

| question_type | n | accuracy |
|---|---|---|
| above | 15 | 100.0% |
| argmax | 24 | 100.0% |
| argmin | 24 | 100.0% |
| compare | 50 | 100.0% |
| count | 53 | 100.0% |
| count_above | 24 | 100.0% |
| count_shelf | 38 | 100.0% |
| count_type | 38 | 100.0% |
| current | 38 | 100.0% |
| difference | 24 | 100.0% |
| empty_slots | 38 | 100.0% |
| flip | 32 | 100.0% |
| gate_count | 20 | 100.0% |
| in_red | 38 | 100.0% |
| largest | 53 | 100.0% |
| left_of | 15 | 100.0% |
| most_full | 24 | 100.0% |
| most_shelf | 38 | 100.0% |
| output | 34 | 100.0% |
| output_gate | 34 | 100.0% |
| reachable | 30 | 100.0% |
| read | 58 | 100.0% |
| relation | 38 | 100.0% |
| restock | 38 | 100.0% |
| shortest_path | 30 | 100.0% |
| stock_value | 34 | 100.0% |
| total_r | 38 | 100.0% |

## random

- Accuracy with image: **16.8%** (n=920)
- Accuracy without image (leakage baseline): 18.4%
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| bar_chart | 120 | 16.7% |
| circuit | 190 | 15.3% |
| gauge | 120 | 34.2% |
| grid_path | 60 | 23.3% |
| logic | 120 | 19.2% |
| shapes_spatial | 60 | 11.7% |
| warehouse | 250 | 8.4% |

| style | n | accuracy |
|---|---|---|
| camera | 245 | 17.1% |
| clean | 520 | 17.5% |
| scan | 60 | 13.3% |
| sketch | 95 | 14.7% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 280 | 13.9% |
| expert | 80 | 8.8% |
| hard | 280 | 20.7% |
| medium | 280 | 18.2% |

| question_type | n | accuracy |
|---|---|---|
| above | 15 | 33.3% |
| argmax | 24 | 12.5% |
| argmin | 24 | 12.5% |
| compare | 50 | 52.0% |
| count | 53 | 3.8% |
| count_above | 24 | 4.2% |
| count_shelf | 38 | 0.0% |
| count_type | 38 | 10.5% |
| current | 38 | 0.0% |
| difference | 24 | 4.2% |
| empty_slots | 38 | 5.3% |
| flip | 32 | 46.9% |
| gate_count | 20 | 10.0% |
| in_red | 38 | 71.1% |
| largest | 53 | 13.2% |
| left_of | 15 | 0.0% |
| most_full | 24 | 41.7% |
| most_shelf | 38 | 0.0% |
| output | 34 | 2.9% |
| output_gate | 34 | 14.7% |
| reachable | 30 | 40.0% |
| read | 58 | 6.9% |
| relation | 38 | 57.9% |
| restock | 38 | 2.6% |
| shortest_path | 30 | 6.7% |
| stock_value | 34 | 0.0% |
| total_r | 38 | 0.0% |

Tasks answered correctly without the image (review for leakage / chance): 169

## requesty_google_gemma-4-31b-it

- Accuracy with image: **100.0%** (n=15)
- Accuracy without image (leakage baseline): 6.7%
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| bar_chart | 13 | 100.0% |
| circuit | 2 | 100.0% |

| style | n | accuracy |
|---|---|---|
| clean | 8 | 100.0% |
| scan | 7 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 8 | 100.0% |
| hard | 5 | 100.0% |
| medium | 2 | 100.0% |

| question_type | n | accuracy |
|---|---|---|
| argmax | 6 | 100.0% |
| argmin | 3 | 100.0% |
| compare | 4 | 100.0% |
| count | 1 | 100.0% |
| largest | 1 | 100.0% |

Tasks answered correctly without the image (review for leakage / chance): 1

## vertex_gemini-3.5-flash

- Accuracy with image: **97.2%** (n=281)
- Accuracy without image (leakage baseline): 24.5%
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| bar_chart | 38 | 100.0% |
| circuit | 77 | 100.0% |
| gauge | 24 | 95.8% |
| grid_path | 10 | 90.0% |
| logic | 30 | 100.0% |
| shapes_spatial | 16 | 93.8% |
| warehouse | 86 | 94.2% |

| style | n | accuracy |
|---|---|---|
| camera | 70 | 94.3% |
| clean | 153 | 97.4% |
| scan | 19 | 100.0% |
| sketch | 39 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 70 | 100.0% |
| expert | 79 | 98.7% |
| hard | 66 | 90.9% |
| medium | 66 | 98.5% |

| question_type | n | accuracy |
|---|---|---|
| above | 6 | 100.0% |
| argmax | 12 | 100.0% |
| argmin | 8 | 100.0% |
| compare | 20 | 100.0% |
| count | 24 | 100.0% |
| count_above | 6 | 100.0% |
| count_shelf | 14 | 100.0% |
| count_type | 12 | 100.0% |
| current | 16 | 100.0% |
| difference | 6 | 100.0% |
| empty_slots | 12 | 75.0% |
| flip | 12 | 100.0% |
| gate_count | 4 | 100.0% |
| in_red | 12 | 91.7% |
| largest | 17 | 100.0% |
| left_of | 3 | 66.7% |
| most_full | 4 | 100.0% |
| most_shelf | 12 | 100.0% |
| output | 8 | 100.0% |
| output_gate | 6 | 100.0% |
| reachable | 6 | 83.3% |
| read | 8 | 100.0% |
| relation | 13 | 100.0% |
| restock | 12 | 91.7% |
| shortest_path | 4 | 100.0% |
| stock_value | 10 | 90.0% |
| total_r | 14 | 100.0% |

Tasks answered correctly without the image (review for leakage / chance): 69

## vertex_gemini-3.8-flash

- Accuracy with image: **98.9%** (n=282)
- Accuracy without image (leakage baseline): 22.3%
- Parse errors: 0

| family | n | accuracy |
|---|---|---|
| bar_chart | 38 | 100.0% |
| circuit | 78 | 100.0% |
| gauge | 24 | 95.8% |
| grid_path | 10 | 100.0% |
| logic | 30 | 100.0% |
| shapes_spatial | 16 | 100.0% |
| warehouse | 86 | 97.7% |

| style | n | accuracy |
|---|---|---|
| camera | 70 | 97.1% |
| clean | 154 | 99.4% |
| scan | 19 | 100.0% |
| sketch | 39 | 100.0% |

| difficulty | n | accuracy |
|---|---|---|
| easy | 70 | 100.0% |
| expert | 80 | 97.5% |
| hard | 66 | 98.5% |
| medium | 66 | 100.0% |

| question_type | n | accuracy |
|---|---|---|
| above | 6 | 100.0% |
| argmax | 12 | 100.0% |
| argmin | 8 | 100.0% |
| compare | 20 | 100.0% |
| count | 24 | 100.0% |
| count_above | 6 | 100.0% |
| count_shelf | 14 | 100.0% |
| count_type | 12 | 100.0% |
| current | 16 | 100.0% |
| difference | 6 | 100.0% |
| empty_slots | 12 | 91.7% |
| flip | 12 | 100.0% |
| gate_count | 4 | 100.0% |
| in_red | 12 | 100.0% |
| largest | 17 | 100.0% |
| left_of | 3 | 100.0% |
| most_full | 4 | 100.0% |
| most_shelf | 12 | 100.0% |
| output | 8 | 100.0% |
| output_gate | 6 | 100.0% |
| reachable | 6 | 100.0% |
| read | 8 | 87.5% |
| relation | 14 | 100.0% |
| restock | 12 | 91.7% |
| shortest_path | 4 | 100.0% |
| stock_value | 10 | 100.0% |
| total_r | 14 | 100.0% |

Tasks answered correctly without the image (review for leakage / chance): 63

![accuracy by difficulty](accuracy_by_difficulty.png)
