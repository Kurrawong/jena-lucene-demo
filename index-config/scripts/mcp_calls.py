#!/usr/bin/env python3
"""Run a list of MCP tool calls against sqlib's /mcp/{slug} endpoint.

The calls file is a JSON array of {"tool": name, "arguments": {...}} objects,
optionally with "expectError": true for a call that must be refused. Each
call's result text is printed. With --export, the text of the last
export-definition call is written to that file.

Usage: mcp_calls.py [--url http://localhost:3240] [--slug index-config]
                    [--export out.ttl] calls.json
"""
import argparse
import json
import sys
import urllib.error
import urllib.request


class McpSession:
    def __init__(self, endpoint):
        self.endpoint = endpoint
        self.session_id = None
        self.next_id = 1

    def _post(self, message):
        headers = {"content-type": "application/json",
                   "accept": "application/json, text/event-stream"}
        if self.session_id:
            headers["mcp-session-id"] = self.session_id
        request = urllib.request.Request(self.endpoint, data=json.dumps(message).encode(),
                                         method="POST", headers=headers)
        try:
            with urllib.request.urlopen(request) as response:
                self.session_id = response.headers.get("mcp-session-id") or self.session_id
                body = response.read().decode()
                content_type = response.headers.get("content-type", "")
        except urllib.error.HTTPError as error:
            sys.exit(f"MCP {message.get('method')} answered {error.code}: {error.read().decode()}")
        if not body:
            return None
        if "text/event-stream" in content_type:
            # The answer is the data line of the event carrying our id.
            for line in body.splitlines():
                if line.startswith("data:"):
                    payload = json.loads(line[5:].strip())
                    if payload.get("id") == message.get("id"):
                        return payload
            return None
        return json.loads(body)

    def request(self, method, params):
        message = {"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params}
        self.next_id += 1
        reply = self._post(message)
        if reply is None or "error" in reply:
            sys.exit(f"MCP {method} failed: {reply}")
        return reply["result"]

    def notify(self, method):
        self._post({"jsonrpc": "2.0", "method": method})

    def open(self):
        result = self.request("initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "index-config-mcp-calls", "version": "1"}})
        self.notify("notifications/initialized")
        return result


def text_of(result):
    return "\n".join(part.get("text", "") for part in result.get("content", [])
                     if part.get("type") == "text")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:3240")
    parser.add_argument("--slug", default="index-config")
    parser.add_argument("--export")
    parser.add_argument("--list", action="store_true", help="print the published tool names first")
    parser.add_argument("calls")
    args = parser.parse_args()

    session = McpSession(f"{args.url.rstrip('/')}/mcp/{args.slug}")
    session.open()
    if args.list:
        tools = session.request("tools/list", {})["tools"]
        for tool in tools:
            hint = "read" if tool.get("annotations", {}).get("readOnlyHint") else "write"
            print(f"tool {tool['name']} ({hint})")

    failures = 0
    exported = None
    with open(args.calls) as handle:
        calls = json.load(handle)
    for number, call in enumerate(calls, 1):
        result = session.request("tools/call", {"name": call["tool"], "arguments": call.get("arguments", {})})
        refused = bool(result.get("isError"))
        expected = bool(call.get("expectError"))
        status = "refused" if refused else "ok"
        verdict = "as expected" if refused == expected else "UNEXPECTED"
        if refused != expected:
            failures += 1
        print(f"[{number}] {call['tool']}: {status} ({verdict})")
        text = text_of(result).strip()
        if text:
            print("    " + text.replace("\n", "\n    "))
        if call["tool"] == "export-definition" and not refused:
            exported = text_of(result)
    if args.export:
        if exported is None:
            sys.exit("no export-definition call succeeded, so nothing was exported")
        with open(args.export, "w") as handle:
            handle.write(exported if exported.endswith("\n") else exported + "\n")
        print(f"wrote {args.export}")
    if failures:
        sys.exit(f"{failures} call(s) did not answer as expected")


if __name__ == "__main__":
    main()
