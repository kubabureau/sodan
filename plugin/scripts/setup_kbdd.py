"""Setup's kbdd step: kbdd at the pinned version, installed with npm, and what the update changes for the user's bases.

kbdd's CHANGELOG.md has one `### Bases` section per version, written for an installer: `None.`, or one line per item labelled red
(a base that passed `kbdd check` fails it; the item says the migration), opt-in or eased. The plan shows these items between the
installed version and the pin, read from the pinned package on npm, so the user sees them before saying yes.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import json
import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

import kbdd_command
from kbdd_client import KbddUnavailable
from setup_machine import Machine
from setup_model import Change, Context, StepFailed
from setup_node import fit_node

# kbdd's name on npm. npm refused the bare `kbdd` as too like the package `add`; the command it installs is still `kbdd`.
KBDD_PACKAGE = "@kubabureau/kbdd"
# npm's own address of a published package's archive; a scoped package's file name drops the scope (`npm view <pkg> dist.tarball`).
REGISTRY = f"https://registry.npmjs.org/{KBDD_PACKAGE}/-/kbdd-{{version}}.tgz"
PREFIX_SHOWN = "~/.sodan/runtime/kbdd"  # kbdd_command.sodan_prefix, as the plan shows it


def version_key(version: str) -> tuple[int, ...]:
    """`0.5.0` -> (0, 5, 0); a suffix such as `-rc.1` is ignored."""
    match = re.match(r"v?(\d+(?:\.\d+)*)", version.strip())
    return tuple(int(part) for part in match[1].split(".")) if match else ()


def installed_version(machine: Machine, kbdd: list[str], env: dict[str, str] | None = None) -> str | None:
    """The installed kbdd's version; None when there is no kbdd, or it cannot say.

    Read from the package.json of the package the launcher belongs to, not from `kbdd --version`: kbdd has no such flag (0.5.0 prints
    its usage), and the file costs no process. A launcher of the user's own (a wrapper script) has no package above it; then the
    version is the one kbdd's MCP server gives in its handshake, which costs one start of kbdd.
    """
    launcher = machine.which(kbdd[0]) if os.sep not in kbdd[0] else kbdd[0]
    if launcher is None or not os.path.exists(launcher):
        return None
    return package_version(Path(os.path.realpath(launcher))) or server_version(machine, kbdd, env)


def package_version(launcher: Path) -> str | None:
    # The launcher resolves into the package (npm's bin/kbdd -> lib/node_modules/@kubabureau/kbdd/shell/cli.ts; with `npm link`,
    # into the checkout), so the first package.json above it is kbdd's.
    for folder in launcher.parents:
        manifest = folder / "package.json"
        if manifest.is_file():
            try:
                package = json.loads(manifest.read_text())
            except (OSError, ValueError):
                return None
            return package.get("version") if package.get("name") == KBDD_PACKAGE else None
    return None


def server_version(machine: Machine, kbdd: list[str], env: dict[str, str] | None) -> str | None:
    try:
        with machine.open_mcp([*kbdd, "mcp"], env=env or None, timeout=30) as mcp:
            return mcp.server_version
    except (KbddUnavailable, ValueError):  # ValueError: a launcher that is not kbdd and answers no JSON
        return None


def bases_changes(changelog: str, installed: str | None, target: str) -> list[str]:
    """The `### Bases` items of every version after `installed` up to `target`, newest first, each prefixed by its version."""
    items = []
    for version, body in versions(changelog):
        key = version_key(version)
        if key > version_key(target) or (installed is not None and key <= version_key(installed)):
            continue
        section = re.search(r"^### Bases[ \t]*\n(.*?)(?=^##|\Z)", body, re.MULTILINE | re.DOTALL)
        if section is None:
            items.append(f"{version}: the changelog has no `### Bases` section for this version")
            continue
        items.extend(f"{version}: {line[2:].strip()}" for line in section[1].splitlines() if line.startswith("- "))
    return sorted(items, key=lambda item: version_key(item.split(":", 1)[0]), reverse=True)  # stable: the file's order within a version


def versions(changelog: str) -> list[tuple[str, str]]:
    """Each `## [x.y.z]` heading's version and the text up to the next one."""
    parts = re.split(r"^## \[([^\]]+)\][^\n]*\n", changelog, flags=re.MULTILINE)
    return list(zip(parts[1::2], parts[2::2]))


def fetch_changelog(machine: Machine, version: str) -> str | None:
    """CHANGELOG.md of kbdd `version` as published on npm; None when it cannot be read (not published, no network)."""
    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "kbdd.tgz"
        try:
            machine.download(REGISTRY.format(version=version), archive, timeout=60)
            with tarfile.open(archive, "r:gz") as tar:
                member = tar.extractfile("package/CHANGELOG.md")
                return member.read().decode() if member else None
        except (OSError, tarfile.TarError, KeyError, UnicodeDecodeError):
            return None


def no_npm(node: str) -> str:
    return (
        f"The Node at {node} has no npm beside it, and kbdd is installed with npm. "
        "Install npm with the system's package manager, then run setup again."
    )


