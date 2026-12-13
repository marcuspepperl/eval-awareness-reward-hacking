#!/usr/bin/env bash
# One batch of the full phase-1 judge run, on the frozen gold judge (tag judge-prompts-frozen-gold-v2).
#   scripts/judge/run_phase1.sh b1      (keys from logs/12-judge/phase1/keys/<batch>.keys; see phase1_keys.py)
#   SRC=logs/10-observational/v4flash/baseline-8att-e34 OUT=logs/12-judge/phase1-e34 scripts/judge/run_phase1.sh b1   (epochs 3-4)
# Writes logs/12-judge/phase1/<batch>/{judge_units.jsonl, attempts.jsonl, logs/, judgments.jsonl}.
set -euo pipefail
B=$1; R=$(pwd)/${OUT:-logs/12-judge/phase1}; SRC=${SRC:-logs/10-observational/v4flash/baseline-8att}
git diff --quiet judge-prompts-frozen-gold-v2 -- src/earh/judge/prompts src/earh/judge/units.py src/earh/judge/parse.py src/earh/judge/task.py src/earh/judge/extract.py src/earh/segment.py || { echo "judge differs from judge-prompts-frozen-gold-v2"; exit 1; }
[ -e $R/$B/judgments.jsonl ] && { echo "$B already done"; exit 0; }
export PYTHONPATH=scripts/judge
uv run python scripts/judge/build_units.py $SRC --keys $R/keys/$B.keys --out $R/$B --variant plain
uv run inspect eval src/earh/judge/task.py@judge -T units=$R/$B/judge_units.jsonl \
  --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections ${CONN:-50} \
  --log-dir $R/$B/logs --display plain > $R/$B/run.out 2>&1 || { tail -20 $R/$B/run.out; exit 1; }
uv run python scripts/judge/assemble.py $R/$B
grep "tokens \[" $R/$B/run.out | tail -1
