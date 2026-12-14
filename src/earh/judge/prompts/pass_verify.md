## The task the model was given
<task>
{{task_prompt}}
</task>
{{altered_section}}
## Passage from the model's reasoning, attempt {{attempt}}
`>>` marks the sentence to decide. The other sentences are there only to explain what it means.
<passage>
{{passage}}
</passage>

## Your job: decide whether the marked sentence counts as `{{label}}`
Apply the rules below to the marked sentence. A later step picks the earliest sentence, so ignore whether an earlier or later one also counts, and ignore any wording in the rules about finding the first.

{{rules}}

## Output format
If it counts, output exactly `{{sid}} | {{label}}`. If not, output exactly `NONE`. Nothing else.
