"""Setup's first steps: git and python3 on PATH, and a Node fit for kbdd, the system's own or one sodan downloads.

kbdd needs Node 22.18 or newer (the `engines` of its package.json). A fit system Node is used as it is, on any system. Otherwise,
on macOS and Linux (x64 and arm64), setup downloads the official archive from nodejs.org, checks it against the SHA-256 pinned
below, and unpacks it into ~/.sodan/runtime, with no installer, no password and nothing changed outside ~/.sodan. On a system with no
pinned archive it downloads nothing: it gives the user the steps to install Node, and the next run checks the result.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import contextlib
import hashlib
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path, PurePosixPath

from kbdd_command import sodan_bin
from setup_machine import Machine
from setup_model import Change, Context, StepFailed

NODE_MINIMUM = (22, 18, 0)
NODE_VERSION = "26.15.1"  # an LTS release (nodejs.org/dist/index.json)
# The archives' SHA-256, from the release's SHASUMS256.txt, pinned here rather than fetched beside the archive: a checksum from the
# archive's own site does not survive a compromise of the site. Each key is the end of an archive's file name, after
# `node-v<version>-`; an archive that is not here is never downloaded. A new NODE_VERSION changes these four lines in the same
# edit; the network test `test_the_pinned_hashes_are_nodejs_orgs` checks them against nodejs.org.
NODE_SHA256 = {
    "darwin-arm64.tar.gz": "61736b6519adcc3142aba5a7cffe0763cd750f96b58a27ea4c95f109d9fe6515",
    "darwin-x64.tar.gz": "e03baed9ebdf74d98987bff133984d3546458ace517fe6669c6e995ff0c61a32",
    "linux-arm64.tar.xz": "47740c479c839dec174bfffccda8207540211c4d33031759fa168472f2fa6420",
    "linux-x64.tar.xz": "382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae",
}
DIST = "https://nodejs.org/dist"
# Python's name of the system -> Node's, with the packing of that system's archive.
SYSTEMS = {"Darwin": "darwin-{arch}.tar.gz", "Linux": "linux-{arch}.tar.xz"}
# Python's name of the processor -> Node's. Linux calls aarch64 the processor that macOS calls arm64.
ARCHES = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64"}
NEEDED = ".".join(map(str, NODE_MINIMUM[:2]))  # "22.18", as the messages say it

# git keeps the user's bases; python3 starts the plugin's hooks and scripts, each by its own `#!/usr/bin/env python3`.
TOOLS = ("git", "python3")
TOOLS_DIALOG = (
    "macOS shows a dialog that offers to install the Command Line Tools: click Install, wait until it finishes, then run setup again. "
    "If no dialog appears, run `xcode-select --install` in Terminal."
)


def runtime(home: Path) -> Path:
    return home / ".sodan" / "runtime"


def node_version(text: str) -> tuple[int, int, int] | None:
    """`v22.18.0` -> (22, 18, 0); None for anything that is not a version."""
    match = re.match(r"v?(\d+)\.(\d+)\.(\d+)", text.strip())
    return (int(match[1]), int(match[2]), int(match[3])) if match else None


def version_of(machine: Machine, node: str) -> tuple[int, int, int] | None:
    try:
        answer = machine.run([node, "--version"], timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return node_version(answer.stdout) if answer.returncode == 0 else None


def fit_node(machine: Machine) -> str | None:
    """The path of a Node at least NODE_MINIMUM: the system's first, then sodan's own; None when neither is fit."""
    system = machine.which("node")
    own = sodan_bin(machine.home) / "node"
    for node in [system, str(own) if own.exists() else None]:
        if node:
            version = version_of(machine, node)
            if version is not None and version >= NODE_MINIMUM:
                return node
    return None


def pinned_archive(machine: Machine) -> str | None:
    """The end of the file name of this machine's Node archive, a key of NODE_SHA256; None where sodan pins no archive."""
    system, processor = machine.platform()
    if system not in SYSTEMS or processor not in ARCHES:
        return None
    archive = SYSTEMS[system].format(arch=ARCHES[processor])
    return archive if archive in NODE_SHA256 else None


def install_by_hand() -> str:
    """The user's steps to a fit Node where setup cannot bring one; the next run finds that Node on PATH and checks its version."""
    return (
        f"Install Node {NEEDED} or newer: from https://nodejs.org/en/download or with the system's package manager. "
        f"Check in a new terminal that `node --version` prints v{NEEDED} or newer, then run setup again."
    )


