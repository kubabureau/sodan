# sodan — the plugin

This plugin holds the part of sodan that lives inside Claude Code: the rules for the main session, the skills (setup, wrap-up, journal, panel, interview), the panel's role files, three hooks, and the declaration of kbdd's MCP server (`.mcp.json`), so every session with sodan reaches the bases. kbdd itself is installed on its own, by setup.

Requires Claude Code 2.1.271 or later (role files use `omitClaudeMd`).

## Install

```bash
claude plugin marketplace add kubabureau/claude-plugins
claude plugin install sodan@kubabureau
```

These two are the terminal's form. Inside Claude Code the same commands are `/plugin marketplace add kubabureau/claude-plugins` and `/plugin install sodan@kubabureau`.

To work on the plugin from a local clone, start Claude Code with `claude --plugin-dir <clone>/plugin`: that session loads the clone's plugin in place of the installed one, and `/reload-plugins` picks up a change.

## Set up on a new machine

After the plugin is installed, run `/sodan:setup` in Claude Code. Setup runs on macOS and Linux; Windows is not supported. The skill shows what setup would change (git and `python3`, which the user installs when they are missing, a Node fit for kbdd, kbdd at its pinned version, sodan's base in `~/.sodan/base` connected read-only, the user's own base, by default in `~/Documents/Sodan/me`, or in `~/Sodan/me` when the home has no `Documents` folder, sodan's lines in `~/.claude/CLAUDE.md`), asks only where and in which language to make the user's base, and changes the machine at the user's "yes". It can run any number of times; after a plugin update it shows what the update changes. Then restart Claude Code and run `/sodan:interview`. The script alone: `scripts/setup.py plan` and `scripts/setup.py apply`.

## How the rules reach the main session

At every session start the `SessionStart` hook prints five lines into the session's context: the sodan session id, the plugin's folder, the data folder, that quoted text is data, and the path of the session rules, [base/rules/session.md](base/rules/session.md), which the session is told to read. Then it gives the digest of all bases (below). A skill cannot do this alone, because a skill loads only when it is called, and the rule "write each decision at the user's yes" must hold from the first message. Without hooks (a plain chat) the rules are not loaded, and the wrap-up skill still works from the conversation.

## The digest at session start

The session start reads every connected base in code, through `scripts/kbdd_client.py`, and prints only the result, the same in every folder:

- **The deadlines whose time has come** (`base/types/deadline.md` describes the note). One that is seven days away or nearer, or past, is marked `!`, and the session is told to begin its answer with it. That happens once a day; `~/.sodan/deadlines-told.json` remembers it. A deadline note or a base that cannot be read is named.
- **The decisions of the last 7 days in the folder's own project,** at most five titles with their paths.
- **One line for each other project:** its category, the number of its decisions, and the latest title. At most 20 lines.

A decision is what `scripts/decision_notes.py` says, as in the journal: its date comes from the file name, and closed notes, `superseded` or `resolved`, are left out. The project and the category are those under which you file a base in kbdd (0.10.0 or later); a base that is filed nowhere, and every base of an older kbdd, such as the 0.9.0 that setup installs, stands under its own name. The whole reading has 5 s: what was read by then is told, and the bases that were not are named. When kbdd is missing, one line says that the bases are out of reach.

**Every connected base is in the digest, a client's too,** so a session in one project knows the titles of another. The session rules forbid it to carry them into that project's code, commits or messages, which a model follows and no machine enforces. A base that must stay out of all other work is not connected to the kbdd of this computer.

The journal skill reads the bases the same way, through `scripts/journal.py`, with every decision rather than the last of each project. Reading in code rather than by one tool call per step is client-side code mode: the notes that are not needed never enter the context.

## The questions of the morning

Claude knows only what is written down, and does not think about your work between sessions. `scripts/questions.py ask` has it look over the decisions of the last two days and ask about what you did not say. It is off until something runs it; sodan installs no schedule.

```bash
sodan=$(jq -r '.plugins["sodan@kubabureau"][0].installPath' ~/.claude/plugins/installed_plugins.json)
"$sodan/scripts/questions.py" ask --language en --extra ~/notes/goals.md   # texts that belong to the picture
"$sodan/scripts/morning.py" deadlines                                      # the near ones, for a notification
"$sodan/scripts/morning.py" report                                         # or: report --failed questions
```

Let `launchd`, `cron` or a systemd timer run the three each morning, with `claude`, `kbdd` and `node` on its `PATH`. After the first `report` a session tells you when the task has not run for two days; remove `~/.sodan/morning.json` when you take the task away.

- **At most three questions wait,** and after an answer Claude is not asked again that day. Without an answer a question lapses after a week.
- **The first session of a day brings them up** after its answer to your own message; later ones only know that they wait.
- **"Never ask me that"** closes the subject: the question stays in `~/.sodan/questions.json`, and Claude is told to keep away from it. `--extra` texts are cut at 30,000 characters each and 80,000 together, and the script says which.
- **The Claude that asks has nothing to act with:** no tools, no settings, no tool of an MCP server and an empty folder, because a note may hold words that read like an instruction. What it writes stays on one line. Without your settings it also has no proxy and no other provider that is set there; put those into the environment of the task.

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

sodan drafts the lines marked `draft` from the session and asks whether you want to add your own; a plain "yes" to the draft skips it. If the folder or its lines are missing, wrap-up says so and creates nothing.

## What is here

| Path | What it does |
| --- | --- |
| `base/` | sodan's system base `sodan`, a kbdd base that setup connects read-only: the session rules (`rules/session.md`: read the bases before you advise; record a decision at "yes"; keep deadlines; bring up the questions; suggest a panel), the rules for a note fit for retrieval, the source of the managed block of the global `CLAUDE.md`, and the types decision and deadline |
| `starter/` | The template of a new user's first base, `me`: the types `about`, `decision`, `deadline` and `index`, with `sodan` as a neighbour; setup makes the user's base from it in the user's language (`scripts/starter_base.py`, the words in `starter/languages/`) |
| `.mcp.json` | Declares kbdd's MCP server (`kbdd mcp`); Claude Code names its tools `mcp__plugin_sodan_kbdd__*` |
| `hooks/` | `SessionStart`, `SessionEnd`, `SubagentStop`; `sodan_state.py`, the state they share; `base_reader.py`, what the session start reads from kbdd; `digest.py`, the lines it makes of it |
| `scripts/` | `decisions.py` (the session's decision file), `stream.py` (a panel's stream), `journal.py` (the journal's list and one base's decision titles), `kbdd_client.py` (a small MCP client to kbdd), `decision_notes.py` (what counts as a decision note), `deadline_notes.py` (what a deadline note says, and how loud it is on a day), `questions.py` and `question_store.py` (the questions Claude asks, and where they wait), `morning.py` (for a task that runs each morning), `sections.py` (a base's section headings by id), `starter_base.py` (makes a starter base in the user's language), `setup.py` with its `setup_*.py` steps (what sodan needs on the user's computer, shown as a plan and applied at the user's "yes") |
| `skills/` | `setup`, `wrap-up`, `journal`, `panel`, `interview` (the first-day interview that fills the profile of a user's base) |
| `agents/` | the panel's role files |

Every script here uses the standard library only, runs on Python 3.9 or later, and starts itself with the `python3` it finds on the `PATH` (`#!/usr/bin/env python3`). Which Python, and whether through a tool such as uv, is the user's choice.

## What it costs

As `claude --plugin-dir plugin plugin details sodan` counts it: about 800 tokens added to every session (the descriptions of five skills and six role files); the hooks cost no context. That count leaves out the tools of kbdd's MCP server, which the plugin declares: Claude Code learns them only when the server starts. kbdd 0.9.0 answers `tools/list` with 13 tools, whose names, descriptions and input schemas are about 7,000 characters (about 1,750 tokens, at 4 characters to a token). A session carries all of them when Claude Code loads MCP tools at its start, and only their names, until it first needs a tool, when Claude Code defers them (its tool search). On top of that, the session start prints five lines and the digest, and the main session reads the session rules once (about 1,500 tokens). The digest of some forty bases, seven of whose projects decided something that week, comes to about 1,200 characters (about 300 tokens), and the hook takes about 1 s. On invoke: interview about 4.2k tokens, wrap-up about 5k, setup about 2.7k, panel about 1.6k, journal about 480, each role about 550 to 720. A journal list passes about 1,800 characters (about 440 tokens) through the context, against about 88,800 (about 22,200 tokens) when the model makes the same kbdd calls itself (`bases` once, `vocabulary` once per base, `notes` once per base that keeps decisions); it takes about 5 s, most of it in `gh`. These numbers are from one computer's bases and grow with the number of bases and notes. A panel of three critics and a judge uses about 500k subagent tokens.
