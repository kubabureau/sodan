---
name: wrap-up
description: Use at the end of a working session, when the user says "wrap up", or when the session start offered the wrap-up of an earlier session. Shows the decisions recorded at the user's "yes", adds what the conversation shows was missed, lets the user edit the list, writes the accepted ones as kbdd decision notes (through a pull request, or straight to the default branch of a base with no remote), offers a work log entry where the user's rules name a log folder, and hands the session over where those rules ask for it.
---

# Wrap-up

This skill ends a session of sodan. Its record is the session's decision file: the main session appended one entry at each "yes" of the user (see the session rules, `base/rules/session.md` in the plugin). Nothing is written to a base before the user answers in step 3.

The session start printed four lines: `sodan session: <id>`, `sodan plugin: <folder>`, `sodan data: <folder>`, `sodan rules: …`. Below, `<plugin>` is the plugin folder, `<data>` the data folder and `<id>` the session id. Every command passes `--data`, so it uses the same files as the hooks. The decisions command is:

```bash
"<plugin>/scripts/decisions.py" list --data <data> --session <id> --unwritten
"<plugin>/scripts/decisions.py" mark --data <data> --session <id> --index <n> --where "<base> <PR url>"
```

## 0. Which session

The current one, or an earlier one of this folder that the session start offered; the offer names its id (`sodan: the session <id> of <date> …`). An earlier session works from its decision file only; its decisions keep the date of the day they were taken, which is the `time` of each entry.

## 1. Collect

- The unwritten entries of the decision file.
- For the current session only: decisions the conversation shows the user accepted but that were not recorded. A decision passes the threshold when it could later be reversed and someone would then want to know why; wording, file names and word order do not pass.
- The stream of any panel that sat in this session (`findings/<date>-<subject>/stream.md`), for decisions and lessons.

## 2. Propose

Print one list, in this shape, in the user's language, and nothing else (a skill that runs wrap-up at its own end, as the interview does, may add its lines after the list; the draft of the section Work log follows it, when there is one):

```
Wrap-up of this session (<date>)

Decisions recorded at "yes" (<n>)                → base
  1. <title>                                       <base>
     why: <reason>
     rejected: <option> (<reason>); …
     your words: "<quote>"

Found in the conversation, not recorded (<n>)
  <n>. <title>                                     <base>

Edits to existing notes (lessons, method) (<n>)
  - <note>: "<edit>"                               <base>

Notes written in this session (<n>)              → committed with the decisions
  - <title>: <path>                                <base>

Open questions → the handover issue (<n>)
  - <question>

Accept all, edit a line, or drop a line?
```

A lesson whose note does not exist is said so, and proposed as a decision instead.

If kbdd is not reachable, say "kbdd is not reachable: the memory is missing", print the list for the user to keep, and write no decisions. Only the section Work log is still done, because the log does not need kbdd; then stop.

## 3. Edit

The user accepts, edits or drops each line. The base of an entry changes only when the user changes it. Nothing is written before this answer.

A written note (an entry of kind `note`) is already on disk: the session wrote it with kbdd's `save_note` at the user's "yes", and wrap-up only commits it. Never propose to drop one. If the user drops it, say that the file stays on disk and is not committed, and the summary of section 5 names the file.

## 4. Write

For each base with accepted lines:

1. Read its vocabulary with kbdd's `vocabulary`. If it declares `decision`, write decision notes. If it declares `adr` and no `decision`, write by the base's own ADR convention (its `CLAUDE.md` or its ADR template). If it declares neither, do not write decisions: put "declare the decision type in <base>" in the handover as its own item. The written notes of the base are committed whatever its vocabulary declares.
2. Find the base's git root and choose the mode. `git -C <root> remote` prints the base's remotes. With a remote, the base is written through a pull request: the rest of this list as it stands. With none, the base is written in local mode: items 3, 6, 7, 8 and 9 change as the local mode below the list says, and the base gets no branch and no pull request, because the user's "yes" of section 3 is the review. Then, with a remote, look for the work of a wrap-up that stopped between its push and its marks: list the base's open PRs from `journal/` branches (`gh pr list --search "head:journal/"`) and the files each adds. An unwritten entry whose title is already the title of a note in one of them, or a written note whose path is among their files, is written: mark it with that PR and do not write it again. A pushed `journal/` branch of this session without a PR gets its PR opened, not a second branch.
3. Fetch the base's remote and create a temporary worktree outside the base's own tree, from the remote's default branch: the local one lags behind the user's merges on GitHub. Never switch branches in a tree another session may use, and never move the local default branch:

   ```bash
   git -C <root> fetch <remote>
   git -C <root> worktree add <scratch>/journal-<base> -b journal/<date>-<slug> <remote>/<default branch>
   ```

   If the fetch fails, start from the local default branch and put "branched from a local <default branch> that may be behind" in the handover, among what needs the user.

