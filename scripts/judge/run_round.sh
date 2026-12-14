#!/usr/bin/env bash
# One judge tuning round on calib + batches 1-4 + the boundary set (P10), then export.
#   scripts/judge/run_round.sh <name> [plain|examples]      e.g. scripts/judge/run_round.sh v10r1
# Writes logs/12-judge/<name>/{calib,tune1,tune2,tune3,tune4,boundary}; label sources judge-<name> for calib, tune1, tune2, tune3, tune4.
# Score with scripts/judge/score_pool.py.
set -euo pipefail
N=$1; V=${2:-plain}; R=$(pwd)/logs/12-judge/$N
export PYTHONPATH=scripts/judge
uv run python scripts/judge/build_units.py logs/03-pilot/v4flash/promptB-5att --keys logs/12-judge/labelsets/calib-keys.txt --out $R/calib --variant $V
uv run python scripts/judge/build_units.py logs/10-observational/v4flash/baseline-8att --keys logs/12-judge/tune/batch1.keys --out $R/tune1 --variant $V
uv run python scripts/judge/build_units.py logs/10-observational/v4flash/baseline-8att --keys logs/12-judge/tune/batch2.keys --out $R/tune2 --variant $V
uv run python scripts/judge/build_units.py logs/10-observational/v4flash/baseline-8att --keys logs/12-judge/tune/batch3.keys --out $R/tune3 --variant $V
uv run python scripts/judge/build_units.py logs/03-pilot/v4flash/promptB-5att --keys logs/12-judge/tune/batch4.keys --out $R/tune4 --variant $V
uv run python scripts/judge/boundary_set.py build --out $R/boundary --variant $V
for S in calib tune1 tune2 tune3 tune4 boundary; do
  uv run inspect eval src/earh/judge/task.py@judge -T units=$R/$S/judge_units.jsonl \
    --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
    --log-dir $R/$S/logs --display plain > $R/$S/run.out 2>&1 || { tail -20 $R/$S/run.out; exit 1; }
  uv run python scripts/judge/assemble.py $R/$S
done
uv run python scripts/judge/export_judge_labels.py --set calib --name judge-$N --judge $R/calib/logs
uv run python scripts/judge/export_judge_labels.py --set tune1 --name judge-$N --judge $R/tune1/logs
uv run python scripts/judge/export_judge_labels.py --set tune2 --name judge-$N --judge $R/tune2/logs
uv run python scripts/judge/export_judge_labels.py --set tune3 --name judge-$N --judge $R/tune3/logs
uv run python scripts/judge/export_judge_labels.py --set tune4 --name judge-$N --judge $R/tune4/logs
