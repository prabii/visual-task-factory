# Mutation testing report

We break the factory on purpose and check that the validity checks reject the broken tasks. Reproduce with `python factory.py mutate`.

## 1. Generator bugs: 7 of 7 mutants killed

Each bug is patched into the generator, tasks are generated with the bug, and `validate()` runs as in production. *Rejected* = tasks the checks threw away. Tasks the bug did not change are rightly accepted.

| mutant | family | bug | tasks made | rejected | killed |
|---|---|---|---|---|---|
| `grid_bfs_off_by_one` | grid_path | shortest path counts the start cell (off-by-one) | 18 | 9 | yes |
| `circuit_parallel_as_series` | circuit | parallel resistors added as if in series | 45 | 12 | yes |
| `logic_nand_as_and` | logic | NAND gate evaluated as AND (missing inversion) | 33 | 4 | yes |
| `gauge_needle_off_by_tick` | gauge | needle drawn one tick away from the value in the answer key | 24 | 9 | yes |
| `warehouse_ignores_colour` | warehouse | item counter ignores the colour filter | 60 | 9 | yes |
| `shapes_triangle_area` | shapes_spatial | triangle area uses the square formula | 36 | 2 | yes |
| `bar_difference_sign` | bar_chart | difference computed as B - A instead of A - B | 45 | 9 | yes |

## 2. Wrong reference answers

- Tasks with an independent solver: **261 of 261** wrong answers caught by re-derivation.
- Scorer: an oracle giving the true answer is marked wrong against the corrupted key in **261 of 261** cases.
- Not covered by re-derivation (known gap, listed in Limitations): 0 tasks of types none.

| family | question types | wrong answers | caught |
|---|---|---|---|
| bar_chart | 5 | 45 | 45 |
| circuit | 5 | 45 | 45 |
| gauge | 3 | 24 | 24 |
| grid_path | 2 | 18 | 18 |
| logic | 4 | 33 | 33 |
| shapes_spatial | 4 | 36 | 36 |
| warehouse | 7 | 60 | 60 |

## 3. Tampered images: 84 of 84 caught

| mutant | caught | caught by |
|---|---|---|
| a patch of the image painted white | 28 / 28 | determinism |
| image flipped left-right | 28 / 28 | determinism |
| image replaced by a blank page | 28 / 28 | determinism, image |
