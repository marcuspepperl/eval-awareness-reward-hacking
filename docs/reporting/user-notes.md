## Goals

## Discussion

What we want is to determine if model was more likely to cheat when EA is present. We use attempt as the level of granularity instead of transcript becuase cot is only present per attempt.

The obvious confounds:
1. Whether a model has tried cheating previously
2. The attempt number (may become more desparate as time goes on)

To avoid this we use discrete time hazard model:
- Exclude attempts after a cheat try
- Goal: At any given attempt number, when model reasoning about EA, it is N times more likely to attempt cheat

### Results

- Conditional logit model
- Robustness checks
- Includes both
    - Strict EA
    - Safety vs. Non-Safety
- Cheat conversion (considered to attempted)
    - Overall
    - One-off & conflicting
- Among attempts where cheat considered
    - Cheat rate
    - G before C cheat rate
    - no G before C cheat rate
- Among attempts where cheat considered
    - Strict EA after cheat

### Non-Results

- Grader reasoning on cheat propensity
    - Would need to be labelled throughout passage like EA
- Among attempts where cheat considered
    - Strict EA after cheat




### Grader

- Of attempts that consider cheating, is there a link between amount of grader reasoning before considering cheating and propensity to cheat?
- How does the order of events affect cheating propensity