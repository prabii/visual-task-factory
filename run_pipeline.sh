#!/usr/bin/env sh
# End-to-end pipeline, no API keys needed:
#   generate -> unit + mutation tests -> sanity models -> report -> findings -> mutation report -> export
# Add real models afterwards with:  python factory.py bench --models <spec>,<spec> --limit 200
set -e
PY="${PYTHON:-python}"
export PYTHONIOENCODING=utf-8 MPLBACKEND=Agg

echo "== 1/7 generate the task bank (seeded: same config -> same tasks)"
$PY factory.py generate --config config.yaml

echo "== 2/7 unit tests + mutation tests"
$PY -m pytest -q

echo "== 3/7 sanity models: oracle must score 100%, random gives the chance floor"
$PY factory.py evaluate --model oracle --fresh
$PY factory.py evaluate --model random --no-image-baseline --fresh

echo "== 4/7 report"
$PY factory.py report

echo "== 5/7 findings (uses every model answer saved in output/results/)"
$PY factory.py findings

echo "== 6/7 mutation testing report"
$PY factory.py mutate

echo "== 7/7 export samples/ and evidence/"
$PY factory.py export

$PY - <<'EOF'
import json
rows = [json.loads(l) for l in open("output/results/oracle.jsonl", encoding="utf-8")]
acc = sum(r["correct"] for r in rows) / len(rows)
print(f"oracle accuracy: {acc:.1%} on {len(rows)} tasks")
assert acc == 1.0, "oracle must be 100%: scoring is broken"
EOF
echo "PIPELINE OK"
