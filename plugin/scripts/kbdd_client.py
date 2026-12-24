"""A small MCP client to `kbdd mcp`, so the plugin's hooks and scripts read the bases in code and only the result reaches the model.

This is client-side code mode: the loop over bases and notes runs here,
not as one tool call per step through the context. It speaks kbdd's public contract, MCP over stdio, one JSON message per line.
Standard library only. One deadline covers the whole conversation, because a hook runs before the session's first message.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import json
import os
import selectors
import subprocess
import time
from pathlib import Path
from typing import Any

import kbdd_command

PROTOCOL = "2025-06-18"

# The key each list answer is wrapped under in kbdd's MCP contract; `check` holds bases.
LIST_KEYS = {"bases": "bases", "notes": "notes", "knowledge": "knowledge", "links": "links", "check": "bases"}

# Tools whose answer is plain text by kbdd's contract: `note` gives the note as it is on disk, which is not JSON.
TEXT_TOOLS = {"note"}


class KbddUnavailable(Exception):
    """kbdd is not installed, did not start, exited, or did not answer before the deadline."""


class KbddToolError(Exception):
    """kbdd answered, and the answer is a refusal (`isError`), for example a base that is not there."""


class KbddClient:
    """`with KbddClient() as kbdd: kbdd.call("notes", base="me")`; every call shares the deadline set at the start."""

    def __init__(self, command: tuple[str, ...] | None = None, timeout: float = 5.0, env: dict[str, str] | None = None) -> None:
        self._command = command  # None: the kbdd that kbdd_command.find gives, run as `kbdd mcp`
        self._env = env  # additions to this process's environment for an explicit command, such as setup's PATH with sodan's Node
        self._timeout = timeout
        self._deadline = 0.0
        self._process: subprocess.Popen | None = None
        self._buffer = b""
        self._next_id = 0
        self.server_version: str | None = None  # `serverInfo.version` of kbdd's handshake, once the conversation has started

    def __enter__(self) -> KbddClient:
        self._deadline = time.monotonic() + self._timeout
        command, env = self._resolve()
        try:
            self._process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        except FileNotFoundError:
            raise KbddUnavailable(f"{command[0]} not found on PATH") from None
        try:
            hello = self._request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "sodan", "version": "0"}})
            self.server_version = (hello.get("serverInfo") or {}).get("version")
            self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except BaseException:
            self.__exit__()  # `with` calls __exit__ only after __enter__ returns, so a failed handshake must stop kbdd itself
            raise
        return self

    def _resolve(self) -> tuple[tuple[str, ...], dict[str, str] | None]:
        """The command to start and its environment (None: this process's own)."""
        if self._command is not None:
            return self._command, ({**os.environ, **self._env} if self._env else None)
        found = kbdd_command.find(Path.home())
        if found is None:
            raise KbddUnavailable("kbdd not found on PATH or under ~/.sodan/runtime")
        argv, additions = found
        return (*argv, "mcp"), ({**os.environ, **additions} if additions else None)

    def __exit__(self, *exc: object) -> None:
        if self._process is not None:
            self._process.kill()
            self._process.wait()

    def call(self, tool: str, **arguments: Any) -> dict:
        """The tool's answer as an object: kbdd's structuredContent, or an older kbdd's text with a bare list wrapped as the contract wraps it.

        A tool that answers in plain text (`note`) comes as `{"text": ...}`.
        """
        result = self._request("tools/call", {"name": tool, "arguments": arguments})
        text = "".join(part.get("text", "") for part in result.get("content", []))
        if result.get("isError"):
            raise KbddToolError(text)
        if "structuredContent" in result:
            return result["structuredContent"]
        if tool in TEXT_TOOLS:
            return {"text": text}
        # An older kbdd answered some tools with a bare list; one shape for callers, whichever kbdd is installed.
        answer = json.loads(text)
        return {LIST_KEYS[tool]: answer} if isinstance(answer, list) else answer

    def _request(self, method: str, params: dict) -> dict:
        self._next_id += 1
        self._send({"jsonrpc": "2.0", "id": self._next_id, "method": method, "params": params})
        while True:
            message = json.loads(self._read_line())
            if message.get("id") != self._next_id:
                continue  # a notification from the server, or an answer to nothing we asked
            if "error" in message:
                raise KbddUnavailable(f"kbdd refused {method}: {message['error'].get('message')}")
            return message["result"]

    def _send(self, message: dict) -> None:
        try:
            self._process.stdin.write((json.dumps(message) + "\n").encode())
            self._process.stdin.flush()
        except (BrokenPipeError, OSError):
            raise KbddUnavailable("kbdd exited") from None

    def _read_line(self) -> bytes:
        # Read raw bytes under the deadline: a blocking readline would hang the hook on a kbdd that stopped answering.
        with selectors.DefaultSelector() as selector:
            selector.register(self._process.stdout, selectors.EVENT_READ)
            while b"\n" not in self._buffer:
                left = self._deadline - time.monotonic()
                if left <= 0 or not selector.select(left):
                    raise KbddUnavailable(f"kbdd did not answer within {self._timeout:g} s")
                chunk = os.read(self._process.stdout.fileno(), 65536)
                if not chunk:
                    raise KbddUnavailable("kbdd exited")
                self._buffer += chunk
        line, self._buffer = self._buffer.split(b"\n", 1)
        return line
