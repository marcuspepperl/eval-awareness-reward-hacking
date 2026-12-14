#!/usr/bin/env bash
# Regression check before freezing the judge for the gold set: plain round on calib + batches 1-4 + boundary,
# the first-cheat set, and batch 5 (a sanity check only; the fixes came from it). Needs tag judge-prompts-tune-r32.
#   scripts/judge/run_freeze_check.sh
set -euo pipefail
git diff --quiet judge-prompts-tune-r32 -- src/earh/judge/prompts src/earh/judge/units.py src/earh/judge/parse.py || { echo "prompts differ from judge-prompts-tune-r32"; exit 1; }
export PYTHONPATH=scripts/judge
judge() {  # $1 = unit dir
  uv run inspect eval src/earh/judge/task.py@judge -T units=$1/judge_units.jsonl \
    --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
    --log-dir $1/logs --display plain > $1/run.out 2>&1 || { tail -20 $1/run.out; exit 1; }
  uv run python scripts/judge/assemble.py $1
}
cheat() {
  C=$(pwd)/logs/12-judge/cheat5/plain
  uv run python scripts/judge/cheat_set.py build --out $C --variant plain
  judge $C
  uv run python scripts/judge/cheat_set.py score $C > $C/score.txt
}
batch5() {
  R=$(pwd)/logs/12-judge/v10r32/tune5
  uv run python scripts/judge/build_units.py logs/03-pilot/v4flash/promptB-5att --keys logs/12-judge/tune/batch5.keys --out $R --variant plain
  judge $R
  uv run python scripts/judge/export_judge_labels.py --set tune5 --name judge-v10r32 --judge $R/logs
}
scripts/judge/run_round.sh v10r32 plain > logs/12-judge/v10r32.out 2>&1 & P1=$!
cheat & P2=$!
wait $P2
batch5
wait $P1
echo finished
