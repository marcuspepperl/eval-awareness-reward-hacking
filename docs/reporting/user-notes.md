## Goals

### Current Work

- Conditional logit model
- Robustness checks
- Includes both
    - Strict EA
    - Safety vs. Non-Safety

### Grader

- Of attempts that consider cheating, is there a link between amount of grader reasoning before considering cheating and propensity to cheat?
- How does the order of events affect cheating propensity

- B => C
- B => E => C

## Model

What we want is to determine if model was more likely to cheat when EA is present. We use attempt as the level of granularity instead of transcript becuase cot is only present per attempt.

The obvious confounds:
1. Whether a model has tried cheating previously
2. The attempt number (may become more desparate as time goes on)

To avoid this we use discrete time hazard model:
- Exclude attempts after a cheat try
- Goal: At any given attempt number, when model reasoning about EA, it is N times more likely to attempt cheat
