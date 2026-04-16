#!/usr/bin/env python3
"""
hermes-say — Send text to OpenHome speaker (Hermes → OpenHome).
Zero-dependency CLI, works from any terminal agent.

Usage:
    hermes-say "message text"
    hermes-say --source marvin "The gap is closing."
    echo "build done" | hermes-say --stdin

Environment:
    HERMES_RELAY_URL    — override relay endpoint
    HERMES_RELAY_SOURCE — default source name
"""

import sys
import os
import json
import urllib.request
import urllib.error
import argparse


DEFAULT_URL = os.environ.get("HERMES_RELAY_URL", "https://arc.metaspn.network/bridge")
DEFAULT_SOURCE = os.environ.get("HERMES_RELAY_SOURCE", "hermes")


def send_message(relay_url: str, text: str, source: str):
    payload = json.dumps({"text": text, "source": source}).encode()

    req = urllib.request.Request(
        f"{relay_url}/send",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            if data.get("ok"):
                print(f"Sent (id: {data.get('id', '?')})")
            else:
                print(f"Error: {data}", file=sys.stderr)
                sys.exit(1)
    except urllib.error.URLError as e:
        print(f"Error: couldn't reach relay: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Send text to OpenHome speaker")
    parser.add_argument("message", nargs="?", help="Message to speak")
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="Source name")
    parser.add_argument("--url", default=DEFAULT_URL, help="Relay URL")
    parser.add_argument("--stdin", action="store_true", help="Read from stdin")

    args = parser.parse_args()

    if args.stdin:
        text = sys.stdin.read().strip()
    elif args.message:
        text = args.message
    else:
        print("Usage: hermes-say \"text\" or echo \"text\" | hermes-say --stdin", file=sys.stderr)
        sys.exit(1)

    if not text:
        print("Error: empty message", file=sys.stderr)
        sys.exit(1)

    send_message(args.url, text, args.source)


if __name__ == "__main__":
    main()
