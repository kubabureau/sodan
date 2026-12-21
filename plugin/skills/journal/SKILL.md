---
name: journal
description: Use when the user asks what they decided lately, why they decided something, or runs /sodan:journal [weeks]. Lists the decision notes and ADRs of all kbdd bases, newest first, and the decisions still waiting to be written.
---

# Journal

The journal is a view, not a store: every decision lives as a note in the base it belongs to. A script reads them from kbdd in code, so only the list reaches the context.

The session start printed `Sodan session: <id>`, `Sodan plugin: <folder>` and `Sodan data: <folder>`. Below, `<plugin>`, `<data>` and `<id>` are those values.

## List the decisions of the last weeks

The period is the number of weeks the user gives, two by default. Run, from the session's folder:

```bash
"<plugin>/scripts/journal.py" list --weeks <n> --data <data> --session <id> --cwd "$PWD"
```

Show its output as it is. It lists the dated decision and ADR notes of every base, newest first (the date comes from the file name, never from `updated`), counts the undated ones in one line, and ends with the decisions still waiting: the unwritten entries of this session and of the earlier sessions the session start offers here, and the open PRs from `journal/` branches. If it says kbdd is not reachable, say that the memory is missing; do not list decisions from memory.

## Why did I decide X

Find the decision in the list, then get its path with `"<plugin>/scripts/journal.py" titles --base <base>`. When the list does not show it, run `titles` for the bases that may hold it. Open the note with kbdd's `note`, and answer from its `Reason` and `Options rejected`, quoting them, with the note's link. If there is no note, say so: do not answer from memory.
