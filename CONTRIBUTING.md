# Contributing

Sodan follows GitFlow. Work happens on a `feature/<name>` branch from `develop`, and its pull request goes into `develop`. `main` takes only `release/X.Y.Z` and `hotfix/X.Y.Z` branches. Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/).

## Tests

Install the dependencies with [uv](https://docs.astral.sh/uv/): `uv sync` installs exactly the versions in `uv.lock`. Then:

```bash
uv run pytest tests -q
uv run ruff check .
uv run ruff format --check .
```

The plugin's scripts and hooks use only the standard library and run on the `python3` of the machine, from Python 3.9 on, the `python3` of a stock macOS. Run the plugin's tests on 3.9 too:

```bash
uv run --python 3.9 --no-project --with pytest --with pyyaml pytest tests/plugin --confcutdir=tests/plugin
```

CI (`.github/workflows/ci.yml`) runs these four commands on Ubuntu for every pull request into `develop` or `main`, and on macOS too for a pull request into `main`. So run them on a Mac before a change that touches paths, processes or `python3`, if you have one: otherwise an error seen only there shows at the release. It installs kbdd at the version Sodan pins, so the tests that need kbdd run there and are not skipped.

Tests never touch the real machine: kbdd's registry is a temporary folder (`KBDD_HOME`), and nothing writes to `~/.claude` or `~/.sodan`. A test marked `network` reaches a public site and is off by default (`uv run pytest tests -m network`).

To try a change in Claude Code, start it with `claude --plugin-dir <clone>/plugin`: the session loads the clone's plugin in place of the installed one, and `/reload-plugins` picks up a change.

## Architecture decisions

A choice in how the plugin is built is recorded as an ADR in `docs/adr/<YYYY-MM-DD>-<slug>.md`, with `type: adr`, `status` and `updated` in its frontmatter, and the sections Context, Decision and Consequences. It describes the plugin, in the present tense: the options weighed and why this one, not who decided it or in which conversation. A replaced ADR is not deleted; it gets `status: superseded` and a section Closed by that names the ADR that replaced it. Decisions about your own work belong in your own bases, not here.

## Releasing

Users get the plugin from the `main` branch through the [kubabureau/claude-plugins](https://github.com/kubabureau/claude-plugins) marketplace, and Claude Code updates an installed plugin only when its version changes. So every release raises the version.

1. On a branch `release/X.Y.Z` from `develop`, move the `[Unreleased]` notes in `CHANGELOG.md` under a new `## [X.Y.Z] - <date>` heading.
2. Set `X.Y.Z` as `version` in `plugin/.claude-plugin/plugin.json` and in `pyproject.toml`. `tests/test_release.py` fails until all three agree.
3. Open a pull request into `main`. After the merge, tag the merge commit `vX.Y.Z` and merge `main` back into `develop`.

If the release needs a newer kbdd, raise `KBDD_VERSION` in `plugin/scripts/setup.py` in the same release.
