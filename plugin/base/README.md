# sodan

sodan is a personal advisor that runs in Claude Code. It keeps a journal of the user's decisions in the user's own kbdd bases, and it reads those bases before it advises. This base holds the rules and types that sodan brings to every user. It is read-only: an update of sodan replaces it whole.

## Rules

- [Session rules](rules/session.md): what the main session does from the first message: read the bases before it advises, record each decision at the user's "yes", record a day that must not be missed, bring up the questions of Claude, suggest a panel when it fits.
- [Notes fit for retrieval](rules/notes.md): how a note in any of the user's bases is written, so that an agent finds it and understands it alone.
- [The managed block of the global CLAUDE.md](rules/global-claude-md.md): the text setup writes between two markers in the user's `~/.claude/CLAUDE.md`.

## Types

- [Decision](types/decision.md): one decision of the user, with its reason and the options rejected.
- [Deadline](types/deadline.md): one day that must not be missed, with what to do about it.

## The user's own bases

The user's record lives in the user's bases, never here. Setup creates the first one, a starter base named `me` by default, which declares this base as its neighbour `sodan`, so a note there can link to a rule here.
