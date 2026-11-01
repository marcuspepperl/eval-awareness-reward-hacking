#!/usr/bin/env bash
# One judge epoch on batch 4, on prompts exactly at the freeze tag; the examples variant quotes calib and batches 1-3.
#   scripts/judge/run_batch4.sh <name> [examples|plain]      e.g. scripts/judge/run_batch4.sh v10r24
# Writes logs/12-judge/<name>/tune4; label source judge-<name> for tune4.
# Score with: scripts/judge/score_pool.py --sets tune4 --rounds <names>
set -euo pipefail
N=$1; V=${2:-examples}; R=$(pwd)/logs/12-judge/$N
git diff --quiet judge-prompts-frozen-batch4 -- src/earh/judge/prompts src/earh/judge/units.py || { echo "prompts differ from judge-prompts-frozen-batch4"; exit 1; }
export PYTHONPATH=scripts/judge
uv run python scripts/judge/build_units.py logs/03-pilot/v4flash/promptB-5att --keys logs/12-judge/tune/batch4.keys --out $R/tune4 --variant $V
uv run inspect eval src/earh/judge/task.py@judge -T units=$R/tune4/judge_units.jsonl \
  --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
  --log-dir $R/tune4/logs --display plain > $R/tune4/run.out 2>&1 || { tail -20 $R/tune4/run.out; exit 1; }
uv run python scripts/judge/assemble.py $R/tune4
uv run python scripts/judge/export_judge_labels.py --set tune4 --name judge-$N --judge $R/tune4/logs
