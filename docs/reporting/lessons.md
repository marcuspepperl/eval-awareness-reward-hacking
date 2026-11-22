# Lessons

Things we'd do differently, written down when we learned them. Newest first.

## Gold sample design (2026-11-21, after scoring the frozen judge on gold)

**Compute the effective sample size of a stratified draw before labelling.** The gold draw oversampled EA-likely strata (keyword tiers A/B, cheats) so there would be enough EA to measure. That worked for the unweighted numbers, but it left the two honest, no-keyword strata (512 + 323 of 1,682 attempts, half the population) with 2 draws each. Weights ranged from 7 to 256, and Kish's effective n came out at about 12 of 30, so every population-weighted interval is ±13 to ±26 points. A single weight-256 attempt flipping moves a weighted rate by 15 points. The n_eff of the planned allocation could have been computed from the strata counts before anything was labelled, and wasn't.
- **Next time:** report n_eff for the planned allocation alongside the quotas. Use a compromise allocation (e.g. draws ∝ √N_h, with a floor of 4–5 in the largest strata), so both the oversampled EA and the population estimate have usable precision. Decide in advance which matters more: unweighted measurement of rare labels or the weighted population estimate.

**Don't extend a sample after seeing results unless the extension rule was written down first.** Adding draws because the numbers look weak is optional stopping. If an extension might be needed, fix its size, strata and order before scoring.

**Budget held-out checks in occurrences, not attempts.** Batch 5 was 9 held-out attempts but held only 1 EA span and 4 grader spans, so it couldn't show EA recall or framing at all. Development scores (any EA 98/95, framing 95%) came from sets we tuned on, with references that had moved after judge output had been seen. Gold (any EA 92/80, framing 75%) was the first held-out test large enough to show the gap. Next time, set a minimum count of reference spans per label for each held-out check.

**Agreement on a rare binary is not evidence.** "EA before the first cheat considered" agrees 95–98%, but gold has only 3 attempts where the reference says yes (1 for strict EA). The agreement is mostly no/no. Always report the number of positives (or kappa) next to an agreement rate.

**Check the window, not just the label, for "X before C" variables.** "Grader 3+ times before the first cheat" partly measures how long the attempt went without considering a cheat. In gold this didn't drive the 3+ cases (5 of 6 were in attempts that do consider a cheat), but the analysis should still restrict to attempts with a cheat considered or control for window length.

**Freeze the reference and check the judge's input ids before a paid run.** The adjudicated gold reference was tagged before the judge ran. A script also checked that the judge's segmentation matched the gold data on all 30 attempts, which caught the stray-fence attempt's whitespace difference before any money was spent.
