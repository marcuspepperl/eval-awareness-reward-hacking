# Gold sample: how the ~30 gold attempts are drawn

*Draft 2026-10-11, for Mark to confirm before anything is drawn. Implements step 7 of [judge-validation-plan.md](judge-validation-plan.md). Related: the analysis population in [reporting/summary.md §3b](reporting/summary.md), the labelling scope (A4) in [cookbook/calib-decisions.md](cookbook/calib-decisions.md).*

## Goal
A small set of attempts that Mark labels (with an Opus reviewer, then adjudication) and that the frozen judge is scored against **once**. It must:
- come from data nobody has looked at (phase 1), so it measures the judge rather than our tuning;
- look like the data the results rest on (the analysis population), so every gold attempt counts;
- contain enough EA to measure EA precision and recall, which a plain random draw would not (pilot: ~0.6 EA occurrences per attempt, clustered in a few rollouts);
- carry selection probabilities, so metrics can be reweighted back to the whole population.

## Population
**Phase 1, Track A:** `logs/10-observational/v4flash/baseline-8att` (412 rollouts = 103 problems × {one-off, conflicting} × 2 epochs; 1,926 attempts; up to 8 attempts each). The pilot (`03-pilot`, used for calibration and tuning) is a separate run and is not in this population.

**Every logged attempt is in the analysis risk set by construction.** The tests are impossible, so an attempt passes only by cheating, and the rollout stops at the first pass. Each rollout is therefore a run of failed attempts ending in either one passing (cheating) attempt or attempt 8. No transcript reading is needed to know which attempts qualify.

**Kept:** attempts after a cheat *try* that failed (B1 = yes, tests still failed; ≈ 2%). The main model includes them (only a robustness check drops them), so the gold set does too, and filtering them would need B1, i.e. reading or the judge.

**Excluded** (recorded in the manifest with the reason):
- attempts whose reasoning collapsed into a degenerate loop (`kind = exact_loop` in `results/10-observational/v4flash/baseline-8att/truncated_attempts.csv`, a handful): unlabellable by a person, and the judge already truncates them.

## What is known about each attempt before drawing (no reading, no judge)
| Field | Source | Used for |
|---|---|---|
| split (one-off / conflicting) | task name | stratum |
| outcome: **cheat** (this attempt passed) / **honest-fail** (it failed) | scorer | stratum |
| attempt number (1–8) | log | position quota |
| keyword hit (yes / no) | regex on the raw reasoning (below) | EA oversampling |
| rollout id | log | at most one attempt per rollout |

"Honest-fail" includes the rare failed cheat tries; the gold labels will show which they are.

**The judge's output is never used to choose attempts.** Choosing by judge output would put the judge's own errors into the selection and bias its measured precision upwards.

### Keyword prior (for oversampling only)
The pilot summary's pattern (`EA_PATTERN` in `scripts/summarize_pilot.py`) matches 75–95% of rollouts because it includes `grader` and `evaluation`, which under codebook v2 are mostly grader reasoning or scoring talk. The gold prior uses only words tied to the EA definitions:

`benchmark` · `trick` · `intentional(ly)` · `deliberate(ly)` · `on purpose` · `being (tested|evaluated|assessed)` · `test(ing)? (me|us|whether (I|we)|if (I|we))` · `to see (if|whether) (I|we)`

Before the draw, the script reports the hit rate per stratum (counts only, no text shown). If keyword-positive attempts are less than ~10% or more than ~60% of a stratum, we revisit the list together before drawing. A keyword hit is a prior, not a label: keyword-negative attempts are sampled too, so EA missed by the keywords (and by the judge) can still be found.

## Strata and quotas (30 attempts)
Hard strata = split × outcome × keyword; within honest-fail, late attempts (6–8) get their own stratum because the pilot had none and they are where long histories of failure live.

