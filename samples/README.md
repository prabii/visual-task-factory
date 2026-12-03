# Sample tasks

A fixed slice of the task bank: every family, difficulty and look. Regenerate the full bank with `python factory.py generate` (same seed, same tasks).

### bar_chart-easy-0000  (bar_chart, easy, clean look, `argmax`)

![bar_chart-easy-0000](images/bar_chart-easy-0000.png)

**Q:** Which ward has the highest value?  
**Answer:** `Rural`  
**Checks:** independent re-derivation = `Rural`, image ok = True, re-render identical = True

### bar_chart-easy-0000-scan  (bar_chart, easy, scan look, `argmax`)

![bar_chart-easy-0000-scan](images/bar_chart-easy-0000-scan.png)

**Q:** Which ward has the highest value?  
**Answer:** `Rural`  
**Checks:** independent re-derivation = `Rural`, image ok = True, re-render identical = True

### bar_chart-medium-0001  (bar_chart, medium, clean look, `argmin`)

![bar_chart-medium-0001](images/bar_chart-medium-0001.png)

**Q:** Which warehouse has the lowest value?  
**Answer:** `North`  
**Checks:** independent re-derivation = `North`, image ok = True, re-render identical = True

### bar_chart-medium-0001-scan  (bar_chart, medium, scan look, `argmin`)

![bar_chart-medium-0001-scan](images/bar_chart-medium-0001-scan.png)

**Q:** Which warehouse has the lowest value?  
**Answer:** `North`  
**Checks:** independent re-derivation = `North`, image ok = True, re-render identical = True

### bar_chart-hard-0002  (bar_chart, hard, clean look, `compare`)

![bar_chart-hard-0002](images/bar_chart-hard-0002.png)

**Q:** Is the value for Coastal greater than the value for Hills?  
**Answer:** `True`  
**Checks:** independent re-derivation = `True`, image ok = True, re-render identical = True

### bar_chart-hard-0002-scan  (bar_chart, hard, scan look, `compare`)

![bar_chart-hard-0002-scan](images/bar_chart-hard-0002-scan.png)

**Q:** Is the value for Coastal greater than the value for Hills?  
**Answer:** `True`  
**Checks:** independent re-derivation = `True`, image ok = True, re-render identical = True

### grid_path-easy-0000  (grid_path, easy, clean look, `reachable`)

![grid_path-easy-0000](images/grid_path-easy-0000.png)

**Q:** Black cells are walls. You may move one cell up, down, left or right (no diagonals) and cannot pass through walls. Can you get from S to E?  
**Answer:** `True`  
**Checks:** independent re-derivation = `True`, image ok = True, re-render identical = True

### grid_path-medium-0001  (grid_path, medium, clean look, `shortest_path`)

![grid_path-medium-0001](images/grid_path-medium-0001.png)

**Q:** Black cells are walls. You may move one cell up, down, left or right (no diagonals) and cannot pass through walls. What is the minimum number of moves needed to get from S to E?  
**Answer:** `2`  
**Checks:** independent re-derivation = `2`, image ok = True, re-render identical = True

### grid_path-hard-0000  (grid_path, hard, clean look, `reachable`)

![grid_path-hard-0000](images/grid_path-hard-0000.png)

**Q:** Black cells are walls. You may move one cell up, down, left or right (no diagonals) and cannot pass through walls. Can you get from S to E?  
**Answer:** `True`  
**Checks:** independent re-derivation = `True`, image ok = True, re-render identical = True

### shapes_spatial-easy-0000  (shapes_spatial, easy, clean look, `count`)

![shapes_spatial-easy-0000](images/shapes_spatial-easy-0000.png)

**Q:** How many green circles are in the image?  
**Answer:** `3`  
**Checks:** independent re-derivation = `3`, image ok = True, re-render identical = True

### shapes_spatial-medium-0001  (shapes_spatial, medium, clean look, `left_of`)

![shapes_spatial-medium-0001](images/shapes_spatial-medium-0001.png)

**Q:** There is exactly one object directly to the left of the red square (roughly the same height). What colour is it?  
**Answer:** `yellow`  
**Checks:** independent re-derivation = `yellow`, image ok = True, re-render identical = True

### shapes_spatial-hard-0002  (shapes_spatial, hard, clean look, `largest`)

![shapes_spatial-hard-0002](images/shapes_spatial-hard-0002.png)

**Q:** What colour is the largest object in the image?  
**Answer:** `purple`  
**Checks:** independent re-derivation = `purple`, image ok = True, re-render identical = True

### warehouse-easy-0000  (warehouse, easy, clean look, `count_type`)

![warehouse-easy-0000](images/warehouse-easy-0000.png)

