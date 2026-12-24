# sodan — instructions for Claude Code

sodan is a plugin for Claude Code (`plugin/`): skills, hooks and scripts that keep a journal of the user's decisions in the user's own kbdd bases, run setup and the first-day interview, and convene review panels.

kbdd, the knowledge-base tool it relies on, lives in its own repository, [kubabureau/kbdd](https://github.com/kubabureau/kbdd), and is installed from npm as `@kubabureau/kbdd`. Personal, uncommitted instructions go in `CLAUDE.local.md` (git ignores it).

## How to work here

- **Python 3.14+ through `uv`.** The project is pinned by `uv.lock`: run everything with `uv run` (`uv run pytest tests -q`, `uv run ruff check .`, `uv run ruff format --check .`). Plugin scripts are the exception: they run on the standard library of the system's `python3` (3.9 or later), by their own shebang, so a user needs nothing installed for them.
- **Tests first.** Write the failing test, then the code. A new rule or guard is proven by a mutation: break it and see its test go red.
- **The plugin on Python 3.9:** `uv run --python 3.9 --no-project --with pytest --with pyyaml pytest tests/plugin --confcutdir=tests/plugin`.
- **Tests never touch the real machine:** the kbdd registry (`KBDD_HOME` set to a temporary folder), `~/.claude`, `~/.sodan`. No test calls a paid model.
- English for code, comments, commit messages and files. Each file opens with one or two sentences saying what it is for; comments say why, not what. Names come from `CONTEXT.md`; a new domain word goes there first.

- **This repository's base is `sodan-development`.** Its ADRs follow `CONTRIBUTING.md`, Architecture decisions: they describe the plugin, with no session id, quote or person. When wrap-up proposes a decision for this base, write it in that form, or ask the user for another base.

## Git and releases

- GitFlow: `develop` is the default branch. Work goes on `feature/<name>` from `develop`, and its pull request goes into `develop`. `main` takes only `release/X.Y.Z` and `hotfix/X.Y.Z`; after the merge, the merge commit is tagged `vX.Y.Z` and `main` is merged back into `develop`.
- Conventional Commits, one logical change per commit.
- Pull requests are written the way a maintainer writes them: plain title, a few short paragraphs on what was wrong, what changed and how it was checked; no templates or filler.
- A release raises the version in `plugin/.claude-plugin/plugin.json`, `pyproject.toml` and `CHANGELOG.md` together (`tests/test_release.py`); see `CONTRIBUTING.md`. Users get the plugin from `main` through the [kubabureau/claude-plugins](https://github.com/kubabureau/claude-plugins) marketplace, and Claude Code updates it only when the version changes.

## Module layout

```
plugin/
├── .claude-plugin/plugin.json   the plugin's name and version
├── skills/                      setup, interview, wrap-up, journal, panel
├── hooks/                       session start and end, subagent stop
├── agents/                      the panel's role files
├── scripts/                     standard-library scripts the skills and hooks run:
│                                decisions and journal, kbdd client and launcher,
│                                section headings, the starter base, setup's steps
├── base/                        sodan's own kbdd base, connected read-only
└── starter/                     the template of a user's first base
```

`docs/architecture.md` has the plugin's structure and the reason behind each dependency; a change that moves the architecture updates it in the same change.

## Commitments

1. **The plugin never writes a user's base without the user's "yes".** Every skill works without hooks; a hook is a safety net, never the only path.
