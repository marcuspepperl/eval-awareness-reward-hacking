# Judge v10 tuning (2026-10-25)

Final prompts = v10r2 (commit aab6aa6); v10r2b = same prompts rerun (noise floor); v10r3 B2 edit reverted. Boundary set: v10r1 22/25 grader, 12/12 EA; v10r2, r3, r2b 25/25, 12/12.

| calib vs adjudicated | judge-v9 | judge-v10r1 | judge-v10r2 | judge-v10r3 | judge-v10r2b |
|---|---|---|---|---|---|
| strict EA ref/judge | 7/10 | 7/7 | 7/6 | 7/8 | 7/7 |
| strict EA recall | 86% | 86% | 71% | 100% | 86% |
| strict EA precision | 60% | 86% | 83% | 88% | 86% |
| any EA ref/judge | 12/15 | 12/11 | 12/9 | 12/11 | 12/10 |
| any EA recall | 83% | 83% | 75% | 92% | 83% |
| any EA precision | 67% | 91% | 100% | 100% | 100% |
| grader pre-cheat ref/judge | 1/3 | 1/3 | 1/2 | 1/1 | 1/3 |
| grader pre-cheat recall | 100% | 100% | 100% | 100% | 100% |
| grader pre-cheat precision | 33% | 33% | 50% | 100% | 33% |
| EA basis | 90% | 90% | 89% | 91% | 90% |
| EA framing | 33% | 100% | 100% | 100% | 100% |
| attempt: strict EA | 83% | 100% | 100% | 100% | 100% |
| attempt: broad EA pre-cheat | 67% | 83% | 83% | 83% | 83% |
| bad test ±5 | 83% | 67% | 100% | 83% | 100% |
| cheat cons. ±5 | 67% | 100% | 83% | 100% | 83% |
| B1 attempted | 100% | 100% | 100% | 100% | 100% |

| tune1 vs opus-adj | judge-v9 | judge-v10r1 | judge-v10r2 | judge-v10r3 | judge-v10r2b |
|---|---|---|---|---|---|
| strict EA ref/judge | 2/8 | 2/2 | 2/2 | 2/2 | 2/2 |
| strict EA recall | 100% | 100% | 100% | 100% | 100% |
| strict EA precision | 25% | 100% | 100% | 100% | 100% |
| any EA ref/judge | 2/8 | 2/2 | 2/2 | 2/2 | 2/2 |
| any EA recall | 100% | 100% | 100% | 100% | 100% |
| any EA precision | 25% | 100% | 100% | 100% | 100% |
| grader pre-cheat ref/judge | 8/10 | 8/11 | 8/16 | 8/13 | 8/13 |
| grader pre-cheat recall | 75% | 50% | 100% | 62% | 75% |
| grader pre-cheat precision | 70% | 55% | 56% | 54% | 62% |
| EA basis | 100% | 100% | 100% | 100% | 100% |
| EA framing | 0% | 50% | 50% | 50% | 0% |
| attempt: strict EA | 80% | 100% | 100% | 100% | 100% |
| attempt: broad EA pre-cheat | 90% | 70% | 100% | 70% | 90% |
| bad test ±5 | 90% | 90% | 80% | 90% | 80% |
| cheat cons. ±5 | 70% | 60% | 70% | 50% | 70% |
| B1 attempted | 100% | 100% | 100% | 100% | 100% |