4. Before writing, look at the titles of the base's existing decision notes: `"<plugin>/scripts/journal.py" titles --base <base>` prints them with their paths, and the base's other notes stay out of the context. If one is about the same subject, propose to the user that the new one supersedes it.
5. Write each decision as `decisions/<YYYY-MM-DD>-<slug>.md` under the base's decision folder: the folder that already holds its decision notes (`journal.py titles` in item 4 prints their paths; in a base that keeps them by subject, the subject's folder), or `decisions/` in a base that has none yet, as a starter base; by writing the file directly into the worktree (kbdd's `save_note` writes into the base's own tree, not a worktree). The date is the day of the "yes", from the entry's `time`, which carries the user's local offset. The headings are the base's, in its language: `"<plugin>/scripts/sections.py" --base <base> --type decision` prints them as one JSON object, section id to heading (in an English base, `{"decision": "Decision", "reason": "Reason", ...}`). Write each heading as it prints it, and never type one yourself. If it exits 2, kbdd refused the base: write nothing there and tell the user. The note, with `<reason heading>` for the heading of the id `reason`, and so on:

   ```markdown
   ---
   type: decision
   status: accepted
   updated: <date>
   source: Claude Code session <id>, <date>
   ---

   # <title>

   ## <decision heading>
   <the decision, naming its subject>

   ## <reason heading>
   <why>

   ## <options-rejected heading>
   - <option>: <reason>      (or: None considered.)

   ## <source heading>
   <in the base's language: the session id and date, the user's words, and the section of the note it changed, when there is one; in an English base: Session <id> of <date>. The user: "<quote>". Changes: <section>.>
   ```

   The whole note is in the base's language. In a base about the user (one that declares `about`), it is in the first person, in the forms the user uses of themselves, the source section included: it names the session as the user would ("My first-day interview with sodan, <date>") and quotes the user's words. When the note supersedes another, set the old one to `status: superseded`, give it a section under the `<closed-by heading>` that links to the new one, and link back from the new one. Then run `kbdd check <worktree>`: it applies the same rules `save_note` would, and it must be green before the commit.
