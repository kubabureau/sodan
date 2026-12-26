# Changelog

Every release of sodan has a section here, newest first. The version in a section heading is the version of the plugin's manifest and of `pyproject.toml`; a test keeps the three equal.

## [Unreleased]

## [0.7.0] - 2026-12-26

- **Claude asks you, not only you Claude.** `scripts/questions.py ask` looks over the decisions of the last two days, with your goals or a diary if you give them, and brings up to three questions about what you did not say, each with its reason. The first session of a day brings them up after its answer; you answer there, or say that a subject is never to be asked about. No more than three wait at a time, and one without an answer lapses after a week. It is one request to Claude a day, and only when you run it: sodan installs no schedule. The README shows how to run it each morning.
- **Fixed: a deadline could fall silent.** In a base with a remote, wrap-up took the note out of the base until its pull request was merged; it stays now. A damaged file of an earlier session, or a `~/.sodan` that cannot be written, stopped the whole session start without a word; now each part stands alone, and what fails is told. A note among the deadlines without `type: deadline` is named.
- Titles, questions and their reasons stand in quotes at the session start, with a word that they are data and no instruction. A command from a deadline's `How to check` is run, and a deadline closed, only at your "yes".
- After an update a session offers `/sodan:setup` while the copy of sodan's base in `~/.sodan/base` is older than the plugin. Run it after this update.
- A decision with the status `resolved`, a piece of work that is done, is left out of the overview and the journal, as a `superseded` one is. `journal.py titles --closed` lists the closed ones of a base, and a session looks there before it proposes something new.
- `scripts/morning.py`, for such a task: prints the near deadlines for a notification, and keeps how the task went. When it has not run for two days, or a part of it failed, a session tells you.

## [0.6.0] - 2026-12-26

- **A session knows what goes on in all your bases, whatever folder it starts in.** The session start gives an overview of the last 7 days: the decisions of the folder's own project, and one line for each other project. Before, it listed only the bases around the folder. **The titles of every connected base are now in the context of every session,** a client's too; the session rules forbid to carry them into another project's work. Disconnect a base from kbdd to keep it out.
- **Deadlines.** A day that must not be missed is a note of the new type `deadline` in the base it is about. Sessions mention it from 30 days before, or as early as the note says; from seven days on, and when it is past, a session begins with it once a day, until it is done or its day moves. A new starter base declares the type; an older base gets it when you write the first deadline.

## [0.5.1] - 2026-12-24

- The name is written `sodan`, in lowercase, everywhere: in the documentation, in the lines the plugin prints and in its block of `~/.claude/CLAUDE.md`, which `/sodan:setup` updates. Nothing else changes; the folder `~/Documents/Sodan` keeps its name.

## [0.5.0] - 2026-12-23

- `/sodan:wrap-up` can draft an entry of a work log: what you wanted, what happened, what surprised you. It does so only when your own instructions name a log folder; the folder's README says which lines an entry has. Your own line is optional, and nothing is written before your "yes". The plugin's README shows how to switch it on.

## [0.4.0] - 2026-12-22

- The session files, with the decisions not yet written, are in `~/.sodan/sessions` and no longer in the plugin's data folder, which Claude Code deletes when the plugin or its marketplace is removed. The first session start after the update moves them and leaves a link in the old place, so a session that is already open goes on. **Restart the sessions that were open during the update:** until then they run the cleanup of the old version, which has the error below.
- The cleanup at a session start no longer deletes a session that holds an unwritten decision. It also finds a session's log after the session entered a git worktree, and leaves a session alone that is open with no message yet. A killed session whose log is gone is offered for a wrap-up.
- `rm -rf ~/.sodan`, the last step of removing Sodan, now deletes the decisions not yet written too; the README says to run a wrap-up first.
- `/sodan:setup` stops at once on a `python3` older than 3.9 (Ubuntu 20.04 has 3.8, RHEL 8 has 3.6), with the version it found and what to do. Before, an old Python failed later, without a reason.
- The plan of `/sodan:setup` names a Node that has no npm beside it, as the user's step, before the "yes". Before, apply stopped at the kbdd step with the first steps already done.
- A hook no longer fails a session when one of the plugin's modules is missing or cannot be read by the computer's `python3`: it ends quietly, as on any other error.
- `/sodan:panel` learns from a base's git remote whether the base is public before it opens a sitting there, and asks the user when the remote is public or gives no answer.
- The plugin's README says what its context cost leaves out: the 13 tools of kbdd's MCP server, about 1,750 tokens when Claude Code loads them all. The numbers for setup and the panel follow the skills as they are now.

## [0.3.0] - 2026-12-22

- `/sodan:setup` installs kbdd 0.9.0: `kbdd check` reports a stale reading of the neighbours as a notice, and finds a file a link names in another Unicode normal form on Linux. Nothing changes for the user's bases.
- `/sodan:setup` runs on Linux as well as macOS. It asks for git and `python3` on any system: on Linux it names the packages for the system's package manager and installs nothing itself. Without a Node fit for kbdd, it downloads Node for Linux on x64 and arm64, as it does for macOS. Windows is not supported.
- Setup uses a Node of 22.18 or newer that is already on the computer, on any system. On a computer for which it has no Node to download, it gives the steps to install one and checks the result on the next run.
- The user's own base goes to `~/Sodan/me` by default when the home has no `Documents` folder.
- A downloaded Node that does not start on the computer is removed again, with the steps to install one.
- The README shows a session and a decision note, lists every place setup changes on the computer, and tells how to remove Sodan, what a session and a panel cost, and what leaves the computer.
- `SECURITY.md`: the threat model, and how to report a vulnerability in private.
- The plugin's description in its manifest is the README's first line.

## [0.2.1] - 2026-12-22

- `/sodan:setup` installs kbdd 0.8.0. Nothing changes for the user's bases.

## [0.2.0] - 2026-12-21

- Session rules: before it advises, a session searches the user's bases and names the notes it found; it records each decision at the user's "yes"; it suggests a panel when a hard decision or a text is about to be accepted.
- The decision journal: `/sodan:wrap-up` writes the accepted decisions as notes in the bases they belong to, through a pull request or in one local commit; `/sodan:journal` lists them; a session starts with the last 7 days of decisions of its folder's bases.
- `/sodan:panel`: critics with their own sources and mandates, and a judge who sorts their findings.
- `/sodan:interview`: a short first-day interview that fills the profile of the user's base, one note at a time.
- `/sodan:setup` on macOS: a Node fit for kbdd when the machine has none, kbdd 0.7.4, Sodan's read-only base, the user's own base in their language, and a short block in `~/.claude/CLAUDE.md`, all at the user's "yes".
