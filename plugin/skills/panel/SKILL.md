---
name: panel
description: Use when the user asks for a panel (konsilium) on a text, plan, design or hard decision, or says yes to the main session's suggestion of one. Chooses the roles, names their cost, runs the critics in parallel and then a judge, keeps the sitting's stream so a stopped sitting resumes, and brings the user the verdict to decide per finding.
---

# Panel

A panel is several roles reviewing one text or question, each from its own source with its own mandate, and a judge who sorts their findings by what they stand on. The user decides each finding. You, the main session, are the conductor. The role files are `sodan:panel-facts`, `-record`, `-opponent`, `-reader`, `-consistency` and `-judge`.

`<plugin>`, `<data>` and `<id>` are the plugin folder, the data folder and the session id that the session start printed. `register` and `add-role` pass `--data`, because the agent's Bash does not get `CLAUDE_PLUGIN_DATA`. The stream command is `"<plugin>/scripts/stream.py"`.

## 1. Is this a case for a panel

A question goes to a panel only if its answer exists in sources. If it needs people or data from reality, say so instead.

If subagents cannot be started here (a plain chat), say that a panel needs independent roles that one context cannot hold, and stop.

## 2. Choose the roles and name the cost

- By default three: **facts**, **record**, **opponent**.
- Add **reader** when the text has an outside reader (an article, a brief, a resume), and name that reader.
- Add **consistency** for a long text whose sections may contradict each other.
- The judge always.
- Models: critics on `sonnet`, the judge on the session's model. If the session's model wrote the text, say that author and judge are the same model, and keep the judge to what can be checked. When another provider's model is connected, put the opponent on it.
- Cost: about 500k subagent tokens for three critics and a judge; scale by the number of roles.

Say it in one message, for example: "Panel: facts, record, opponent, judge; critics on Sonnet, judge on Opus; about 500k tokens. Convene it?" Wait for the user's yes.

## 3. Open the sitting

1. Create `findings/<YYYY-MM-DD>-<subject>/` in a base that is not public and keeps the work under review: the base the user names for it, or the one whose notes the text belongs to. The sitting holds the user's words, so first learn whether that base is public. kbdd declares no base public; the base's git remote tells. `<root>` is the base's `root` in the answer of kbdd's `bases`. `git -C <root> remote` prints nothing for a base that is on this computer only: it is not public. With a remote, run `gh repo view --json visibility -q .visibility` in `<root>`: `PRIVATE` or `INTERNAL` is not public. When the answer is `PUBLIC`, when the check gives no answer (no `gh`, a remote that is not on GitHub, an error), or when no base is clear, ask the user where the sitting goes, and create nothing before the answer.
2. Create its `stream.md` with a title and the line `- HH:MM conductor — took: panel on <text>; roles <list>`, then register it: `stream.py register --data <data> --session <id> --stream <path>`.
3. Write `conductor.md`: what only the conversation knows and the roles cannot read: the user's calls in this conversation and their words, options discussed and rejected, facts you checked in the session. The judge reads it.

## 4. Run the critics, then the judge

- Start the critics in parallel, in the background, each with a brief that names: the text, its context files, the sitting folder, `stream.md`, the plugin folder, the scratch folder for experiments, and the sources the role must read. The role file holds the mandate and the report format; the brief holds only what this sitting needs.
- After each start, register the role: `stream.py add-role --data <data> --session <id> --agent-id <agent id> --role <name>`, so the SubagentStop hook can mark it if it stops without "done".
- When every critic has written "done", start the judge the same way.

## 5. Resume after a drop or a limit

Read `stream.md` first. A role with `done` is finished. A role with `took` and no `done` whose report file exists: read the report; if it is complete, append `done` for it; if not, continue the role. A role with no report is continued too. Never re-run a finished role.

To continue a role, first resume its agent: send it a message (SendMessage to the agent id the stream registration holds) that names what is missing, the report file and the `done` line. A resumed agent keeps what it already checked, so it costs less than a new start. Start the role again with its first brief only when its agent cannot be reached.

## 6. Bring the verdict

Give the user the counts, every item that should change the text with its fix, and then the questions, one at a time. Record their decision on each item in the sitting's `README.md` (a table: item, decision), with the roles, models and token cost of the sitting. Each decision that passes the threshold is also an entry of the session's decision file (the rules' "record each decision at yes").