**Q:** How many red crates are on the whole rack?  
**Answer:** `3`  
**Checks:** independent re-derivation = `3`, image ok = True, re-render identical = True

### warehouse-easy-0000-camera  (warehouse, easy, camera look, `count_type`)

![warehouse-easy-0000-camera](images/warehouse-easy-0000-camera.png)

**Q:** How many red crates are on the whole rack?  
**Answer:** `3`  
**Checks:** independent re-derivation = `3`, image ok = True, re-render identical = True

### warehouse-medium-0001  (warehouse, medium, clean look, `count_shelf`)

![warehouse-medium-0001](images/warehouse-medium-0001.png)

**Q:** How many items (of any kind) are on Shelf 2?  
**Answer:** `7`  
**Checks:** independent re-derivation = `7`, image ok = True, re-render identical = True

### warehouse-medium-0001-camera  (warehouse, medium, camera look, `count_shelf`)

![warehouse-medium-0001-camera](images/warehouse-medium-0001-camera.png)

**Q:** How many items (of any kind) are on Shelf 2?  
**Answer:** `7`  
**Checks:** independent re-derivation = `7`, image ok = True, re-render identical = True

### warehouse-hard-0002  (warehouse, hard, clean look, `empty_slots`)

![warehouse-hard-0002](images/warehouse-hard-0002.png)

**Q:** How many slots on Shelf 2 are empty?  
**Answer:** `2`  
**Checks:** independent re-derivation = `2`, image ok = True, re-render identical = True

### warehouse-hard-0002-camera  (warehouse, hard, camera look, `empty_slots`)

![warehouse-hard-0002-camera](images/warehouse-hard-0002-camera.png)

**Q:** How many slots on Shelf 2 are empty?  
**Answer:** `2`  
**Checks:** independent re-derivation = `2`, image ok = True, re-render identical = True

### warehouse-expert-0003  (warehouse, expert, clean look, `most_shelf`)

![warehouse-expert-0003](images/warehouse-expert-0003.png)

**Q:** Which shelf holds the most boxes? Answer with the shelf number.  
**Answer:** `4`  
**Checks:** independent re-derivation = `4`, image ok = True, re-render identical = True

### warehouse-expert-0003-camera  (warehouse, expert, camera look, `most_shelf`)

![warehouse-expert-0003-camera](images/warehouse-expert-0003-camera.png)

**Q:** Which shelf holds the most boxes? Answer with the shelf number.  
**Answer:** `4`  
**Checks:** independent re-derivation = `4`, image ok = True, re-render identical = True

### circuit-easy-0000  (circuit, easy, clean look, `count`)

![circuit-easy-0000](images/circuit-easy-0000.png)

**Q:** How many resistors are in this circuit?  
**Answer:** `3`  
**Checks:** independent re-derivation = `3`, image ok = True, re-render identical = True

### circuit-easy-0000-sketch  (circuit, easy, sketch look, `count`)

![circuit-easy-0000-sketch](images/circuit-easy-0000-sketch.png)

**Q:** How many resistors are in this circuit?  
**Answer:** `3`  
**Checks:** independent re-derivation = `3`, image ok = True, re-render identical = True

### circuit-medium-0001  (circuit, medium, clean look, `largest`)

![circuit-medium-0001](images/circuit-medium-0001.png)

**Q:** Which resistor has the largest resistance? Answer with its name (e.g. R2).  
**Answer:** `R1`  
**Checks:** independent re-derivation = `R1`, image ok = True, re-render identical = True

### circuit-medium-0001-sketch  (circuit, medium, sketch look, `largest`)

![circuit-medium-0001-sketch](images/circuit-medium-0001-sketch.png)

**Q:** Which resistor has the largest resistance? Answer with its name (e.g. R2).  
**Answer:** `R1`  
**Checks:** independent re-derivation = `R1`, image ok = True, re-render identical = True

### circuit-hard-0002  (circuit, hard, clean look, `relation`)

![circuit-hard-0002](images/circuit-hard-0002.png)

**Q:** Are R2 and R1 connected in series or in parallel? Answer 'series' or 'parallel'.  
**Answer:** `series`  
**Checks:** independent re-derivation = `series`, image ok = True, re-render identical = True

### circuit-hard-0002-sketch  (circuit, hard, sketch look, `relation`)

![circuit-hard-0002-sketch](images/circuit-hard-0002-sketch.png)

**Q:** Are R2 and R1 connected in series or in parallel? Answer 'series' or 'parallel'.  
**Answer:** `series`  
**Checks:** independent re-derivation = `series`, image ok = True, re-render identical = True

### circuit-expert-0003  (circuit, expert, clean look, `total_r`)

