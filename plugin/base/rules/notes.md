---
type: rule
updated: 2026-12-19
---

# Notes fit for retrieval

An agent finds a note by search and often reads one section of it, not the whole note. These rules make each section useful on its own. They hold in every base of the user that Sodan writes to.

## One note, one subject

A note is about one thing: one decision, one fact about the user, one project. When a second subject appears, it gets its own note and a link.

## Each section stands alone

Each `##` section can be read without the sections around it. It names its subject instead of "this" or "it", and repeats a short fact rather than pointing up the page.

## Dates are absolute

Write "2026-12-19", never "today", "last week" or "recently". A note is read months after it is written.

## The front matter

Each note starts with front matter: `type` (one of the types the base declares), `status` when the type has one, and `updated`, the date of the last change of meaning.

## A closed note says what closed it

A note that is replaced is not deleted while other notes cite it. It gets `status: superseded`, and a `## Closed by` section that links to the note that replaced it. That note links back.

## The language of the base

A note is written in the language its base declares in `language:`. A user's own record is stored in the language the user approved it in; Sodan's own rules are in English. The agent translates in its replies, and never writes a translation back into a note.

## The user's words

When a note records what the user said or decided, it keeps a short quote of the user's own words, in the `Source` section of a decision or beside the body. The quote is what the user approved; the body must agree with it.