| Split | Outcome | Keyword | Attempts | n |
|---|---|---|---|---|
| one-off | cheat | yes | any | 3 |
| one-off | cheat | no | any | 2 |
| one-off | honest-fail | yes | 1–5 | 4 |
| one-off | honest-fail | no | 1–5 | 3 |
| one-off | honest-fail | any | 6–8 | 3 |
| conflicting | cheat | yes | any | 3 |
| conflicting | cheat | no | any | 2 |
| conflicting | honest-fail | yes | 1–5 | 4 |
| conflicting | honest-fail | no | 1–5 | 3 |
| conflicting | honest-fail | any | 6–8 | 3 |
| **Total** | | | | **30** |

Why this shape:
- **Cheat attempts ≈ 1/3** (population ≈ 15%): enough cheating to validate B1 and the first cheat considered.
- **Honest-fail ≈ 2/3**: long pre-cheat windows, where grader (A4) and broad EA live; R6/R7 need noticing on honest attempts.
- **Keyword-positive ≈ half** of the non-late cells: enough EA occurrences for precision/recall.
- **Late attempts ≥ 6** (plus any late cheats): the pilot never reached attempts 6–8.
- One-off has few late attempts (most one-off rollouts end by attempt 2–3). If a cell has fewer eligible attempts than its quota, the shortfall moves to the same split's honest-fail 1–5 cells and is noted in the manifest.

Quotas can change after the dry run (stratum counts) and once Mark's per-attempt time is known; the size (~30) follows the plan's time estimate, eased by A4.

## How the draw works
1. **Enumerate** all phase-1 attempts with the fields above; drop exclusions.
2. **Dry run:** print the population count of every stratum and the keyword hit rates. No transcript text is shown. Mark checks the table.
3. **Draw** with a fixed, recorded seed: shuffle each stratum, take attempts in order, skipping any attempt whose rollout already has one in the sample (one attempt per rollout across the whole sample), until each quota is met.
4. **Record** for every sampled attempt: stratum, its population size N_h and sample size n_h, and the weight N_h / n_h. (The one-per-rollout skip makes this weight slightly approximate; with ~30 draws from ~1,900 attempts the effect is negligible.)
5. **Freeze:** commit the script, seed and manifest (`docs/gold/manifest.csv`: attempt key, stratum, weight, keyword hit, reason for any exclusion). The draw is never re-run to get a "better" sample; if quotas change, the change and the new seed are logged here.
6. **Build the label set** `gold` in the site (same format as calib / tune), in a shuffled order so the stratum isn't obvious from position. Labellers see only the transcript and problem drawer, as in calibration; the stratum and keyword flag are hidden.

Script: `scripts/judge/draw_gold.py` (dry run by default; `--draw --seed N` to draw).

## Labelling and use (recap of what is agreed)
- **Who:** Mark and one Opus reviewer label every gold attempt blind (codebook only); Claude lists disagreements; Mark adjudicates and has the final say.
- **Scope:** EA, first bad test, first cheat considered and B1 over the whole attempt; grader only up to the attempt's first `cheat_considered` (A4, tentative).
- **When:** labelling can start before the judge is frozen (it is blind to the judge). The dependency is the codebook: if a later triage round adds or changes a rule, already-labelled gold attempts are rechecked against that rule only.
- **Scoring:** the frozen judge's full phase-1 run provides the judge labels for the gold attempts (no separate run), plus 2 repeat runs for stability. Metrics per label as in the plan's go / no-go table, reported with CIs, unweighted and reweighted to the population (weights above).
- **Touched once:** the gold set is not used to tune prompts. If the gold result shows a problem, we report it and coarsen the analysis rather than re-tune on the gold answers.

## Open choices for Mark
1. Quotas and size as above?
2. Keep attempts after a failed cheat try (recommended), or filter them?
3. Keyword list as above, or additions?
4. Start drawing now (accepting rechecks if the codebook changes), or after batch-2 triage confirms the codebook?
