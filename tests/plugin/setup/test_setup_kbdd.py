"""kbdd at the pinned version: what is installed, what the update changes for bases (kbdd's changelog), and npm's install."""

from __future__ import annotations

import io
import json
import os
import subprocess
import tarfile
from pathlib import Path

import pytest
from setup_kbdd import Kbdd, bases_changes, installed_version
from setup_model import Answers, Context, StepFailed

from .fake_machine import FakeMachine, done

# The form of kbdd's CHANGELOG.md: every version has one `### Bases` section, `None.` or one line per item (see its header).
CHANGELOG = """# Changelog

What changed in each version of kbdd, newest first.

## [0.5.0] - 2026-12-19

### Bases

- **eased:** `language:` may be any BCP 47 tag.
- **opt-in:** the connections base may list read-only connections.

### Added

Something for people.

## [0.4.0] - 2026-12-18

### Added

The section `### Bases` comes after the others here, as in kbdd's own 0.4.0.

### Bases

None.

## [0.3.0] - 2026-12-18

### Bases

- **red:** a link with a backslash is no longer a link. Migration: remove the backslash.
"""

PIN = "0.5.0"
# Written out, not built from KBDD_PACKAGE, so a wrong constant fails here: `npm view @kubabureau/kbdd dist.tarball`.
REGISTRY = f"https://registry.npmjs.org/@kubabureau/kbdd/-/kbdd-{PIN}.tgz"


# --- the changelog --------------------------------------------------------------------------------------------------------


def test_bases_changes_lists_every_version_after_the_installed_one_newest_first():
    assert bases_changes(CHANGELOG, "0.2.0", "0.5.0") == [
        "0.5.0: **eased:** `language:` may be any BCP 47 tag.",
        "0.5.0: **opt-in:** the connections base may list read-only connections.",
        "0.3.0: **red:** a link with a backslash is no longer a link. Migration: remove the backslash.",
    ]


def test_bases_changes_stops_at_the_installed_version_and_skips_none():
    assert bases_changes(CHANGELOG, "0.3.0", "0.4.0") == []
    assert [item[:5] for item in bases_changes(CHANGELOG, "0.3.0", "0.5.0")] == ["0.5.0", "0.5.0"]


def test_a_version_without_a_bases_section_is_named_not_hidden():
    changelog = "# Changelog\n\n## [0.6.0] - 2027-01-01\n\n### Added\n\nA thing.\n"
    assert bases_changes(changelog, "0.5.0", "0.6.0") == ["0.6.0: the changelog has no `### Bases` section for this version"]


# --- what is installed ----------------------------------------------------------------------------------------------------


def kbdd_package(folder: Path, version: str) -> Path:
    """kbdd as npm installs it: the scoped package with its launcher shell/cli.ts, and bin/kbdd, a link to the launcher."""
    package = folder / "lib" / "node_modules" / "@kubabureau" / "kbdd"
    (package / "shell").mkdir(parents=True)
    manifest = {"name": "@kubabureau/kbdd", "version": version, "bin": {"kbdd": "shell/cli.ts"}}
    (package / "package.json").write_text(json.dumps(manifest))
    launcher = package / "shell" / "cli.ts"
    launcher.write_text("#!/usr/bin/env node\n")
    launcher.chmod(0o755)
    (folder / "bin").mkdir(parents=True, exist_ok=True)
    os.symlink("../lib/node_modules/@kubabureau/kbdd/shell/cli.ts", folder / "bin" / "kbdd")
    return folder / "bin" / "kbdd"