def npm_is_missing(machine: Machine, node: str) -> bool:
    """Whether the Node has no npm beside it, asked as apply would learn it: by running npm, through the machine.

    A system Node may come without npm: the `nodejs` package of Arch and of Alpine brings none, and npm is its own package. Only a
    file that is not there counts; an npm that is there and fails is apply's to show, with npm's own words.
    """
    try:
        machine.run([str(Path(node).parent / "npm"), "--version"], timeout=30)
    except FileNotFoundError:
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False  # there, and it did not run
    return False


class Kbdd:
    """kbdd at `version` or newer; a newer kbdd is the user's own choice and stays."""

    name = "kbdd"

    def __init__(self, version: str) -> None:
        self.version = version

    def check(self, ctx: Context) -> Change | None:
        found = kbdd_command.find(ctx.machine.home, ctx.machine.which)
        installed = installed_version(ctx.machine, *found) if found else None
        if found and installed:
            ctx.kbdd, ctx.kbdd_env = found
            ctx.kbdd_outdated = version_key(installed) < version_key(self.version)
            if not ctx.kbdd_outdated:
                return None
        work = f"update kbdd {installed} to {self.version}" if installed else f"install kbdd {self.version}"
        # With no fit Node yet, the Node step comes first: sodan's own Node brings npm, and a Node the user installs meets this check
        # on the next plan.
        node = fit_node(ctx.machine)
        if node is not None and npm_is_missing(ctx.machine, node):
            # Said in the plan, before the user's "yes": apply would stop here, with the steps before it already done.
            return Change(self.name, f"Install npm, which setup needs to {work}", [no_npm(node)])
        where = f"npm installs it into {PREFIX_SHOWN}, sodan's own folder; nothing outside ~/.sodan changes."
        if not installed:
            return Change(self.name, f"Install kbdd {self.version}", [where])
        changelog = fetch_changelog(ctx.machine, self.version)
        if changelog is None:
            details = [f"kbdd {self.version}'s changelog could not be read from npm, so what the update changes for your bases is not shown."]
        else:
            items = bases_changes(changelog, installed, self.version)
            details = ["What it changes for your bases (kbdd's changelog, `### Bases`):", *items] if items else ["Nothing changes for your bases."]
        if Path(found[0][0]).parent != kbdd_command.sodan_prefix(ctx.machine.home) / "bin":
            where += f" sodan uses that kbdd from then on; the kbdd {installed} you have stays as it is."
        return Change(self.name, f"Update kbdd {installed} to {self.version}", [where, *details])

    def apply(self, ctx: Context) -> None:
        node = fit_node(ctx.machine)
        if node is None:
            raise StepFailed("There is no Node 22.18 or newer to install kbdd with. Run setup again from the start.")
        npm = Path(node).parent / "npm"
        prefix = kbdd_command.sodan_prefix(ctx.machine.home)
        env = {
            # npm's launcher starts with `#!/usr/bin/env node`, so the node it belongs to goes first on PATH.
            "PATH": f"{Path(node).parent}{os.pathsep}{os.environ.get('PATH', '')}",
            # sodan's prefix, whichever Node runs npm: a system Node's own prefix may be root's (/usr/local) or another tool's tree
            # (Homebrew, mise, nvm). The variable as well as the flag, so a `prefix=` in the user's ~/.npmrc cannot move it.
            "npm_config_prefix": str(prefix),
            "npm_config_cache": str(prefix.parent / "npm-cache"),  # npm's cache and logs, else in ~/.npm
        }
        try:
            answer = ctx.machine.run([str(npm), "i", "-g", "--prefix", str(prefix), f"{KBDD_PACKAGE}@{self.version}"], env=env, timeout=600)
        except FileNotFoundError as e:
            raise StepFailed(no_npm(node)) from e  # the plan says it too; here npm went missing after the plan, or apply ran alone
        except (OSError, subprocess.TimeoutExpired) as e:
            raise StepFailed(f"npm could not install kbdd {self.version} ({e}). Run setup again.") from e
        if answer.returncode != 0:
            said = answer.stderr + answer.stdout
            if "E404" in said or "ETARGET" in said:
                # E404: npm has no package of this name; ETARGET: the package without this version. kbdd is on npm, so the plugin's
                # pin or name is wrong, and only a newer plugin fixes it.
                raise StepFailed(
                    f"npm has no {KBDD_PACKAGE} {self.version}. sodan's pin of kbdd is wrong: update the sodan plugin, then run setup again."
                )
            last = next((line for line in reversed(said.splitlines()) if line.strip()), "no message")
            raise StepFailed(f"npm could not install kbdd {self.version}: {last.strip()}")
        found = kbdd_command.find(ctx.machine.home, ctx.machine.which)
        installed = installed_version(ctx.machine, *found) if found else None
        if not found or not installed or version_key(installed) < version_key(self.version):
            # npm said yes, yet sodan's prefix holds no kbdd at the pin: npm put it elsewhere, or the version is not the one asked for.
            have = f"finds kbdd {installed}" if installed else "finds no kbdd"
            raise StepFailed(f"npm installed kbdd {self.version}, but sodan {have} in {PREFIX_SHOWN}. Run setup again.")
        ctx.kbdd, ctx.kbdd_env = found
        ctx.kbdd_outdated = False
