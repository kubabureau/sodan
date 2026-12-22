"""Prerequisites and Node: git and python3 on any system, and a Node fit for kbdd, the system's or one Sodan downloads, checks and unpacks itself."""

from __future__ import annotations

import hashlib
import io
import tarfile
import urllib.request
from pathlib import Path

import pytest
import setup_node
from setup_model import Answers, Context, StepFailed
from setup_node import NODE_VERSION, Node, Prerequisites, fit_node, install_node, node_version

from .fake_machine import FakeMachine, done

DIST = f"https://nodejs.org/dist/v{NODE_VERSION}"


def context(machine: FakeMachine) -> Context:
    return Context(machine, Path("/plugin"), Answers(machine.home / "Documents" / "Sodan" / "me"))


def node_archive(name: str, extra: tarfile.TarInfo | None = None) -> bytes:
    """A small stand-in for Node's archive: bin/node, and bin/npm as the symbolic link the real archive has."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        body = b"#!/bin/sh\necho v" + NODE_VERSION.encode() + b"\n"
        info = tarfile.TarInfo(f"{name}/bin/node")
        info.size, info.mode = len(body), 0o755
        tar.addfile(info, io.BytesIO(body))
        link = tarfile.TarInfo(f"{name}/bin/npm")
        link.type, link.linkname = tarfile.SYMTYPE, "../lib/node_modules/npm/bin/npm-cli.js"
        tar.addfile(link)
        if extra is not None:
            tar.addfile(extra, io.BytesIO(b"x" * extra.size))
    return buffer.getvalue()


def serve_node(machine: FakeMachine, arch: str = "arm64", archive: bytes | None = None, checksum: str | None = None) -> str:
    name = f"node-v{NODE_VERSION}-darwin-{arch}"
    archive = archive if archive is not None else node_archive(name)
    # The pin in the code is what the download must match; the fake archive's own digest stands in for it.
    setup_node.NODE_SHA256[arch] = checksum or hashlib.sha256(archive).hexdigest()
    machine.files[f"{DIST}/{name}.tar.gz"] = archive
    return name


@pytest.fixture(autouse=True)
def pinned_hashes(monkeypatch):
    """Each test pins its own fake archive's digest, and the real pins come back afterwards."""
    monkeypatch.setattr(setup_node, "NODE_SHA256", dict(setup_node.NODE_SHA256))


def runtime(home: Path) -> Path:
    return home / ".sodan" / "runtime"


def left_in_runtime(home: Path) -> list[str]:
    return sorted(p.name for p in runtime(home).iterdir()) if runtime(home).exists() else []


# --- versions -----------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("text", "fits"), [("v22.17.1", False), ("v22.18.0", True), ("v24.1.0", True), ("v8.0.0", False)])
def test_version_parsing_against_the_minimum(text, fits):
    assert (node_version(text) >= setup_node.NODE_MINIMUM) is fits


def test_unreadable_version_is_none():
    assert node_version("node: command not found") is None


