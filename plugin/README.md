# sodan — the plugin

This plugin holds the part of Sodan that lives inside Claude Code: the rules for the main session, the skills (setup, wrap-up, journal, panel, interview), the panel's role files, three hooks, and the declaration of kbdd's MCP server (`.mcp.json`), so every session with Sodan reaches the bases. kbdd itself is installed on its own, by setup.

Requires Claude Code 2.1.271 or later (role files use `omitClaudeMd`).

## Install

```bash
claude plugin marketplace add kubabureau/claude-plugins
claude plugin install sodan@kubabureau
```

These two are the terminal's form. Inside Claude Code the same commands are `/plugin marketplace add kubabureau/claude-plugins` and `/plugin install sodan@kubabureau`.

To work on the plugin from a local clone, start Claude Code with `claude --plugin-dir <clone>/plugin`: that session loads the clone's plugin in place of the installed one, and `/reload-plugins` picks up a change.

## Set up on a new machine

After the plugin is installed, run `/sodan:setup` in Claude Code. Setup runs on macOS and Linux; Windows is not supported. The skill shows what setup would change (git and `python3`, which the user installs when they are missing, a Node fit for kbdd, kbdd at its pinned version, Sodan's base in `~/.sodan/base` connected read-only, the user's own base, by default in `~/Documents/Sodan/me`, or in `~/Sodan/me` when the home has no `Documents` folder, Sodan's lines in `~/.claude/CLAUDE.md`), asks only where and in which language to make the user's base, and changes the machine at the user's "yes". It can run any number of times; after a plugin update it shows what the update changes. Then restart Claude Code and run `/sodan:interview`. The script alone: `scripts/setup.py plan` and `scripts/setup.py apply`.

## How the rules reach the main session

At every session start the `SessionStart` hook prints four lines into the session's context: the Sodan session id, the plugin's folder, the data folder, and the path of the session rules, [base/rules/session.md](base/rules/session.md), which the session is told to read. Then it lists the decisions of the last 7 days of the folder's bases (below). A skill cannot do this alone, because a skill loads only when it is called, and the rule "write each decision at the user's yes" must hold from the first message. Without hooks (a plain chat) the rules are not loaded, and the wrap-up skill still works from the conversation.

## The recent decisions at session start

The session start reads the bases in code, through `scripts/kbdd_client.py`, and prints only the result: the decision and ADR notes of the last 7 days, at most 10 lines, by the rule in `scripts/decision_notes.py` that the journal shares (the date from the file name; superseded notes left out). Dates come newest first; within a day the folder's own base comes first, then the titles A to Z, because kbdd gives no time of day. The bases are the folder's own base, the neighbours it declares, and the bases that declare it a neighbour; a base outside that set never reaches the session, so one project's base reaches another project's session only if one declares the other. A base that declares another project's base as its neighbour does list that project's decisions. The neighbours come from kbdd's `bases` answer (the field `neighbours`, kbdd 0.5.0 or later), not from the file `base.yaml`. When kbdd is missing or does not answer in 5 s, one line says that the bases are out of reach.

The journal skill reads the bases the same way, through `scripts/journal.py`, over every base rather than the folder's. Reading in code rather than by one tool call per step is client-side code mode: the notes that are not needed never enter the context.

## The work log

Wrap-up can draft an entry of a work log, the story that git and the decision notes do not keep. It is off until your own instructions, for example `~/.claude/CLAUDE.md`, name a folder and the subjects it is for:

```markdown
- Work log: `~/notes/log`. Offer an entry at wrap-up when the session worked on the garden app.
```

The `README.md` of that folder says what an entry looks like:

```markdown
One file per day, `YYYY-MM-DD.md`, in English. The lines of an entry:

1. (draft) What I was trying to do.
2. (draft) What happened, with a real number.
3. (draft) What surprised me or went wrong.
4. (mine) What I would tell a friend about it.
```

Sodan drafts the lines marked `draft` from the session and asks whether you want to add your own; a plain "yes" to the draft skips it. If the folder or its lines are missing, wrap-up says so and creates nothing.

## What is here

| Path | What it does |
| --- | --- |
| `base/` | Sodan's system base `sodan`, a kbdd base that setup connects read-only: the session rules (`rules/session.md`: read the bases before you advise; record a decision at "yes"; suggest a panel), the rules for a note fit for retrieval, the source of the managed block of the global `CLAUDE.md`, and the decision type |
| `starter/` | The template of a new user's first base, `me`: the types `about`, `decision` and `index`, with `sodan` as a neighbour; setup makes the user's base from it in the user's language (`scripts/starter_base.py`, the words in `starter/languages/`) |
| `.mcp.json` | Declares kbdd's MCP server (`kbdd mcp`); Claude Code names its tools `mcp__plugin_sodan_kbdd__*` |
| `hooks/` | `SessionStart`, `SessionEnd`, `SubagentStop`; `sodan_state.py`, the state they share; `recent_decisions.py`, the session start's list |
| `scripts/` | `decisions.py` (the session's decision file), `stream.py` (a panel's stream), `journal.py` (the journal's list and one base's decision titles), `kbdd_client.py` (a small MCP client to kbdd), `decision_notes.py` (what counts as a decision note), `sections.py` (a base's section headings by id), `starter_base.py` (makes a starter base in the user's language), `setup.py` with its `setup_*.py` steps (what Sodan needs on the user's computer, shown as a plan and applied at the user's "yes") |
| `skills/` | `setup`, `wrap-up`, `journal`, `panel`, `interview` (the first-day interview that fills the profile of a user's base) |
| `agents/` | the panel's role files |

Every script here uses the standard library only, runs on Python 3.9 or later, and starts itself with the `python3` it finds on the `PATH` (`#!/usr/bin/env python3`). Which Python, and whether through a tool such as uv, is the user's choice.

## What it costs

As `claude --plugin-dir plugin plugin details sodan` counts it: about 800 tokens added to every session (the descriptions of five skills and six role files); the hooks cost no context. That count leaves out the tools of kbdd's MCP server, which the plugin declares: Claude Code learns them only when the server starts. kbdd 0.9.0 answers `tools/list` with 13 tools, whose names, descriptions and input schemas are about 7,000 characters (about 1,750 tokens, at 4 characters to a token). A session carries all of them when Claude Code loads MCP tools at its start, and only their names, until it first needs a tool, when Claude Code defers them (its tool search). On top of that, the session start prints four lines and the recent decisions, and the main session reads the session rules once (about 800 tokens). The recent decisions of two bases come to about 2,100 characters (about 530 tokens), and the hook takes 0.3 to 0.5 s with kbdd installed. On invoke: interview about 4.2k tokens, wrap-up about 5k, setup about 2.7k, panel about 1.6k, journal about 480, each role about 550 to 720. A journal list passes about 1,800 characters (about 440 tokens) through the context, against about 88,800 (about 22,200 tokens) when the model makes the same kbdd calls itself (`bases` once, `vocabulary` once per base, `notes` once per base that keeps decisions); it takes about 5 s, most of it in `gh`. These numbers are from one computer's bases and grow with the number of bases and notes. A panel of three critics and a judge uses about 500k subagent tokens.
