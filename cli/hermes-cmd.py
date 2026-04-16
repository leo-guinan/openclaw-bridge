#!/usr/bin/env python3
"""
hermes-cmd — Send commands from OpenHome to Hermes terminal agent.
The reverse of hermes-say: speaker → terminal agent.

Usage:
    hermes-cmd "what's the kaggle rank"
    hermes-cmd --timeout 60 "run the irrigation pipeline"
    hermes-cmd --source openhome "check email"

Environment:
    BRIDGE_URL  — bridge server endpoint (default: https://arc.metaspn.network/bridge)
"""

import sys
import os
import json
import time
import urllib.request
import urllib.error
import argparse


DEFAULT_BRIDGE = os.environ.get("BRIDGE_URL", "https://arc.metaspn.network/bridge")


def send_command(bridge_url: str, text: str, source: str, timeout: int) -> str:
    """Send command to bridge and wait for response."""

    # Send command
    payload = json.dumps({"text": text, "source": source}).encode()
    req = urllib.request.Request(
        f"{bridge_url}/command",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            cmd_id = data.get("id", "")
    except urllib.error.URLError as e:
        print(f"Error: couldn't reach bridge server: {e}", file=sys.stderr)
        sys.exit(1)

    if not cmd_id:
        print("Error: no tracking ID returned", file=sys.stderr)
        sys.exit(1)

    print(f"Command sent (id: {cmd_id}). Waiting for response...", file=sys.stderr)

    # Poll for response
    start = time.time()
    while time.time() - start < timeout:
        time.sleep(2)

        try:
            req = urllib.request.Request(f"{bridge_url}/response/{cmd_id}")
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read())
                    return data.get("text", "")
                # 202 = still processing, continue
        except urllib.error.HTTPError as e:
            if e.code == 202:
                continue
            print(f"Error polling response: {e}", file=sys.stderr)
        except urllib.error.URLError:
            continue

    return "Timeout: terminal agent didn't respond."


def main():
    parser = argparse.ArgumentParser(description="Send commands to Hermes terminal agent")
    parser.add_argument("command", nargs="?", help="Command to send")
    parser.add_argument("--timeout", type=int, default=30, help="Response timeout in seconds")
    parser.add_argument("--source", default="openhome", help="Source identifier")
    parser.add_argument("--bridge", default=DEFAULT_BRIDGE, help="Bridge server URL")
    parser.add_argument("--stdin", action="store_true", help="Read command from stdin")

    args = parser.parse_args()

    if args.stdin:
        text = sys.stdin.read().strip()
    elif args.command:
        text = args.command
    else:
        print("Usage: hermes-cmd \"command text\" or echo \"cmd\" | hermes-cmd --stdin", file=sys.stderr)
        sys.exit(1)

    if not text:
        print("Error: empty command", file=sys.stderr)
        sys.exit(1)

    response = send_command(args.bridge, text, args.source, args.timeout)
    print(response)


if __name__ == "__main__":
    main()
