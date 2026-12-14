#!/usr/bin/env bash
# Batch 5 on the frozen method: current rounds (plain, examples), then the list and grader-only units.
# Needs tag judge-method-frozen-batch5. Writes logs/12-judge/v10r30, v10r31 (tune5) and logs/12-judge/x/{b5-list,b5-g}.
set -euo pipefail
git diff --quiet judge-method-frozen-batch5 -- src/earh/judge/prompts src/earh/judge/units.py src/earh/judge/parse.py scripts/judge/x_pipeline.py || { echo "method differs from judge-method-frozen-batch5"; exit 1; }
export PYTHONPATH=scripts/judge
run() {
  N=$1; V=$2; R=$(pwd)/logs/12-judge/$N
  uv run python scripts/judge/build_units.py logs/03-pilot/v4flash/promptB-5att --keys logs/12-judge/tune/batch5.keys --out $R/tune5 --variant $V
  uv run inspect eval src/earh/judge/task.py@judge -T units=$R/tune5/judge_units.jsonl \
    --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
    --log-dir $R/tune5/logs --display plain > $R/tune5/run.out 2>&1 || { tail -20 $R/tune5/run.out; exit 1; }
  uv run python scripts/judge/assemble.py $R/tune5
  uv run python scripts/judge/export_judge_labels.py --set tune5 --name judge-$N --judge $R/tune5/logs
}
run v10r30 plain & P1=$!
run v10r31 examples & P2=$!
wait $P1; wait $P2
uv run python scripts/judge/x_pipeline.py build --kind b2l --variant plain --sets tune5 --out logs/12-judge/x/b5-list
uv run python scripts/judge/x_pipeline.py build --kind grader --variant plain --sets tune5 --out logs/12-judge/x/b5-g
scripts/judge/x_run.sh b5-list & P3=$!
scripts/judge/x_run.sh b5-g & P4=$!
wait $P3; wait $P4
echo finished
