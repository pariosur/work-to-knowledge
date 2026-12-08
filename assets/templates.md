# Output shapes

Adapt headings to the task; omit empty sections. IDs are stable machine-readable metadata, not personal information. All examples below are schematic, not completed outcomes.

## Journal

```markdown
# Task title
Task ID: stable-task-id
Status: in progress
Topic: optional-topic-key
Summary: optional one line, under 12 words, on what the task does
Why: optional reason the work exists
Next: concrete next action

## Events
- event-id | ISO timestamp | decision/evidence/question/handoff: statement and evidence link
- event-id | ISO timestamp | key decision: the one choice that mattered most ([Concept](../concepts/concept.md))
- event-id | ISO timestamp | learned: a fact about the domain | source link or file:line
- event-id | ISO timestamp | concept: how the task used a concept, when no one decision did ([Concept](../concepts/concept.md))
```

`Topic`, `Summary`, `Why`, `key decision`, `learned` and `concept` are optional. The [learning panel](../references/panel.md) reads them. Use `key decision` at most once per task, and log `learned` only with a source you inspected.

## Debrief

```markdown
# A specific lesson
Episode ID: stable-episode-id
Events: event-id
Journal: [Task](../journals/task.md)

## Context and observed evidence
## Decision and reasoning
## Reusable idea and limits
## Optional next step
```

## Concept

```markdown
# Concept title
Concept ID: stable-concept-id
Aliases: equivalent terms
Learning status: encountered

Plain-language definition.

## Example and limits
## Related work
## Sources
```

## Source companion (read-only original)

```markdown
# Source title
Source ID: stable-source-id
Original: [Original note](relative/path.md)
Locator: verified section/page/timestamp

## Related concepts
- [Concept](../concepts/concept.md): supported relationship and its limits
```

## Generated roadmap entry

```markdown
### Concept toward the learning objective
Status: encountered
Prerequisites: known requirements; unassessed gaps labeled unknown
Why now: connection to observed work
Next exercise: a small observable task
Evidence: none yet
Assessment: not assessed
```

## Practice case (optional, for the panel's daily quiz)

`cases/TASK_ID.json`, written only after a debrief, from what the task observed:

```json
{"task": "stable-task-id", "title": "Up to six words", "clue": "The situation, without the answer.",
 "steps": [
  {"type": "choice", "q": "Question?", "options": ["two to four options"], "answer": 0, "why": "Why that answer holds."},
  {"type": "number", "q": "Guess the value?", "answer": 3, "why": "Where the number came from."},
  {"type": "line", "q": "Which line causes it?", "code": ["three to eight lines"], "answer": 1, "why": "What that line does."}
 ]}
```

Give two or three steps. `answer` is the index of the right option or line, or the number itself. A step may set `hard` to 1, 2 or 3.
