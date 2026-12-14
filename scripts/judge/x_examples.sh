#!/usr/bin/env bash
# Worked-examples experiment (Mark, 2026-11-08): plain vs full examples vs trimmed examples, 2 epochs each, on calib +
# batches 1-4. Each set is judged with examples that leave out its own passages (scripts/judge/x_examples.py).
# Plain: v10r32 (existing) + v10r33. Full: v10r34, v10r35. Trimmed: v10r36, v10r37.
#   scripts/judge/x_examples.sh
set -euo pipefail
export PYTHONPATH=scripts/judge
SETS="calib tune1 tune2 tune3 tune4"
src() { case $1 in calib) echo "logs/03-pilot/v4flash/promptB-5att logs/12-judge/labelsets/calib-keys.txt";;
  tune4) echo "logs/03-pilot/v4flash/promptB-5att logs/12-judge/tune/batch4.keys";;
  *) echo "logs/10-observational/v4flash/baseline-8att logs/12-judge/tune/batch${1#tune}.keys";; esac; }
arm() {  # $1 = round name, $2 = full|trim
  N=$1; R=$(pwd)/logs/12-judge/$N
  for S in $SETS; do
    read LOG KEYS <<< "$(src $S)"
    uv run python scripts/judge/x_examples.py --exclude $S --arm $2 --out $R/$S/heldout-examples > /dev/null
    EARH_EXAMPLES_DIR=$R/$S/heldout-examples uv run python scripts/judge/build_units.py $LOG --keys $KEYS --out $R/$S --variant examples
    uv run inspect eval src/earh/judge/task.py@judge -T units=$R/$S/judge_units.jsonl \
      --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
      --log-dir $R/$S/logs --display plain > $R/$S/run.out 2>&1 || { tail -20 $R/$S/run.out; exit 1; }
    uv run python scripts/judge/assemble.py $R/$S
    uv run python scripts/judge/export_judge_labels.py --set $S --name judge-$N --judge $R/$S/logs
  done
}
scripts/judge/run_round.sh v10r33 plain > logs/12-judge/v10r33.out 2>&1 & P0=$!
arm v10r34 full > logs/12-judge/v10r34.out 2>&1 & P1=$!
arm v10r35 full > logs/12-judge/v10r35.out 2>&1 & P2=$!
arm v10r36 trim > logs/12-judge/v10r36.out 2>&1 & P3=$!
arm v10r37 trim > logs/12-judge/v10r37.out 2>&1 & P4=$!
for P in $P0 $P1 $P2 $P3 $P4; do wait $P; done
echo finished
