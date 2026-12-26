# Security

## Report a vulnerability

Report it in private, not in a public issue. Use GitHub's [private vulnerability reporting](https://github.com/kubabureau/sodan/security/advisories/new) (the repository's Security tab, "Report a vulnerability"), or write to bureau@kuba.house. Say what an attacker can do, on which version of the plugin, and how to see it happen.

A fix goes out as a new release. The marketplace serves the plugin from `main`, so the newest release is the only version that gets fixes.

## Threat model

sodan is a plugin for Claude Code: skills, which are instructions a model follows, and three hooks and a set of scripts on Python's standard library. All of it runs on the user's computer, as the user, with the user's rights. sodan has no server, no account and no telemetry.

- **What setup writes.** Its own folder `~/.sodan` (sodan's base, and a Node and kbdd when the computer has none fit); a new or empty folder the user chooses for the user's own base; a line per base in kbdd's list of connected bases; and the lines between `<!-- advisor:begin -->` and `<!-- advisor:end -->` in `~/.claude/CLAUDE.md`. `setup.py plan` prints every change first, and `setup.py apply` makes them. The README lists each place and how to undo it.
- **What the hooks write.** One folder for each session in `~/.sodan/sessions`, and a link to it in the plugin's data folder; and `~/.sodan/deadlines-told.json`, the deadlines and questions that a session was asked to tell today. A decision file quotes the user's words, and stays until its decisions are written and Claude Code has deleted the session's log.
- **What setup downloads.** The Node archive comes from nodejs.org and is checked against a SHA-256 that is pinned in the code (`NODE_SHA256` in `plugin/scripts/setup_node.py`), not fetched beside the archive; each entry of the archive is checked to stay inside its folder before anything is unpacked. kbdd comes from npm at a pinned version (`KBDD_VERSION` in `plugin/scripts/setup.py`); npm checks it against the registry's own integrity hash, and sodan pins no hash of its own for it. Before a kbdd update, setup reads that version's changelog from the package's archive on registry.npmjs.org as text, and unpacks nothing from it.
- **Where else the network is used.** A wrap-up and the journal run `git` and `gh` against the remote of the user's own base, and a wrap-up writes a handover issue only when the user's own rules ask for one. Two panel roles may read web pages with Claude Code's own tools. `scripts/questions.py ask` starts the user's own `claude` with the text of the last decisions, the files given as `--extra` and its own earlier questions; nothing in the plugin runs it by itself. No other code of the plugin opens a connection.
- **The hooks.** They call no model and no network. Every hook catches any error of its own work and exits 0, so a broken plugin does not stop a session. The other side of that rule: a hook that fails says nothing. The digest of the bases is the exception: when it cannot be read, the session is told so, because a deadline may be missing.
- **Paths.** A session id that is not a plain name is refused, so a session's files cannot be put outside `~/.sodan/sessions` through it. A note's recorded path must be relative and stay inside its base.
- **The user's "yes".** The rule that nothing is written before the user's "yes" is an instruction to the model. Claude Code's own permission prompts are what stops a command; sodan's code does not.
- **Notes are read by a model.** A session reads the notes of the connected bases, so a base from a source the user does not trust can carry instructions for the model. Every session, in whatever folder, also starts with the titles of recent decisions and near deadlines of all connected bases, each put on one line and cut at 200 characters. Only a base from a trusted source belongs among the connected bases.

Claude Code and kbdd are separate programs with their own reports: [kbdd](https://github.com/kubabureau/kbdd) for kbdd, Anthropic for Claude Code.