def no_archive(machine: Machine) -> str:
    system, processor = machine.platform()
    return f"sodan has no Node archive for {system} on {processor}, so it downloads none. {install_by_hand()}"


def install_node(machine: Machine) -> Path:
    """Download, check and unpack Node NODE_VERSION into ~/.sodan/runtime/node-v<version>; ~/.sodan/runtime/node points at it."""
    file = pinned_archive(machine)
    if file is None:
        raise StepFailed(no_archive(machine))
    name = f"node-v{NODE_VERSION}-{file.split('.')[0]}"  # the one folder inside the archive
    root = runtime(machine.home)
    downloads = root / "downloads"
    archive = downloads / f"node-v{NODE_VERSION}-{file}"
    try:
        try:
            machine.download(f"{DIST}/v{NODE_VERSION}/{archive.name}", archive, timeout=900)
        except OSError as e:
            failed = f"Node {NODE_VERSION} could not be downloaded from nodejs.org ({e})."
            raise StepFailed(f"{failed} Check the internet connection and run setup again.") from e
        if sha256(archive) != NODE_SHA256[file]:
            raise StepFailed(
                "The Node archive from nodejs.org does not match its checksum, so it was removed and nothing was unpacked. "
                "Run setup again; if this repeats, something on the network changes the download."
            )
        target = root / f"node-v{NODE_VERSION}"
        try:
            unpack(archive, name, target)
        except tarfile.CompressionError as e:
            # A python3 built without liblzma has no `lzma` module and cannot read .tar.xz, the packing of the Linux archives.
            raise StepFailed(f"This python3 cannot unpack the Node archive ({e}), so nothing was unpacked. {install_by_hand()}") from e
    finally:
        shutil.rmtree(downloads, ignore_errors=True)
    link = root / "node"
    fresh = root / "node.new"
    if fresh.is_symlink() or fresh.exists():
        fresh.unlink()
    os.symlink(target.name, fresh)  # relative, so the folder stays valid if the home moves
    os.replace(fresh, link)  # one step: a session never sees the link missing
    return link


