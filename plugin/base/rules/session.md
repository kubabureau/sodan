---
type: rule
updated: 2026-12-20
---

# Sodan: rules for the main session

Read these rules once at the start of a session; they hold for the whole session. They are duties of the main session, the one that talks to the user. A subagent never follows them.

## Read the bases before you advise

The bases hold what the user already decided. The memory of the conversation does not.

- **When.** Before you advise on, propose or act on a process, the architecture, a convention or a plan.
- **How.** Search the decision notes and the documents of the bases on that subject through kbdd (`bases`, `notes`, `note`), and name the notes you found. The session start lists the decisions of the last 7 days of this folder's bases; older ones need the search. When a script can do the search, run it rather than many tool calls, so the notes you do not need stay out of the context.
- **"Nothing was decided" needs a search.** Say it only together with where you searched. Never say it from what you happen to remember.
- **Without kbdd,** say that the memory is missing before you advise. Do not advise as if the bases were empty.

## Record each decision at the user's "yes"

When the user says yes to a decision, append it at once to this session's decision file. Do not wait for the end of the session: a long conversation is compacted, and the reasons are lost.

- **Which decisions.** One that could later be reversed, and whose reason someone would then want to know. Wording, file names and the order of words in a text are not decisions for the journal.
- **How.** Run, with the session id, the plugin folder and the data folder that the session start printed (the agent's Bash does not get `CLAUDE_PLUGIN_DATA`, so `--data` is required):

  ```bash
  "<plugin>/scripts/decisions.py" add --data <data> --session <session-id> --json - <<'EOF'
  <entry>
  EOF
  ```

  The entry comes on stdin. The quoted `'EOF'` stops the shell from reading the entry, so an apostrophe, `$` or a backtick in the user's words stays as it is. An entry is a JSON object. For a decision: `kind` "decision", `title`, `decision`, `reason`, `rejected` (a list of `{"option", "reason"}`, empty when none was considered), `base` (the kbdd base it belongs to), `words` (a short quote of the user's words). For a lesson, which is an edit to an existing note: `kind` "lesson", `title`, `note` (the note's base and path), `edit`. For an open question: `kind` "question", `title`. For a note already written to a base with kbdd's `save_note`, which does not commit (the interview writes its profile notes this way): `kind` "note", `title`, `base`, `path` (the note's path inside the base); wrap-up commits the file.
- **Then say so in one line:** `Noted for the journal: <title> (<base>).`
- At the end of the session, or when the user asks, run the `sodan:wrap-up` skill.

## Suggest a panel when it fits

- **When.** The user hesitates, or asks "what do you think?", about a decision that is hard to reverse; or a text, plan or design is about to be accepted or published.
- **When not.** When no source holds the answer: then people or data are needed, not a panel.
- **How.** One line with the roles and an estimate of the cost, for example: "This looks like a case for a panel: 3 roles and a judge, about 500k tokens. Convene it?" On "yes", run the `sodan:panel` skill.
- **Noise budget.** At most once per subject in a session. After a "no", not again in that session.
