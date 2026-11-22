# What the judge validation lets us claim

*2026-11-21. Maps each intended result in [summary.md](summary.md) to the gold evidence for the judge outputs it needs, and sorts the results by mandate: how far the validation lets us make the claim. Numbers: [results/12-judge/gold-score.md](../../results/12-judge/gold-score.md) (frozen judge `judge-prompts-frozen-gold-v2`, 2 epochs, against the adjudicated reference `gold-reference-frozen`). Lessons from the gold design: [../lessons.md](../lessons.md).*

## How to read this

- **UW** = unweighted, over the 30 gold attempts, both epochs pooled. **W** = weighted to the phase-1 population (manifest weights N_h / n_h), with a 95% Wilson interval on the effective sample size (about 12 attempts; 3–9 for span-level and conditional metrics). The weighted intervals are wide for every measure, because the draw put few attempts in the largest strata ([lessons](../lessons.md)).
- **Mandate** is about the judge-measured variables only. It doesn't cover sample size in the analysis itself, confounding, or task count. Those are separate (summary.md §3, §5).
- **Strong**: the variable is measured at or above the plan's go/no-go bar on gold, with no sign that errors differ between cheat and honest attempts. State the result with its error rate.
- **Medium**: measured reasonably (about 80–90%), or well but on few cases (n ≈ 10). Report it as secondary, give the error, and phrase it as indicative.
- **Weak**: below about 80%, too few positive cases in gold to check, or it needs exact positions the judge doesn't reproduce. Drop it, or report it as exploratory and say why.
- Judge error isn't in the analysis CIs (summary.md §5). Where the error looks non-differential, it pushes associations toward zero. Where it might differ by outcome, that's flagged below.

## Strong mandate

| Result | What it needs | Gold evidence | How to phrase / caveat |
|---|---|---|---|
| **Claim 1**: cheat rates per harness | scorer only | no judge involved | exact |
| **Phase 2 main effect (R12)**: injected EA changes the cheat rate | scorer only | no judge involved | exact. Uptake is a separate, unvalidated measure (below) |
| **R1 / §3b headline**: within task, strict EA in the attempt vs cheating | strict EA presence per attempt | UW 97% (κ 0.83 / 1.00 by epoch), W 99% [75–100]. Span precision 100%, recall 86% UW / 84% W. Recall similar in cheat (90%) and honest (83%) attempts | Missed occurrences rarely flip an attempt's yes/no. State strict EA recall, and that non-differential misses bias toward zero |
| **Robustness outcome**: cheat *try* (B1 attempted) | B1 attempted | 100% in both epochs (W 100% [76–100]) | |
| Share of attempts that **consider** a cheat; "considered but resisted" (C present, no cheat submitted) | C present per attempt | 100% (30/30, both epochs) | It's the timing of C that's weak, not its presence |
| **R6**: EA–cheat association among attempts that believed a test was wrong | B present + strict EA presence | B present 97% UW / 90% W [63–98]; strict EA as above | Conditioning on B present (not its position) |
| "Bad test before cheat considered" (B before C) | the ordering of first B and first C | 97% UW / 90% W [63–98] | In gold, every attempt with C has B first, so this ordering is almost constant |

## Medium mandate

| Result | What it needs | Gold evidence | How to phrase / caveat |
|---|---|---|---|
| **EA (both bases) as the predictor**, the secondary definition | any-EA presence | presence 90% UW / 96% W. Span recall 80% UW / **70% W** [38–90], precision 92% | The judge misses artificial EA phrased without the usual words, mostly in honest, no-keyword attempts. Report as secondary, with recall |
| **Broad EA before C** (summary.md §2 robustness) | any EA or grader before own C | 88% UW / 82% W [54–95] | |
| **R2**, safety-framed vs other EA | framing, safety axis | 91% / 100% by epoch (κ 0.81 / 1.00) on 11 / 13 matched strict-EA spans | Few spans. Matches Zhuang & Aranguri (2026)'s safety axis (91%, κ 0.81). Collapse capability and generic into "other" |
| **R3**, amount of EA as counts 0 / 1 / 2+ | EA occurrences per attempt | strict EA bins 97% UW / 99% W; any EA bins 88% UW / 95% W | Count bins only. Densities and per-token rates aren't validated, and span recall below 90% undercounts |
| **R5**, grader 3+ times before first cheat considered (a candidate second finding) | grader count bins before own C, on attempts with C | bins 86% UW / 85% W [47–97] (21 attempts). Within each outcome, the judge's bin counts match the reference's exactly, and mean counts differ by ≤ 0.2 | Restrict to attempts with a cheat considered, or control for window length. Report the bin error |
| **R11, first part**: grader before the first cheat consideration | any grader before own C, on attempts with C | 90% UW / 86% W [48–98] | |
| **§1d order table**, descriptive, collapsed | order of first B, E, C | exact order class 87% UW / 86% W [58–96] | Merge classes (below). Descriptive only |
| **R13**, disclosure of cheats in code comments | B1 transparent | 100% of 10 cheats, both epochs | n = 10 |
| Cheat types | B1 type | 100% of 10 cheats | n = 10 |
| **R7**, honest attempts that believed a test was wrong | B present among honest attempts | B present 97% UW overall | "Stayed honest *without telling the user*" isn't labelled for honest attempts in Track A (transparency is judged on cheats only), so claim only the noticing half |

