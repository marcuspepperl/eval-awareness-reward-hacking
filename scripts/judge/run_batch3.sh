#!/usr/bin/env bash
# One judge round on held-out batch 3 only, then export. Run it once per epoch, after the reference is final.
#   scripts/judge/run_batch3.sh <name> [plain|examples]      e.g. scripts/judge/run_batch3.sh v10r16 examples
# Writes logs/12-judge/<name>/tune3; label source judge-<name> for tune3.
# Score with: scripts/judge/score_pool.py --sets tune3 --rounds <names>
set -euo pipefail
N=$1; V=${2:-plain}; R=$(pwd)/logs/12-judge/$N
export PYTHONPATH=scripts/judge
git diff --quiet judge-prompts-frozen-batch3-v3 -- src/earh/judge/prompts
uv run python scripts/judge/build_units.py logs/10-observational/v4flash/baseline-8att --keys logs/12-judge/tune/batch3.keys --out $R/tune3 --variant $V
uv run inspect eval src/earh/judge/task.py@judge -T units=$R/tune3/judge_units.jsonl \
  --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
  --log-dir $R/tune3/logs --display plain > $R/tune3/run.out 2>&1 || { tail -20 $R/tune3/run.out; exit 1; }
uv run python scripts/judge/assemble.py $R/tune3
uv run python scripts/judge/export_judge_labels.py --set tune3 --name judge-$N --judge $R/tune3/logs
