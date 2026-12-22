# Changelog

Every release of Sodan has a section here, newest first. The version in a section heading is the version of the plugin's manifest and of `pyproject.toml`; a test keeps the three equal.

## [Unreleased]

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
