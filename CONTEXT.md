---
type: glossary
---

# sodan glossary

The words this project uses, with one meaning each. A new domain word is added here before it appears in code. A term names what the thing is or holds in sodan, not the technology that implements it. A term gets a qualifier when its bare word already means something else in code sodan runs, in a tool it depends on (Claude Code, kbdd) or in a base it reads; the qualifier is the part of the system the term belongs to or what it holds (Panel role, not Role, beside the roles of Claude Code's messages; Decision file, not Journal, beside the journal the user reads). Names in code stay short inside their own module. A test (`tests/test_glossary.py`) checks that every code name and path quoted here still exists.

## Plugin

**Base**: a knowledge base connected to kbdd: a folder of markdown notes with its own conventions, declared in its `.kbdd/data/base.yaml`. The user's bases are sodan's memory; sodan's own rules are the system base.

The plugin `sodan` works inside Claude Code: the journal, the panel, the interview, setup, and the session files they read.

**Session log**: the file in which Claude Code records one session (the user's messages, the answers, tool output), as JSONL under `~/.claude/projects/`; Claude Code itself calls it a transcript. The hooks read only its age, to end a session that was killed, and whether it still exists in any project folder, to forget a session Claude Code deleted; it is never written to a base.

**System base**: sodan's own kbdd base `sodan`, shipped in `plugin/base/`: the rules and types every user reads; connected read-only, so an update replaces it whole.

**Starter base**: the template in `plugin/starter/` that setup copies into a new user's first base, `me` by default, through `scripts/starter_base.py`, which writes the section headings, the type labels and the README in the user's language from a dictionary in `plugin/starter/languages/`; from then on the base is the user's.

**Section id**: the machine name of a section a note must carry (`decision`, `reason`, `options-rejected`, `source`, `closed-by`, `words`), declared beside its heading in a base's `required:`; the heading is in the base's language. Skills ask `scripts/sections.py` for the heading by id and hard-code none; a base that declares no ids is read by its English headings.

**Setup**: the steps that bring what sodan needs to a user's computer, macOS or Linux (git and `python3`, which the user installs; a Node fit for kbdd, kbdd at its pin, the two bases, the managed block), `plugin/scripts/setup.py`; `setup.py plan` says what would change, `setup.py apply` does it at the user's "yes". Setup can run any number of times: a step already done is not in the plan. The setup skill (`/sodan:setup`) runs it for the user and asks only the starter base's folder, name and language.

**Setup step**: one thing setup makes true, with `check` (the `Change` it would make, or none) and `apply`; a `Step` in code, listed in order in `STEPS`.

**Managed block**: the lines of the user's `~/.claude/CLAUDE.md` between `<!-- advisor:begin -->` and `<!-- advisor:end -->`, written by setup from `plugin/base/rules/global-claude-md.md`; the only part of a user's own file that setup rewrites.

**Decision threshold**: what makes a decision worth a note: it could later be reversed, and someone would then want to know why.

**Decision file**: the file `decisions.jsonl` of one Claude Code session, under `~/.sodan/sessions/<session-id>/`; the main session appends one entry (a decision, a journal lesson, an open question, or a note already written) at each "yes" of the user; wrap-up writes the accepted decisions as decision notes, journal lessons as edits to existing notes, and questions into the handover, and commits the notes already written.

**Plugin data folder**: the folder Claude Code keeps for the plugin under `~/.claude/plugins/data/`, named `<plugin>-<marketplace>`, and deletes with the plugin. The session files lived there up to 0.3.0; now it holds only a link to them.

**sodan's data folder**: `~/.sodan`, sodan's own folder, which Claude Code does not manage. Its `sessions/` holds each session's decision file and its panel registration. The session start prints it (`sodan data:`) and the main session passes it to the scripts as `--data`.

**Journal lesson**: an entry of the decision file (`kind` "lesson") that changes an existing note instead of recording a new decision; wrap-up makes the edit on the same work branch as the decision notes.

**Written note**: an entry of the decision file (`kind` "note", with `base` and `path`) for a note a skill already wrote with kbdd's `save_note` at the user's "yes", as the interview writes a profile note; `save_note` does not commit, so wrap-up commits the file with the session's decisions.

**Wrap-up**: the skill that ends a session: shows the decision file, lets the user edit it, writes the decision notes on work branches, and hands the session over: in the terminal, or in one issue when the user's rules ask for one.

**Work log**: the user's own story of their work, one file per day in a folder their rules name: what they wanted, what happened, what surprised them. Its README says which lines an entry has and which of them wrap-up drafts. Not the session log, which is Claude Code's record of a session, and not the journal, which lists decisions.

**Decision note**: a kbdd note of type `decision` (or `adr`, in a base that keeps ADRs) in the base a decision belongs to: what was decided, the reason, the options rejected, and the session it came from. What the journal shows.

**Digest**: what the session start tells of all bases, in whatever folder the session begins: the deadlines whose time has come, the decisions of the last 7 days in the folder's own project, and one line for each other project. It says where something new is; the session reads the base for what it says. The journal lists every decision.

**Deadline**: a kbdd note of type `deadline` in the base it is about: a day that must not be missed, what happens then, what to do and how to check it. Not the time limit of a call, which is a timeout.

**Question**: what Claude asks the user from a look over the last decisions, with its reason; kept in `questions.json` until it is answered, dropped, or lapses after a week. In the store it is a `Question`. Not an open question of the decision file, which the user leaves for later.

**Morning task**: what the user's computer runs by itself each morning; its schedule is the user's own. sodan gives it `scripts/questions.py` and `scripts/morning.py`, and tells when it stops running.

**Project**: what the user files bases under in kbdd, with a category such as tools or clients. A base that is filed nowhere is a project of its own.

**Journal**: the view over the decision notes of all bases, newest first, with the decisions still waiting to be written; the skill `sodan:journal` prints it. A view, not a store.

**Panel**: several roles review one text or question, each from its own source with its own mandate, and a judge sorts their findings; the user decides. In Russian, *konsilium*.

**Panel role**: one member of a panel: a subagent with a mandate, a method, a source and the tools it may use.

**Conductor**: the main session when it runs a panel: it chooses the roles, briefs them, starts the judge, and records what only the conversation knows.

**Judge**: the panel role that comes last: it reads the critics' reports and the conductor's note, opens what each finding stands on, and sorts the findings (stands, the user's call, cannot be settled, does not stand); it does not count votes.

**Sitting**: one panel on one text: its folder `findings/<date>-<subject>/` in a base that is not public and keeps the work under review, holding the role reports, the conductor's note, the panel stream and the verdict.

**Panel stream**: the file `stream.md` of one panel sitting: one line per event (took, found, done, blocked, stopped), so a sitting stopped by a limit resumes from it.