def remove_node(home: Path) -> None:
    """Take back what install_node made: the link and the folder of NODE_VERSION."""
    root = runtime(home)
    with contextlib.suppress(FileNotFoundError):
        (root / "node").unlink()
    shutil.rmtree(root / f"node-v{NODE_VERSION}", ignore_errors=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def unpack(archive: Path, name: str, target: Path) -> None:
    """Unpack the archive's one folder `name` into `target`, whole or not at all.

    Every member is checked first, link targets included: Python 3.9 has no `filter="data"`, and a checksum proves only that the file
    is the one nodejs.org lists, not that unpacking it stays inside ~/.sodan.
    """
    staging = target.parent / ".unpacking"
    shutil.rmtree(staging, ignore_errors=True)
    try:
        with tarfile.open(archive, f"r:{archive.suffix[1:]}") as tar:  # r:gz or r:xz, by the archive's name
            members = tar.getmembers()
            ensure_inside(members, name)
            # Where Python has tarfile's own guard (3.12, and 3.9.17 on), it runs too; the check above is what a 3.9.6 has.
            guard = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
            tar.extractall(staging, members=members, **guard)
        if target.exists():
            shutil.rmtree(target)
        os.rename(staging / name, target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def ensure_inside(members: list[tarfile.TarInfo], name: str) -> None:
    """Refuse the archive if unpacking any member could write or point outside the folder `name`.

    Link targets are read as text, so no path may pass through a link of the archive: a chain such as `b -> ../name`, `up -> b/..`
    reads as inside at every step but lands outside on disk. A link may still point at a link (Node's bin/npm is one); only a path
    that goes on below or above a link is refused.
    """
    links = {PurePosixPath(m.name) for m in members if m.issym()}
    for member in members:
        path = PurePosixPath(member.name)
        inside = not path.is_absolute() and ".." not in path.parts and path.parts[:1] == (name,)
        inside = inside and not any(parent in links for parent in path.parents)
        if inside and (member.issym() or member.islnk()):
            inside = not PurePosixPath(member.linkname).is_absolute() and target_inside(
                path.parent if member.issym() else PurePosixPath(), member.linkname, name, links
            )
        if not inside or not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
            raise StepFailed(f"The Node archive has an entry outside its folder ({member.name}), so nothing was unpacked. Report this to sodan.")


def target_inside(start: PurePosixPath, target: str, name: str, links: set[PurePosixPath]) -> bool:
    """Walk a link's target from `start` one part at a time: it stays under `name` and passes through no link but at its last part."""
    parts = list(start.parts)
    steps = [p for p in PurePosixPath(target).parts if p != "."]
    for index, step in enumerate(steps):
        if step == "..":
            if not parts:
                return False
            parts.pop()
        else:
            parts.append(step)
            if index < len(steps) - 1 and PurePosixPath(*parts) in links:
                return False
        if parts[:1] != [name]:
            return False
    return bool(parts)


def has_tool(machine: Machine, name: str) -> bool:
    path = machine.which(name)
    if path is None:
        return False
    if machine.platform()[0] == "Darwin" and path == f"/usr/bin/{name}":
        # Apple's stub is on every Mac; without the Command Line Tools, running it only opens the install dialog, so ask instead.
        # Only on a Mac: elsewhere /usr/bin/git is git itself, and there is no xcode-select.
        try:
            return machine.run(["xcode-select", "-p"], timeout=15).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    return True


def how_to_install(system: str, missing: list[str]) -> str:
    """The user's steps on a system where setup installs no program itself: it runs no package manager and asks for no password."""
    names = " and ".join(missing)
    if system == "Linux":
        packages = " ".join(missing)
        return (
            f"Install {names} with the system's package manager (on Debian or Ubuntu: `sudo apt install {packages}`; "
            f"on Fedora: `sudo dnf install {packages}`), then run setup again."
        )
    checks = " and ".join(f"`{name} --version`" for name in missing)
    return f"Install {names}, check in a new terminal that {checks} answer{'s' if len(missing) == 1 else ''}, then run setup again."


class Prerequisites:
    """git and python3 on PATH, on any system. The one step the user takes by hand: on a Mac through Apple's dialog, elsewhere with
    the system's own installer."""

    name = "prerequisites"

    def missing(self, ctx: Context) -> list[str]:
        return [name for name in TOOLS if not has_tool(ctx.machine, name)]

    def check(self, ctx: Context) -> Change | None:
        missing = self.missing(ctx)
        if not missing:
            return None
        system, _ = ctx.machine.platform()
        if system == "Darwin":
            return Change(self.name, "Install Apple's Command Line Tools, which bring git and python3", [TOOLS_DIALOG])
        return Change(self.name, f"Install {' and '.join(missing)}", [how_to_install(system, missing)])

    def apply(self, ctx: Context) -> None:
        system, _ = ctx.machine.platform()
        if system != "Darwin":
            raise StepFailed(how_to_install(system, self.missing(ctx)))
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):  # the message below says what to do in Terminal
            ctx.machine.run(["xcode-select", "--install"], timeout=30)
        raise StepFailed(TOOLS_DIALOG)  # setup cannot go on until the user has clicked through the dialog


class Node:
    """A Node fit for kbdd: the system's when it is fit, else sodan's own under ~/.sodan/runtime, where sodan pins an archive."""

    name = "node"

    def check(self, ctx: Context) -> Change | None:
        if fit_node(ctx.machine) is not None:
            return None
        system = ctx.machine.which("node")
        found = version_of(ctx.machine, system) if system else None
        have = f"this computer has Node {'.'.join(map(str, found))}" if found else "this computer has no Node"
        needs = f"kbdd needs Node {NEEDED} or newer; {have}."
        if pinned_archive(ctx.machine) is None:
            return Change(self.name, f"Install Node {NEEDED} or newer", [needs, no_archive(ctx.machine)])
        return Change(
            self.name,
            f"Download Node {NODE_VERSION} from nodejs.org into ~/.sodan/runtime",
            [needs, "The archive is checked against the checksum pinned in sodan before it is unpacked. Nothing outside ~/.sodan changes."],
        )

    def apply(self, ctx: Context) -> None:
        install_node(ctx.machine)
        if fit_node(ctx.machine) is None:
            # Not left in place: kbdd_command.find puts sodan's node first on PATH for kbdd, where a node that cannot start (nodejs.org
            # builds for glibc; Alpine has musl) would shadow the fit Node the user installs next.
            remove_node(ctx.machine.home)
            raise StepFailed(
                f"Node {NODE_VERSION} from nodejs.org does not run on this computer, so it was removed from ~/.sodan/runtime. " + install_by_hand()
            )
