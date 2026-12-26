---
type: type
updated: 2026-12-26
---

# Deadline

A deadline note records one day that must not be missed: a key or a certificate that expires, a domain, a subscription, a promise, a document. The session start tells it early enough to act, in whatever folder the session begins. A deadline lives in the base it is about.

## The front matter

- `type`: `deadline`. Without it the note gets the default type of its base, and its day is not looked at.
- `due`: the day, written as `2027-03-04`.
- `warn_days`: how many days before that day to begin. Left out, it is 30.
- `quiet_until`: a day before which the user wants no word. Left out as a rule.
- `status`: `open`, or `done` when it is dealt with. A `superseded` or `resolved` note is closed too; any other word counts as open.
- `updated`, as in every note.

Its file has a plain name, `tailscale-key.md`, with no day in it, because the day may move.

## How loud it is

Before the warning time it is silent. Then it takes one line at each session start. From seven days on, and when the day is past, the session begins its answer with it, once a day. It falls silent when its status closes it or its day moves, and never by itself. `quiet_until` holds however near the day is.

## The sections

A deadline note carries three sections: `What happens`, what breaks on that day; `What to do`, the steps to deal with it; and `How to check`, how to learn the true day from the thing itself, such as a command or a page. Say it in words around the command: a section that holds a command alone counts as empty for `kbdd check`. The hook only prints the note's title and day. A command in the note runs in the session, with the user's usual permissions, and never by itself.

## The declaration

A base that keeps deadlines declares the type with this fragment of its `base.yaml`, and names their folder under `knowledge:`. The starter base already holds it.

```yaml
types:
  - id: deadline
    label: Deadlines
required:
  - when: {type: deadline}
    section: What happens
    id: what-happens
  - when: {type: deadline}
    section: What to do
    id: what-to-do
  - when: {type: deadline}
    section: How to check
    id: how-to-check
```

As with a [decision](decision.md), the id is the section's machine name, and the heading is in the base's language.