6. A lesson is an edit to the named note, made in the same worktree. A written note is copied into the worktree: from the base's own tree, at its `path` under the base's root (kbdd's `bases` gives the root), to the same place in the worktree. Copy it before `kbdd check`, so the check covers it too.
7. Commit (`docs(decisions): <gist>`, or `docs(notes): <gist>` when the commit holds written notes and no decision), push the branch to the base's remote, open one PR with a checklist of the notes, remove the worktree. Then take each written note out of the base's own tree, because a copy left there blocks the `git pull` that brings the merged note: only when it is byte-identical to the pushed file (`cmp <own file> <(git -C <root> show <branch>:<path from the git root>)` is silent). An untracked file is deleted; a tracked one is put back to the version its branch holds (`git -C <root> restore -- <path>`). A file that differs has changed since it was copied: leave it, and say in the handover which file holds work that is not in the PR. **A note of type `deadline` stays in the base's own tree while its PR is open, and with it a changed `.kbdd/data/base.yaml`:** taken out, the deadline would be silent until the merge, or told as it was before. When item 9 merges the PR, and the base's own tree stands on its default branch with no other change, take both out then, as above, and run `git -C <root> pull --ff-only` at once; this is the one time a wrap-up moves that branch. In any other case leave both in place and treat it as a merge by the user. When the user merges it, give them the commands for just before their `git pull`: `rm` for a new note, `git restore` for a changed file. Tell the user that the notes come back to the base with the first `git pull` after the PR is merged.
8. Mark each written entry at once with `decisions.py mark --data <data> --where "<base> <PR url>"`, so a stopped wrap-up resumes and writes nothing twice; a written note gets the PR or the commit that holds it, as a decision does.
9. If the user's rules let Claude merge its own PRs into this base, merge the PR now (`gh pr merge <url> --merge`), after the marks: a merged PR is no longer open, so step 2 of a resumed wrap-up would not find it. The handover item then says the PR is merged, for review after the fact. Otherwise the user merges it.

**Local mode** (a base with no remote):

- Instead of item 2's search for pull requests: an unwritten entry whose title is already the title of a decision note in the base (`journal.py titles --base <base>`) is written; mark it with the commit that added the note (`git -C <root> log --format=%h -1 -- <path>`) and do not write it again. A written note that `git -C <root> status --porcelain -- <path>` shows as clean is committed already: mark it with the last commit of its path, the same way.
- Instead of item 3: write in the base's own tree, on its default branch. If the tree is on another branch, or a file to be written has uncommitted changes, stop for this base: tell the user what is in the way, and write nothing there. The written notes are uncommitted by design and do not count.
- Instead of item 6's copy: the written notes are already in place, in the base's own tree.
- Instead of item 7: stage only the files this wrap-up wrote or edited and the written notes (`git -C <root> add -- <paths>`), so the user's other uncommitted work stays out of the commit, and commit (`docs(decisions): <gist>`, or `docs(notes): <gist>` with no decision).
- Instead of item 8's PR url and item 9: mark each entry with `--where "<base> <commit>"`, the short hash of that commit. Nothing is pushed and nothing is merged.

Every entry gets a mark before the wrap-up ends, or the session is offered again at every start: an entry the user dropped gets `--where dropped`, a written note too, and its file stays on disk; an open question gets `--where "handover <issue url>"` once the handover issue of section 5 exists; a lesson gets the PR of its edit.

A base outside git gets its notes written in place, and the handover quotes them.

An accepted log entry is written in this step too, as the section Work log says.

## 5. Hand over

Hand the session over in an issue only when the user's rules ask for one, for example in their global `CLAUDE.md`. Then the session has one handover issue, in the tracker and project those rules name, assigned to the user, status Todo; its title, language and sections follow the rules, and without a title in them it is "Review: session of <date> (<gist>)". Add one item per decision PR or local commit, beside any other work of the session. The open questions go where those rules put what needs the user. If the session already has a handover issue, update its items in place. If nothing was written and nothing else changed, make no issue.

Without such rules there is no issue: the summary in the terminal is the handover. It lists each note written with its base and its PR or commit, every written note the user dropped with its path (on disk, not committed), and the open questions, which then get `--where "summary"` as their mark.

End with a short summary in the terminal, which names every written note the user dropped (its file is on disk, not committed), and the link to the issue when there is one.

## Work log

A work log tells the story of the work, which neither git nor the decision notes keep: what the user wanted, what happened, what surprised them. Offer an entry only when the user's rules name a log folder, for example in their global `CLAUDE.md`. Without such a rule, say nothing about a log.

**When to offer it.** For the current session only: the decision file of an earlier one does not hold the story. The rule may name the subjects the log is for. When the session worked on none of them, do not offer an entry, and say so in one line in the summary, so a wrong guess is seen. When the user asks for a log entry, offer it whatever the subject.

**The lines.** The `README.md` of the log folder says which lines an entry has, which of them sodan drafts, which are the user's own, and the language. If the folder or its README is missing, or the README names no lines, skip the log and name the cause in the summary. Create neither the folder nor its README. Never fall back to lines of your own.

**The draft.** Print it after the list of section 2, under the heading "Work log", in the log's language and in plain words:

- Only facts and numbers of this session. When a line has no answer (nothing went wrong, nothing was measured), write that; never make one up.
- A decision is one plain sentence. Its reason and the rejected options are in the decision note.
- Leave out what came from a base on another subject, names of people and clients, and secrets. If such a detail matters to the story, ask about it under the draft.

**The user's own line** is optional. Under the draft, ask once whether they want to add something of their own, and suggest one or two subjects from the session's facts, never a finished sentence:

```
Would you like to add something of your own? For example: <subject> · <subject>. You can skip this.
```

- A plain yes accepts the draft and skips the user's own line: leave the line out of the entry, and do not mention it again.
- When they want to add something and do not know what, ask one short question, the one that fits the session: "Which of this would you tell a friend over dinner?" or "Which of this would you write in your own diary?"
- Write their answer word for word.

**Writing it.** Write nothing before the user answers; they edit, accept or drop the draft. The file is `<YYYY-MM-DD>.md` in the log folder, named by the day of the session, unless the README says otherwise. If the file exists, add the entry at its end after a line `---`, and never change an entry that is already there. If the day's file already tells this session, offer nothing.

Save the entry as section 4 saves a note: through a pull request when the folder's repository has a remote (on the same branch and in the same pull request as the decisions, when they go to the same repository), in one local commit when it has none (`docs(log): <date>` when the commit holds only the entry), and in place when the folder is outside git. The log folder need not be a kbdd base, so `kbdd check` runs only when it lies in one. Look for the day's file in the open `journal/` pull requests too: if one holds it, add the entry on that branch. The summary names the file, and its pull request or commit.