def test_fit_system_node_is_used_as_it_is(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs["node"] = "/usr/local/bin/node"
    machine.on(["/usr/local/bin/node", "--version"], done(stdout="v24.11.0\n"))
    assert fit_node(machine) == "/usr/local/bin/node"
    assert Node().check(context(machine)) is None


def test_old_system_node_falls_back_to_sodans_own(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs["node"] = "/usr/local/bin/node"
    machine.on(["/usr/local/bin/node", "--version"], done(stdout="v22.17.1\n"))
    assert fit_node(machine) is None
    own = runtime(tmp_path) / "node" / "bin" / "node"
    own.parent.mkdir(parents=True)
    own.write_text("")
    machine.on([str(own), "--version"], done(stdout=f"v{NODE_VERSION}\n"))
    assert fit_node(machine) == str(own)


def test_no_fit_node_plans_the_download(tmp_path):
    machine = FakeMachine(tmp_path)
    change = Node().check(context(machine))
    assert change is not None and NODE_VERSION in change.summary
    assert any("checksum pinned in Sodan" in line for line in change.details)


# --- the download -------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("arch", "archive"), [("arm64", "darwin-arm64"), ("x86_64", "darwin-x64")])
def test_arch_picks_the_archive(tmp_path, arch, archive):
    machine = FakeMachine(tmp_path, system=("Darwin", arch))
    serve_node(machine, arch=archive.split("-")[1])
    install_node(machine)
    assert f"{DIST}/node-v{NODE_VERSION}-{archive}.tar.gz" in machine.downloads


def test_install_unpacks_and_points_the_link_at_the_version(tmp_path):
    machine = FakeMachine(tmp_path)
    serve_node(machine)
    node = install_node(machine)
    assert node == runtime(tmp_path) / "node"
    assert (runtime(tmp_path) / "node").resolve() == (runtime(tmp_path) / f"node-v{NODE_VERSION}").resolve()
    assert (node / "bin" / "node").read_text().startswith("#!/bin/sh")
    assert (node / "bin" / "npm").is_symlink()
    assert left_in_runtime(tmp_path) == ["node", f"node-v{NODE_VERSION}"]  # no download left


def test_checksum_mismatch_unpacks_nothing_and_removes_the_download(tmp_path):
    machine = FakeMachine(tmp_path)
    serve_node(machine, checksum="f" * 64)
    with pytest.raises(StepFailed, match="checksum"):
        install_node(machine)
    assert left_in_runtime(tmp_path) == []


def test_the_site_is_not_asked_for_a_checksum(tmp_path):
    """A checksum from the archive's own site does not survive a compromise of the site: only the pin in the code counts."""
    machine = FakeMachine(tmp_path)
    serve_node(machine)
    install_node(machine)
    assert not any("SHASUMS" in url for url in machine.downloads)


def test_an_architecture_with_no_pin_is_refused(tmp_path):
    machine = FakeMachine(tmp_path)
    serve_node(machine)
    del setup_node.NODE_SHA256["arm64"]
    with pytest.raises(StepFailed, match="no checksum pinned"):
        install_node(machine)
    assert machine.downloads == []  # refused before the download, not after it
    assert left_in_runtime(tmp_path) == []


def test_failed_download_says_what_to_do(tmp_path):
    machine = FakeMachine(tmp_path)
    with pytest.raises(StepFailed, match="internet"):
        install_node(machine)
    assert left_in_runtime(tmp_path) == []


def test_archive_member_outside_its_folder_is_refused(tmp_path):
    machine = FakeMachine(tmp_path)
    name = f"node-v{NODE_VERSION}-darwin-arm64"
    escape = tarfile.TarInfo(f"{name}/../../escaped")
    escape.size = 1
    serve_node(machine, archive=node_archive(name, extra=escape))
    with pytest.raises(StepFailed, match="outside"):
        install_node(machine)
    assert not (tmp_path / ".sodan" / "escaped").exists()
    assert left_in_runtime(tmp_path) == []


def test_archive_link_out_of_its_folder_is_refused(tmp_path):
    machine = FakeMachine(tmp_path)
    name = f"node-v{NODE_VERSION}-darwin-arm64"
    link = tarfile.TarInfo(f"{name}/bin/out")
    link.type, link.linkname = tarfile.SYMTYPE, "../../../.."
    serve_node(machine, archive=node_archive(name, extra=link))
    with pytest.raises(StepFailed, match="outside"):
        install_node(machine)
    assert left_in_runtime(tmp_path) == []


def symlink(name: str, target: str) -> tarfile.TarInfo:
    link = tarfile.TarInfo(name)
    link.type, link.linkname = tarfile.SYMTYPE, target
    return link


def test_archive_chain_of_links_out_of_its_folder_is_refused(tmp_path):
    # Each link alone resolves inside the folder as text, but on disk b is the folder itself, so up is its parent and e above that:
    # a file under e would land outside ~/.sodan/runtime. A guard that reads link targets as text alone lets it through on Python 3.9.
    machine = FakeMachine(tmp_path)
    name = f"node-v{NODE_VERSION}-darwin-arm64"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for member in (symlink(f"{name}/b", f"../{name}"), symlink(f"{name}/up", "b/.."), symlink(f"{name}/e", "up/..")):
            tar.addfile(member)
        escape = tarfile.TarInfo(f"{name}/e/x")
        escape.size = 1
        tar.addfile(escape, io.BytesIO(b"x"))
    serve_node(machine, archive=buffer.getvalue())
    with pytest.raises(StepFailed, match="outside"):
        install_node(machine)
    assert not (tmp_path / ".sodan" / "x").exists() and not (tmp_path / "x").exists()
    assert left_in_runtime(tmp_path) == []


@pytest.mark.parametrize(
    "members",
    [
        [("{name}/b", "bin"), ("{name}/up", "b/..")],  # each link points inside, but the second passes through the first
        [("{name}/lib", "bin")],  # a link inside, then a file under it (below)
    ],
    ids=["link through a link", "file through a link"],
)
def test_archive_path_through_an_earlier_link_is_refused(tmp_path, members):
    machine = FakeMachine(tmp_path)
    name = f"node-v{NODE_VERSION}-darwin-arm64"
    extra = [symlink(m.format(name=name), t.format(name=name)) for m, t in members]
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for member in extra:
            tar.addfile(member)
        if len(extra) == 1:
            inner = tarfile.TarInfo(f"{name}/lib/x")
            inner.size = 1
            tar.addfile(inner, io.BytesIO(b"x"))
    serve_node(machine, archive=buffer.getvalue())
    with pytest.raises(StepFailed, match="outside"):
        install_node(machine)


def test_archive_link_to_a_link_inside_is_accepted(tmp_path):
    # bin/npm in Node's archive is a link; a link to a link that stays inside is no escape.
    machine = FakeMachine(tmp_path)
    name = f"node-v{NODE_VERSION}-darwin-arm64"
    serve_node(machine, archive=node_archive(name, extra=symlink(f"{name}/bin/npm2", "npm")))
    install_node(machine)
    assert (runtime(tmp_path) / "node" / "bin" / "npm2").is_symlink()


def test_node_step_applies_the_download(tmp_path):
    machine = FakeMachine(tmp_path)
    serve_node(machine)
    machine.on([str(runtime(tmp_path) / "node" / "bin" / "node"), "--version"], done(stdout=f"v{NODE_VERSION}\n"))
    ctx = context(machine)
    Node().apply(ctx)
    assert Node().check(ctx) is None


@pytest.mark.network
def test_the_pinned_hashes_are_nodejs_orgs():
    """The pins in the code are the release's own checksums; a new NODE_VERSION without new pins turns this red."""
    with urllib.request.urlopen(f"{DIST}/SHASUMS256.txt", timeout=30) as answer:
        sums = answer.read().decode()
    for arch, digest in setup_node.NODE_SHA256.items():
        assert f"{digest}  node-v{NODE_VERSION}-darwin-{arch}.tar.gz" in sums, arch


@pytest.mark.network
@pytest.mark.parametrize("file", [f"node-v{NODE_VERSION}-darwin-arm64.tar.gz", f"node-v{NODE_VERSION}-darwin-x64.tar.gz"])
def test_the_pinned_node_is_on_nodejs_org(file):
    """The pin is a published release with both Mac archives. Deselected by default; run with `pytest -m network`."""
    request = urllib.request.Request(f"{DIST}/{file}", method="HEAD")
    with urllib.request.urlopen(request, timeout=30) as answer:
        assert answer.status == 200


# --- prerequisites ------------------------------------------------------------------------------------------------------------


def test_macos_with_git_and_python3_needs_nothing(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs.update(git="/opt/homebrew/bin/git", python3="/opt/homebrew/bin/python3")
    assert Prerequisites().check(context(machine)) is None
    assert machine.runs == []  # neither is Apple's stub, so nothing is asked


def test_missing_git_stops_with_the_dialog_message(tmp_path):
    machine = FakeMachine(tmp_path)
    machine.programs["python3"] = "/opt/homebrew/bin/python3"
    machine.on(["xcode-select", "--install"], done())
    change = Prerequisites().check(context(machine))
    assert change is not None and "Command Line Tools" in change.summary
    with pytest.raises(StepFailed, match="Install"):
        Prerequisites().apply(context(machine))
    assert machine.runs[-1][0] == ["xcode-select", "--install"]


def test_macos_without_python3_asks_for_the_tools_too(tmp_path):
    # The plugin's hooks and scripts start by `#!/usr/bin/env python3`; on a Mac the Command Line Tools bring it, as they bring git.
    machine = FakeMachine(tmp_path)
    machine.programs["git"] = "/opt/homebrew/bin/git"
    change = Prerequisites().check(context(machine))
    assert change is not None and "Command Line Tools" in change.summary


@pytest.mark.parametrize("stub", ["git", "python3"])
def test_apples_stub_without_the_tools_counts_as_missing(tmp_path, stub):
    # /usr/bin/git and /usr/bin/python3 are on every macOS; without the Command Line Tools each only opens the dialog, so it is asked
    # about, not run.
    machine = FakeMachine(tmp_path)
    machine.programs.update(git="/opt/homebrew/bin/git", python3="/opt/homebrew/bin/python3")
    machine.programs[stub] = f"/usr/bin/{stub}"
    machine.on(["xcode-select", "-p"], done(returncode=2, stderr="unable to get active developer directory"))
    assert Prerequisites().check(context(machine)) is not None
    machine.on(["xcode-select", "-p"], done(stdout="/Library/Developer/CommandLineTools\n"))
    assert Prerequisites().check(context(machine)) is None
    assert all(args[0] != f"/usr/bin/{stub}" for args, _ in machine.runs)


@pytest.mark.parametrize("system", [("Linux", "x86_64"), ("Linux", "aarch64"), ("FreeBSD", "amd64")])
def test_any_system_with_git_and_python3_needs_nothing(tmp_path, system):
    # Off macOS /usr/bin/git is git itself, and there is no xcode-select to ask.
    machine = FakeMachine(tmp_path, system=system)
    machine.programs.update(git="/usr/bin/git", python3="/usr/bin/python3")
    assert Prerequisites().check(context(machine)) is None
    assert machine.runs == []


@pytest.mark.parametrize(
    ("have", "missing"),
    [({}, "git and python3"), ({"python3": "/usr/bin/python3"}, "git"), ({"git": "/usr/bin/git"}, "python3")],
)
def test_linux_without_a_tool_says_what_to_install_and_installs_nothing(tmp_path, have, missing):
    machine = FakeMachine(tmp_path, system=("Linux", "x86_64"))
    machine.programs.update(have)
    change = Prerequisites().check(context(machine))
    assert change is not None and change.summary == f"Install {missing}"
    assert "the system's package manager" in change.details[0]
    assert "Command Line Tools" not in change.summary + change.details[0]
    with pytest.raises(StepFailed, match=f"Install {missing} with the system's package manager") as failure:
        Prerequisites().apply(context(machine))
    assert "run setup again" in str(failure.value)
    assert machine.runs == []  # the user installs it: setup runs no package manager and asks for no password


def test_another_system_without_git_says_how_to_check_it(tmp_path):
    machine = FakeMachine(tmp_path, system=("FreeBSD", "amd64"))
    machine.programs["python3"] = "/usr/local/bin/python3"
    change = Prerequisites().check(context(machine))
    assert change is not None and change.summary == "Install git"
    assert "`git --version`" in change.details[0] and "package manager" not in change.details[0]
    with pytest.raises(StepFailed, match="Install git"):
        Prerequisites().apply(context(machine))
    assert machine.runs == []
