---
type: type
updated: 2026-12-20
---

# Decision

A decision note records one decision of the user: what was decided, why, what was weighed against it, and where it was decided. A decision lives in the base it is about. A user's journal is a view over the decision notes of all the user's bases, not a base of its own.

## When a decision is worth a note

When it could later be reversed, and someone would then want to know why it was taken. Wording, file names and the order of words in a text are not decisions.

## The sections

A decision note carries four sections, and each must be there: `Decision`, `Reason`, `Options rejected` and `Source`. "None considered." is an answer; a missing section is not. A retriever that finds the decision must also find why, and what was weighed against it.

The front matter: `type: decision`, `status: accepted` (or closed, with a `## Closed by` section that links to what closed it: `superseded` when a later decision replaced it, `resolved` when it was a single piece of work that is done), `updated`, and `source`, the session it came from.

## The declaration

A base that keeps decisions declares the type, and what a decision must carry, with this fragment of its `base.yaml`. The starter base already holds it.

```yaml
types:
  - id: decision
    label: Decisions
required:
  - when: {type: decision}
    section: Decision
    id: decision
  - when: {type: decision}
    section: Reason
    id: reason
  - when: {type: decision}
    section: Options rejected
    id: options-rejected
  - when: {type: decision}
    section: Source
    id: source
  - when: {status: [superseded, resolved]}
    section: Closed by
    id: closed-by
    backlink: true
```

Each section carries an `id` beside its heading. The id is the section's machine name; the heading is in the base's language, so a base in another language writes its own headings (`Причина` for `reason`) and keeps the ids. sodan finds a section by its id and writes the base's heading. A base that declares no ids is read by the English headings above.
