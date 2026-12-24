---
type: rule
updated: 2026-12-19
---

# The managed block of the global CLAUDE.md

Setup writes the block below into the user's `~/.claude/CLAUDE.md`, between the lines `<!-- advisor:begin -->` and `<!-- advisor:end -->`. An update of sodan rewrites only the lines between the markers. Every line outside them belongs to the user, and no update touches it.

The block exists because a plain Claude session runs no hooks: without it, a session that never calls a sodan skill would not know the rules.

## The block

```markdown
## sodan

sodan, a personal advisor, is installed. Its rules are in the kbdd base `sodan`, which is read-only.

- At the start of a session, read `rules/session.md` in the base `sodan` through kbdd, and follow it for the whole session.
- Before you advise on a plan, a process or a decision, search the user's bases through kbdd and name the notes you found.
- When the user says yes to a decision, record it as the session rules say.
- Write a note in the language its base declares. Reply in the user's language.
```

## What does not go into the block

The user's own rules stay outside the markers. Setup never moves a user's line into the block, and never removes one; when a user's line says the same as the block, setup shows it to the user, who decides.
