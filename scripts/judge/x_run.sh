#!/usr/bin/env bash
# Run one experiment's judge_units.jsonl on GLM-5.3-Flash: scripts/judge/x_run.sh <dir under logs/12-judge/x>.
set -euo pipefail
R=$(pwd)/logs/12-judge/x/$1
rm -rf "$R/logs"
uv run inspect eval src/earh/judge/task.py@judge -T units="$R/judge_units.jsonl" \
  --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
  --log-dir "$R/logs" --display plain > "$R/run.out" 2>&1 || { tail -20 "$R/run.out"; exit 1; }
grep -h "tokens \[" "$R/run.out" | tail -1 | cut -c1-90