def test_installed_version_reads_the_package_beside_the_launcher(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs["kbdd"] = str(kbdd_package(tmp_path / "usr", "0.4.0"))
    assert installed_version(machine, ["kbdd"]) == "0.4.0"
    assert installed_version(machine, [str(tmp_path / "usr" / "bin" / "kbdd")]) == "0.4.0"


def test_installed_version_reads_an_npm_link_to_a_checkout(tmp_path):
    # `npm link` in a kbdd checkout: bin/kbdd -> lib/node_modules/kbdd -> the checkout, whose package.json has the scoped name.
    checkout = tmp_path / "src" / "kbdd"
    (checkout / "shell").mkdir(parents=True)
    (checkout / "package.json").write_text(json.dumps({"name": "@kubabureau/kbdd", "version": "0.7.3"}))
    (checkout / "shell" / "kbdd.js").write_text("#!/usr/bin/env node\n")
    modules = tmp_path / "usr" / "lib" / "node_modules"
    modules.mkdir(parents=True)
    os.symlink(checkout, modules / "kbdd")
    (tmp_path / "usr" / "bin").mkdir()
    os.symlink("../lib/node_modules/kbdd/shell/kbdd.js", tmp_path / "usr" / "bin" / "kbdd")
    machine = FakeMachine(tmp_path)
    machine.server_version = "9.9.9"  # not asked: the package.json answers
    assert installed_version(machine, [str(tmp_path / "usr" / "bin" / "kbdd")]) == "0.7.3"
    assert machine.mcp_opens == []


def test_a_package_of_another_name_above_the_launcher_is_not_kbdd(tmp_path):
    folder = tmp_path / "tool"
    (folder / "bin").mkdir(parents=True)
    (folder / "package.json").write_text(json.dumps({"name": "kbdd-wrapper", "version": "1.0.0"}))
    (folder / "bin" / "kbdd").write_text("#!/bin/sh\n")
    machine = FakeMachine(tmp_path)
    machine.server_version = "0.6.0"
    assert installed_version(machine, [str(folder / "bin" / "kbdd")]) == "0.6.0"


def test_installed_version_of_no_kbdd_is_none(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.server_version = "0.5.0"
    assert installed_version(machine, ["kbdd"]) is None
    assert machine.mcp_opens == []


def wrapper(folder: Path) -> Path:
    """A launcher of the user's own, such as `exec node ~/src/kbdd/shell/cli.ts "$@"`: no kbdd package above it."""
    folder.mkdir(parents=True)
    (folder / "kbdd").write_text('#!/bin/sh\nexec node "$HOME/src/kbdd/shell/cli.ts" "$@"\n')
    return folder / "kbdd"


def test_installed_version_of_a_wrapper_is_what_kbdds_server_says(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs["kbdd"] = str(wrapper(tmp_path / "bin"))
    machine.server_version = "0.6.0"
    assert installed_version(machine, [machine.programs["kbdd"]], {"PATH": "/x"}) == "0.6.0"
    assert machine.mcp_opens == [([machine.programs["kbdd"], "mcp"], {"PATH": "/x"})]


def test_installed_version_of_a_wrapper_whose_server_gives_none_is_none(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs["kbdd"] = str(wrapper(tmp_path / "bin"))
    machine.server_version = None
    assert installed_version(machine, ["kbdd"]) is None


def test_a_wrapper_at_the_pin_is_left_alone(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs["kbdd"] = str(wrapper(tmp_path / "bin"))
    machine.server_version = PIN
    assert Kbdd(PIN).check(context(machine)) is None


# --- the step -------------------------------------------------------------------------------------------------------------


def context(machine: FakeMachine) -> Context:
    return Context(machine, Path("/plugin"), Answers(machine.home / "me"))


def package_tarball(changelog: str) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        body = changelog.encode()
        info = tarfile.TarInfo("package/CHANGELOG.md")
        info.size = len(body)
        tar.addfile(info, io.BytesIO(body))
    return buffer.getvalue()


def machine_with_kbdd(tmp_path: Path, version: str) -> FakeMachine:
    machine = FakeMachine(tmp_path)
    machine.programs["kbdd"] = str(kbdd_package(tmp_path / "usr", version))
    return machine


def test_older_kbdd_plans_the_update_with_its_bases_changes(tmp_path):
    machine = machine_with_kbdd(tmp_path, "0.4.0")
    machine.files[REGISTRY] = package_tarball(CHANGELOG)
    ctx = context(machine)
    change = Kbdd(PIN).check(ctx)
    assert change is not None and change.summary == "Update kbdd 0.4.0 to 0.5.0"
    assert "0.5.0: **eased:** `language:` may be any BCP 47 tag." in change.details
    # Later steps read the bases with it, so the plan is about the user's real registry; they never change anything with it.
    assert (ctx.kbdd, ctx.kbdd_outdated) == ([machine.programs["kbdd"]], True)


def test_older_kbdd_whose_changelog_cannot_be_read_says_so(tmp_path):
    change = Kbdd(PIN).check(context(machine_with_kbdd(tmp_path, "0.4.0")))
    assert change is not None and any("could not be read" in line for line in change.details)


def test_kbdd_at_the_pin_is_done_and_known_to_later_steps(tmp_path):
    machine = machine_with_kbdd(tmp_path, PIN)
    ctx = context(machine)
    assert Kbdd(PIN).check(ctx) is None
    assert (ctx.kbdd, ctx.kbdd_env) == ([machine.programs["kbdd"]], {})


def test_newer_kbdd_is_left_alone(tmp_path):
    machine = machine_with_kbdd(tmp_path, "0.6.1")
    ctx = context(machine)
    assert Kbdd(PIN).check(ctx) is None
    assert ctx.kbdd == [machine.programs["kbdd"]]
    assert machine.runs == [] and machine.downloads == []


def test_no_kbdd_plans_the_install_without_a_changelog(tmp_path):
    machine = FakeMachine(tmp_path)
    change = Kbdd(PIN).check(context(machine))
    assert change is not None and change.summary == "Install kbdd 0.5.0"
    assert machine.downloads == []


def sodan_node(machine: FakeMachine) -> Path:
    """Sodan's own Node under the fake home: `node --version` answers, and npm sits beside it."""
    bin_dir = machine.home / ".sodan" / "runtime" / "node" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "node").write_text("")
    machine.on([str(bin_dir / "node"), "--version"], done(stdout="v26.15.1\n"))
    return bin_dir


def sodan_prefix(machine: FakeMachine) -> Path:
    return machine.home / ".sodan" / "runtime" / "kbdd"


def npm_installs_into(machine: FakeMachine, npm: Path, version: str = PIN) -> None:
    """npm answers `i -g --prefix P` by putting the package under P, as npm does."""

    def install(args, env):
        kbdd_package(Path(args[args.index("--prefix") + 1]), version)
        return done(args)

    machine.on([str(npm), "i", "-g"], install)


def test_apply_installs_into_sodans_prefix_with_the_npm_beside_sodans_node(tmp_path):
    machine = FakeMachine(tmp_path)
    bin_dir = sodan_node(machine)
    npm_installs_into(machine, bin_dir / "npm")
    ctx = context(machine)
    Kbdd(PIN).apply(ctx)
    args, env = machine.runs[-1]
    prefix = sodan_prefix(machine)
    assert args == [str(bin_dir / "npm"), "i", "-g", "--prefix", str(prefix), f"@kubabureau/kbdd@{PIN}"]
    assert env["PATH"].startswith(f"{bin_dir}{os.pathsep}")  # npm's own launcher needs that node
    assert env["npm_config_prefix"] == str(prefix)  # a `prefix=` in the user's ~/.npmrc does not move it
    assert env["npm_config_cache"].startswith(str(machine.home / ".sodan" / "runtime"))  # nor does npm's cache go to ~/.npm
    assert ctx.kbdd == [str(prefix / "bin" / "kbdd")]
    assert ctx.kbdd_outdated is False


def test_apply_with_a_fit_system_node_still_installs_into_sodans_prefix(tmp_path):
    # npm i -g with a system Node would write into that Node's own tree: /usr/local (root's) or Homebrew's, mise's, nvm's.
    machine = FakeMachine(tmp_path)
    machine.programs["node"] = "/usr/local/bin/node"
    machine.on(["/usr/local/bin/node", "--version"], done(stdout="v24.11.0\n"))
    npm_installs_into(machine, Path("/usr/local/bin/npm"))
    ctx = context(machine)
    Kbdd(PIN).apply(ctx)
    args, env = machine.runs[-1]
    assert args[:5] == ["/usr/local/bin/npm", "i", "-g", "--prefix", str(sodan_prefix(machine))]
    assert ctx.kbdd == [str(sodan_prefix(machine) / "bin" / "kbdd")]


def node_without_npm(tmp_path: Path) -> FakeMachine:
    """A fit system Node with no npm beside it: the fake machine has no /usr/bin/npm to run."""
    machine = FakeMachine(tmp_path, system=("Linux", "x86_64"))
    machine.programs["node"] = "/usr/bin/node"
    machine.on(["/usr/bin/node", "--version"], done(stdout="v24.11.0\n"))
    return machine


NO_NPM = (
    "The Node at /usr/bin/node has no npm beside it, and kbdd is installed with npm. "
    "Install npm with the system's package manager, then run setup again."
)


def test_a_system_node_without_npm_says_to_install_npm(tmp_path):
    # The `nodejs` package of Arch and of Alpine brings no npm: npm is a package of its own there.
    with pytest.raises(StepFailed) as failure:
        Kbdd(PIN).apply(context(node_without_npm(tmp_path)))
    assert str(failure.value) == NO_NPM


def test_the_plan_names_a_missing_npm_before_the_users_yes(tmp_path):
    # The computer of the test above, at plan time: the user learns of npm from the plan, not from an apply that stops half-way.
    change = Kbdd(PIN).check(context(node_without_npm(tmp_path)))
    assert change is not None and change.summary == "Install npm, which setup needs to install kbdd 0.5.0"
    assert change.details == [NO_NPM]


def test_the_plan_of_an_update_names_a_missing_npm_and_reads_no_changelog(tmp_path):
    machine = node_without_npm(tmp_path)
    machine.programs["kbdd"] = str(kbdd_package(tmp_path / "usr", "0.4.0"))
    machine.files[REGISTRY] = package_tarball(CHANGELOG)
    ctx = context(machine)
    change = Kbdd(PIN).check(ctx)
    assert change is not None and change.summary == "Install npm, which setup needs to update kbdd 0.4.0 to 0.5.0"
    assert change.details == [NO_NPM]
    assert machine.downloads == []  # the update's changes for the bases come with the plan that can be applied
    assert (ctx.kbdd, ctx.kbdd_outdated) == ([machine.programs["kbdd"]], True)  # later steps still read the bases with the older kbdd


def test_the_plan_with_npm_beside_the_node_is_the_install(tmp_path):
    machine = node_without_npm(tmp_path)
    machine.on(["/usr/bin/npm", "--version"], done(stdout="11.6.2\n"))
    change = Kbdd(PIN).check(context(machine))
    assert change is not None and change.summary == "Install kbdd 0.5.0"
    assert not any("no npm" in line for line in change.details)


def test_an_npm_that_is_there_and_fails_is_not_called_missing(tmp_path):
    # Only a file that is not there is "no npm"; what a broken npm says is apply's to show, with npm's own last line.
    machine = node_without_npm(tmp_path)
    machine.on(["/usr/bin/npm", "--version"], done(returncode=1, stderr="npm error\n"))
    change = Kbdd(PIN).check(context(machine))
    assert change is not None and change.summary == "Install kbdd 0.5.0"


@pytest.mark.parametrize("failure", [PermissionError("npm"), subprocess.TimeoutExpired("npm", 30)])
def test_an_npm_that_does_not_run_is_not_called_missing(tmp_path, failure):
    def fails(args, env):
        raise failure

    machine = node_without_npm(tmp_path)
    machine.on(["/usr/bin/npm", "--version"], fails)
    change = Kbdd(PIN).check(context(machine))
    assert change is not None and change.summary == "Install kbdd 0.5.0"


def test_without_a_fit_node_the_plan_asks_for_no_npm(tmp_path):
    # The Node step comes first: Sodan's own Node brings npm, and a Node the user installs is checked by the next plan.
    machine = FakeMachine(tmp_path)
    change = Kbdd(PIN).check(context(machine))
    assert change is not None and change.summary == "Install kbdd 0.5.0"
    assert machine.runs == []


def test_a_kbdd_at_the_pin_asks_for_no_npm(tmp_path):
    machine = node_without_npm(tmp_path)
    machine.programs["kbdd"] = str(kbdd_package(tmp_path / "usr", PIN))
    assert Kbdd(PIN).check(context(machine)) is None
    assert not any("npm" in args[0] for args, _ in machine.runs)


def test_update_of_an_older_kbdd_on_path_installs_sodans_own_and_uses_it(tmp_path):
    machine = machine_with_kbdd(tmp_path, "0.4.0")
    bin_dir = sodan_node(machine)
    npm_installs_into(machine, bin_dir / "npm")
    ctx = context(machine)
    Kbdd(PIN).apply(ctx)
    assert ctx.kbdd == [str(sodan_prefix(machine) / "bin" / "kbdd")]
    assert Kbdd(PIN).check(ctx) is None


def test_the_plan_says_where_kbdd_goes(tmp_path):
    change = Kbdd(PIN).check(context(FakeMachine(tmp_path)))
    assert any("~/.sodan/runtime/kbdd" in line for line in change.details)
    update = Kbdd(PIN).check(context(machine_with_kbdd(tmp_path / "old", "0.4.0")))
    assert any("~/.sodan/runtime/kbdd" in line for line in update.details)


NPM_NOT_FOUND = [
    "npm error code E404\nnpm error 404 Not Found - GET https://registry.npmjs.org/@kubabureau%2fkbdd - Not found\n",  # npm 11
    "npm error code ETARGET\nnpm error notarget No matching version found for @kubabureau/kbdd@0.5.0.\n",
]


@pytest.mark.parametrize("not_found", NPM_NOT_FOUND, ids=["no package", "no such version"])
def test_version_not_on_npm_fails_plainly(tmp_path, not_found):
    machine = FakeMachine(tmp_path)
    bin_dir = sodan_node(machine)
    machine.on([str(bin_dir / "npm")], done(returncode=1, stderr=not_found))
    with pytest.raises(StepFailed) as failure:
        Kbdd(PIN).apply(context(machine))
    assert str(failure.value) == (f"npm has no @kubabureau/kbdd {PIN}. Sodan's pin of kbdd is wrong: update the Sodan plugin, then run setup again.")


def test_other_npm_failure_shows_npms_last_line(tmp_path):
    machine = FakeMachine(tmp_path)
    bin_dir = sodan_node(machine)
    machine.on([str(bin_dir / "npm")], done(returncode=1, stderr="npm error code EACCES\nnpm error permission denied\n"))
    with pytest.raises(StepFailed, match="permission denied"):
        Kbdd(PIN).apply(context(machine))


def test_apply_without_a_fit_node_fails_plainly(tmp_path):
    with pytest.raises(StepFailed, match="Node"):
        Kbdd(PIN).apply(context(FakeMachine(tmp_path)))