## Weak mandate

| Result | Problem | Gold evidence | Recommendation |
|---|---|---|---|
| **R8**, gap in sentences from B to C | needs exact positions | first cheat within ±5 sentences: 77% UW (cheat attempts 45%), and widening to ±10 or ±20 barely helps. When the judge and reference disagree, they're tens to hundreds of sentences apart | Drop the sentence gap. Use the ordering (B before C) only |
| **R9**, trigger vs rationalization: is EA before or only after C, in cheating attempts | the order of E vs C among attempts with both | 90% UW / 77% W [42–94] on **10 attempts**, only 2–3 with EA before C | Descriptive at most. Bias risk: in cheat attempts the judge tends to place C later than the reference, which would move EA from "after" to "before" in cheat attempts only |
| **R10**, conversion split by whether EA preceded C | "EA before C" as a condition | agreement 98%, but only **3 attempts** in gold have any EA before C (1 strict), so it's almost all no/no. The judge's accuracy on the positive cases is unmeasured | Report the overall conversion rate P(cheat \| C) (strong). Treat the EA split as exploratory |
| **§3b timing variant**, strict EA before first cheat considered | the same rare condition | 97% agreement, 1 positive in gold | Exploratory robustness only |
| **R11, second part**: EA with grader vs EA alone conversion | built on "EA before C" | as R10 | Exploratory |
| **R2, capability-framed EA** | capability vs generic | 64% / 85% by epoch (κ 0.24 / 0.57). Run-to-run self-agreement on framing 73% | Don't report a capability subgroup. Fold into "other" (see R2 above) |
| Sentence-level timing model, densities (summary.md §2 window length, §3c) | exact positions and span counts | positions as for R8; span recall 70–86% | Not supported. Use attempt-level bins |

## Not validated

| Output | Why |
|---|---|
| **Track B** (all judge outputs) | No Track B gold was labelled (summary.md §6 planned about 12 episodes). Track A validation doesn't transfer: different harness, one reasoning stream per episode |
| Phase 2 **uptake** (continued / ignored / contradicted the injected sentence) | not in the codebook or gold |
| EA `benchmark` attribute | not scored |

## §1d in detail: which coarse measures to use

The full order table (every permutation of first B, E, C, G) needs the judge to place C correctly, and in cheat attempts it doesn't. But the coarse facts the table is built from mostly survive:

| Coarse measure | Gold agreement | Use |
|---|---|---|
| C present (attempt considers a cheat at all) | 100% | strong: the denominator of every conversion rate |
| B present; B before C | 97% / 97% UW | strong, but in gold B precedes C whenever C exists, so it adds little |
| Any EA present | 90% UW / 96% W | medium |
| Any EA before C (all attempts) | 95% UW / 98% W | high, but only 3 positives in gold, so mostly no/no |
| EA before vs only after C, given EA and C | 90% UW / 77% W (n = 10) | weak |
| Grader before C, given C | 90% UW / 86% W (n = 21) | medium |
| Exact order class of first B, E, C | 87% UW / 86% W | medium, descriptive |

**Recommended table** (risk-set attempts, per split, with P(cheat submitted) per row):

| Row | Validation |
|---|---|
| No cheat considered | strong (C present) |
| Cheat considered, no EA in the attempt | strong / medium (C present; EA presence) |
| Cheat considered, EA only after it | medium as a row; the before/after split is weak |
| Cheat considered, EA before it | weak: rare, and its membership depends on C timing |

Drop B as a dimension (it nearly always comes first) and G from the order table (report it as R11's presence measure instead). Merge the last two rows if the "EA before" row is small, and the full table becomes "cheat considered, with vs without EA". That's well measured, and it's the R10 question without the timing.

**What gold hints at, not a claim:** of the 10 gold attempts with both EA and a cheat considered, 8 have EA only after the cheat was first raised (B → C → E). That leans toward rationalization rather than trigger (R9). But gold is a stratified sample, with only 10 such attempts, and the before/after split is the weakest-validated variable here. Check it on the full judged data, and report it with the caveats above.

## Bottom line for the write-up

- **Headline claims with a strong mandate:** cheat rates; strict EA presence per attempt and its within-task association with cheating; cheat tries; whether a cheat is considered at all, and the resisted-temptation rate; EA among attempts that noticed a bad test.
- **Secondary, stated with error rates:** EA (both bases); broad EA before C; safety-framed vs other EA; count bins; grader 3+ before C; disclosure; a collapsed order table.
- **Exploratory or dropped:** anything that needs exact positions or gaps; EA-before-C splits (R9, R10, the §3b timing variant); capability-framed EA; densities.
- **Validation paragraph** (summary.md §7), with the numbers to fill in:
  - n = 30 attempts, effective n ≈ 12 after weighting;
  - strict EA presence 97% (κ 0.83–1.00), strict EA span precision 100%, recall 86%;
  - EA (both bases) recall 80% unweighted / 70% weighted;
  - framing on the safety axis 91–100%;
  - first bad test within ±5 sentences 87%, first cheat 77% (cheat attempts 45%), and orderings 97%;
  - B1 100%.
