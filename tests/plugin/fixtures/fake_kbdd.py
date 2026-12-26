#!/usr/bin/env python3
"""A stand-in for `kbdd mcp` in the plugin's tests: answers MCP over stdio from a JSON file, so no test needs kbdd installed.

FAKE_KBDD_DATA names the file: {"bases": [...], "vocabulary": {base: {...}}, "notes": {base: [...]}, "note": {base: {path: text}}};
"hang" beside them names a base whose notes are never answered.
FAKE_KBDD_MODE changes the behaviour: "slow" never answers a tool call, "crash" exits at once, "error" marks every tool result isError.
FAKE_KBDD_SHAPE picks the answer's shape: unset is older kbdd (bare text); "structured" is the MCP contract (a list wrapped under the tool's
name, as structuredContent and as its text); "split" sends that structuredContent with a text of "[]", to show which one the client reads.
"""

import json
import os
import sys
import time


def main() -> None:
    mode = os.environ.get("FAKE_KBDD_MODE", "")
    shape = os.environ.get("FAKE_KBDD_SHAPE", "")
    if mode == "crash":
        sys.exit(3)
    with open(os.environ["FAKE_KBDD_DATA"]) as f:
        data = json.load(f)
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue  # a notification
        if msg["method"] == "initialize":
            result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake-kbdd", "version": "0"}}
        elif msg["method"] == "tools/call":
            if mode == "slow":
                time.sleep(60)
            name, args = msg["params"]["name"], msg["params"].get("arguments", {})
            if name == "notes" and args.get("base") == data.get("hang"):
                time.sleep(60)
            if name == "note":
                # kbdd answers `note` with the note as it is on disk: plain text, never JSON, in either shape.
                text = data.get("note", {}).get(args.get("base"), {}).get(args.get("path"))
                result = {"content": [{"type": "text", "text": text or "no such note"}], "isError": text is None}
                print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
                continue
            answer = data["bases"] if name == "bases" else data.get(name, {}).get(args.get("base"))
            failed = mode == "error" or answer is None
            result = {"content": [{"type": "text", "text": json.dumps(answer)}], "isError": failed}
            if shape and not failed:
                wrapped = {name: answer} if isinstance(answer, list) else answer
                result["structuredContent"] = wrapped
                result["content"][0]["text"] = "[]" if shape == "split" else json.dumps(wrapped)
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": "no such method"}}), flush=True)
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)


if __name__ == "__main__":
    main()
