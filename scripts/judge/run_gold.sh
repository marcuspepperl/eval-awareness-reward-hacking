#!/usr/bin/env bash
# One frozen-judge epoch on the gold set (plain prompts, exactly as tag judge-prompts-frozen-gold; segmenter with a54c3c6).
#   scripts/judge/run_gold.sh <name>      e.g. scripts/judge/run_gold.sh gold-r1
# Writes logs/12-judge/<name>/gold; label source judge-<name> for set gold.
set -euo pipefail
N=$1; R=$(pwd)/logs/12-judge/$N
git rev-parse -q --verify gold-reference-frozen >/dev/null || { echo "tag gold-reference-frozen missing"; exit 1; }
git diff --quiet judge-prompts-frozen-gold -- src/earh/judge/prompts src/earh/judge/units.py src/earh/judge/parse.py src/earh/judge/task.py src/earh/judge/extract.py || { echo "judge differs from judge-prompts-frozen-gold"; exit 1; }
git merge-base --is-ancestor a54c3c6 HEAD || { echo "segmenter lacks a54c3c6"; exit 1; }
mkdir -p $R/gold
uv run python -c "import json; d=json.load(open('logs/12-judge/labelsets/gold/data.json')); print('\n'.join(a['key'] for i in d['items'] for a in i['attempts']))" > $R/gold/gold.keys
SRC=$(uv run python -c "import json; print(json.load(open('logs/12-judge/labelsets/gold/data.json'))['source'])")
export PYTHONPATH=scripts/judge
uv run python scripts/judge/build_units.py "$SRC" --keys $R/gold/gold.keys --out $R/gold --variant plain
uv run python scripts/judge/check_gold_ids.py $R/gold
[ "${DRY:-0}" = 1 ] && { echo "dry run: units built and checked"; exit 0; }
uv run inspect eval src/earh/judge/task.py@judge -T units=$R/gold/judge_units.jsonl \
  --model deepinfra-raw/glm53flash -M reasoning_effort=high --max-connections 10 \
  --log-dir $R/gold/logs --display plain > $R/gold/run.out 2>&1 || { tail -20 $R/gold/run.out; exit 1; }
uv run python scripts/judge/assemble.py $R/gold
uv run python scripts/judge/export_judge_labels.py --set gold --name judge-$N --judge $R/gold/logs