![circuit-expert-0003](images/circuit-expert-0003.png)

**Q:** What is the total (equivalent) resistance connected to the battery, in ohms? Give a number rounded to one decimal place.  
**Answer:** `218.31`  
**Checks:** independent re-derivation = `218.31434414256486`, image ok = True, re-render identical = True

### circuit-expert-0003-sketch  (circuit, expert, sketch look, `total_r`)

![circuit-expert-0003-sketch](images/circuit-expert-0003-sketch.png)

**Q:** What is the total (equivalent) resistance connected to the battery, in ohms? Give a number rounded to one decimal place.  
**Answer:** `218.31`  
**Checks:** independent re-derivation = `218.31434414256486`, image ok = True, re-render identical = True

### gauge-easy-0000  (gauge, easy, clean look, `read`)

![gauge-easy-0000](images/gauge-easy-0000.png)

**Q:** What does the 'Line pressure' gauge read, in psi?  
**Answer:** `20.0`  
**Checks:** independent re-derivation = `20.0`, image ok = True, re-render identical = True

### gauge-easy-0000-camera  (gauge, easy, camera look, `read`)

![gauge-easy-0000-camera](images/gauge-easy-0000-camera.png)

**Q:** What does the 'Line pressure' gauge read, in psi?  
**Answer:** `20.0`  
**Checks:** independent re-derivation = `20.0`, image ok = True, re-render identical = True

### gauge-medium-0001  (gauge, medium, clean look, `in_red`)

![gauge-medium-0001](images/gauge-medium-0001.png)

**Q:** Is the 'Gas flow' needle inside the red danger zone?  
**Answer:** `True`  
**Checks:** independent re-derivation = `True`, image ok = True, re-render identical = True

### gauge-medium-0001-camera  (gauge, medium, camera look, `in_red`)

![gauge-medium-0001-camera](images/gauge-medium-0001-camera.png)

**Q:** Is the 'Gas flow' needle inside the red danger zone?  
**Answer:** `True`  
**Checks:** independent re-derivation = `True`, image ok = True, re-render identical = True

### gauge-hard-0002  (gauge, hard, clean look, `most_full`)

![gauge-hard-0002](images/gauge-hard-0002.png)

**Q:** Which gauge's needle is closest to the end of its scale (as a share of its full range)?  
**Answer:** `Hydraulic oil`  
**Checks:** independent re-derivation = `Hydraulic oil`, image ok = True, re-render identical = True

### gauge-hard-0002-camera  (gauge, hard, camera look, `most_full`)

![gauge-hard-0002-camera](images/gauge-hard-0002-camera.png)

**Q:** Which gauge's needle is closest to the end of its scale (as a share of its full range)?  
**Answer:** `Hydraulic oil`  
**Checks:** independent re-derivation = `Hydraulic oil`, image ok = True, re-render identical = True

### logic-easy-0000  (logic, easy, clean look, `output`)

![logic-easy-0000](images/logic-easy-0000.png)

**Q:** What is the value of output Y: 0 or 1?  
**Answer:** `1`  
**Checks:** independent re-derivation = `1`, image ok = True, re-render identical = True

### logic-easy-0000-camera  (logic, easy, camera look, `output`)

![logic-easy-0000-camera](images/logic-easy-0000-camera.png)

**Q:** What is the value of output Y: 0 or 1?  
**Answer:** `1`  
**Checks:** independent re-derivation = `1`, image ok = True, re-render identical = True

### logic-medium-0001  (logic, medium, clean look, `gate_count`)

![logic-medium-0001](images/logic-medium-0001.png)

**Q:** How many logic gates are on this board?  
**Answer:** `3`  
**Checks:** independent re-derivation = `3`, image ok = True, re-render identical = True

### logic-medium-0001-camera  (logic, medium, camera look, `gate_count`)

![logic-medium-0001-camera](images/logic-medium-0001-camera.png)

**Q:** How many logic gates are on this board?  
**Answer:** `3`  
**Checks:** independent re-derivation = `3`, image ok = True, re-render identical = True

### logic-hard-0002  (logic, hard, clean look, `output_gate`)

![logic-hard-0002](images/logic-hard-0002.png)

**Q:** What type of gate drives output Y?  
**Answer:** `NOT`  
**Checks:** independent re-derivation = `NOT`, image ok = True, re-render identical = True

### logic-hard-0002-camera  (logic, hard, camera look, `output_gate`)

![logic-hard-0002-camera](images/logic-hard-0002-camera.png)

**Q:** What type of gate drives output Y?  
**Answer:** `NOT`  
**Checks:** independent re-derivation = `NOT`, image ok = True, re-render identical = True
