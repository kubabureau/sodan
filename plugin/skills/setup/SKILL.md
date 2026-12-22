---
name: setup
description: Use when the user asks to set up or install Sodan, to update it after the plugin was updated, or runs /sodan:setup. Shows in plain words what setup would change on the computer, asks only where and in which language to make the user's own base, and at the user's "yes" installs what Sodan needs (kbdd, Sodan's base, the user's base, Sodan's rules in the global CLAUDE.md). Safe to run any number of times.
---

# Setup

This skill sets Sodan up for a user who may not be a programmer. A script does the work: it says first what it would change, and changes it only after the user's "yes". The skill shows that plan in plain words, asks what only the user can decide, and runs the script.

## How to talk

- Speak the language the user writes in. Use plain words: "the folder for your notes", not "the repository"; "Sodan's rules", not "the managed block". Name a program (git, Node, kbdd) only with what it is for.
- Ask one question at a time, and give the default with it, so that "yes" or Enter is enough.
- Never run `apply` before the user said "yes" to the final plan. Setup changes the user's computer.
- Setup is the only thing that changes the computer here. When a step fails, never try to fix it with commands of your own: do not install programs, do not run `kbdd connect` or `kbdd disconnect`, do not edit `~/.claude/CLAUDE.md` by hand, do not delete or move folders. Show the message, say what the user can do, and run setup again when the user is ready.

## Where the plugin is

Below, `<plugin>` is Sodan's plugin folder. When the session start printed a line `Sodan plugin: <folder>`, that folder is it. On a first install the session start has not run yet, because the plugin was installed in this session: then the plugin folder is two levels up from this skill's own folder (the folder of this `SKILL.md` is `<plugin>/skills/setup`).

Setup runs on macOS and Linux. On Windows, say that Sodan does not support Windows yet, and change nothing.

The script runs by itself, with the `python3` of the computer:

```bash
"<plugin>/scripts/setup.py" plan --json
```

If the answer is that `python3` is missing, the script cannot start, so the user installs `python3` first. On a Mac, the answer names the developer tools, and the system shows a window that offers to install the Command Line Tools: tell the user to click "Install", wait until it ends (a few minutes), and say when it is done. On Linux, tell the user to install `python3` with the system's package manager (on Debian or Ubuntu: `sudo apt install python3`). Then start again from step 1.

If the script stops with "Sodan needs Python 3.9 or newer", the `python3` of the computer is too old for Sodan, and the message names its version. If it stops with a `SyntaxError` instead, the `python3` is too old even to read the script: run `python3 --version` to learn the version, and tell the user that Sodan needs 3.9 or newer. In both cases the user installs a newer Python first, in a way that makes it the `python3` a new terminal finds: guide the user with the steps for their system, one at a time; the user runs them. Never replace the system's own `python3` (`/usr/bin/python3`): programs of the system need it as it is. When `python3 --version` prints 3.9 or newer in a new terminal, start again from step 1.

## 1. Look

Run `"<plugin>/scripts/setup.py" plan --json`. The answer is a list of changes, each with `step`, `summary` and `details`.

- An empty list (`[]`) means that Sodan is set up and nothing would change. Say so, and go to step 6.
- Otherwise go on. If the script ends with "Setup could not check what to change", show its message and stop.

## 2. Show the plan

Tell the user, in plain words, what setup would do: one short line per change, in the plan's order. Retell each `summary` in the user's language. Show the `details` of a change when they warn about something: a file in Sodan's base that differs (an edit made there is lost), what a kbdd update changes for the user's bases (an item marked **red** means a base needs a change, and the item says which), a base or a folder that stops a step. Other details on request.

A change that asks the user to install a program (git, `python3`, npm beside a Node that came without it, or Node on a computer for which Sodan has no Node to download) is the user's work, not yours and not the script's: its details give the steps. Guide the user through them in plain words, one step at a time, with the exact command for the user's system when you know it; the user runs them. When the user says it is done, run the plan again: the script checks the result itself, and the change is gone when the program is there.

A change that says it cannot be done (for example a base named `sodan` already connected from another folder, or Sodan's lines in `~/.claude/CLAUDE.md` that are broken) needs the user first: explain what its details ask, in plain words, and wait. Running `apply` before it is fixed stops at that step.

## 3. Ask only what the plan needs

Ask questions only when the plan has a change with `step` `starter-base`: setup is about to make the user's own base, where Sodan keeps the user's profile and decisions. Then ask, one at a time:

1. **The folder.** Default: the folder that the plan's `starter-base` change names: `~/Documents/Sodan/me`, or `~/Sodan/me` on a computer with no `Documents` folder. It must be a new or empty folder.
2. **The name** Sodan calls the base by. Default: `me`. Lowercase Latin letters, digits and dashes, starting with a letter.
3. **The language of the notes.** Default: the language the user writes to you in. Notes are kept in the language the user approves them in. Pass it as a language code (`en`, `ru`, `de`, `pt-BR`).

Then check whether Sodan has words for that language:

```bash
"<plugin>/scripts/starter_base.py" languages
```

If the code (or its first part, `pt` for `pt-BR`) is not in the list, write the words yourself. Read `<plugin>/starter/languages/en.json` and write the same JSON in the user's language: the same keys under `headings` (the section headings of a note) and `types` (the names of the kinds of notes), and `readme` (the base's first page). Translate the meaning, not word by word; two headings must not be the same. Show the user the headings and names, and change them as the user asks. Save the file outside the base, for example as `"$TMPDIR/sodan-words-<code>.json"`, and pass it as `--words <file>`.

## 4. Show the final plan

Run the plan again with the answers, the same ones you will pass to `apply`:

```bash
"<plugin>/scripts/setup.py" plan --json --starter-folder "<folder>" --name <name> --language <code> [--words <file>]
```

Without a `starter-base` change, run it without answers. If the `starter-base` change now says the base cannot be made with these answers, its details say why (a folder that is not empty, a name already taken, words that leave something out): ask again only for that, and run the plan again.

Show the final plan as in step 2, with the answers in it, and ask: "Shall I do it?" Wait for "yes".

## 5. Apply

At "yes", run `apply` with exactly the same answers:

```bash
"<plugin>/scripts/setup.py" apply --starter-folder "<folder>" --name <name> --language <code> [--words <file>]
```

It may take a few minutes when it downloads Node or installs kbdd; say so before it starts. It prints one line per step. It ends with exit code 0 when every step is done.

When it fails (exit code 1), its last line is `<step>: failed. <message>`. The message says what failed and what the user can do. Retell it in plain words, with that action, and stop; the user runs setup again when ready, and setup goes on from where it stopped, because a step that is done is skipped.

## 6. Confirm and finish

Run `"<plugin>/scripts/setup.py" plan` (without `--json`) once more. It must print `Sodan is set up`. If it lists anything, show what is left and go back to step 2.

Then tell the user:

- Sodan is set up, and where the user's own base is (the folder from step 3), when this run made it.
- Restart Claude Code (quit it and open it again), so that Sodan's connection to the notes (the plugin's kbdd server) starts. Until then Sodan cannot read the bases.
- After the restart, the first-day interview is the next step: about fifteen minutes in which Sodan gets to know the user and writes a short profile, each note only at the user's "yes". Offer it: the user starts it with `/sodan:interview`.
