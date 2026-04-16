#!/usr/bin/env python3
"""
hermes-notify — Send one-way notifications between Hermes and OpenHome.

Usage:
    hermes-notify "build finished"
    hermes-notify --source kaggle --severity critical "submission failed"
    hermes-notify --severity silent "log rotation complete"

Severity levels:
    critical  — always spoken, interrupts current output
    normal    — spoken during active hours, logged always  
    silent    — logged only, no voice output

Environment:
    BRIDGE_URL  — bridge server endpoint
"""

import sys
import os
import json
import urllib.request
import urllib.error
import argparse


DEFAULT_BRIDGE = os.environ.get("BRIDGE_URL", "https://arc.metaspn.network/bridge")


def send_notification(bridge_url: str, text: str, source: str, severity: str):
    payload = json.dumps({
        "text": text,
        "source": source,
        "severity": severity,
    }).encode()

    req = urllib.request.Request(
        f"{bridge_url}/notify",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            if data.get("ok"):
                print(f"Notification sent (id: {data.get('id', '?')}, severity: {severity})")
            else:
                print(f"Error: {data}", file=sys.stderr)
                sys.exit(1)
    except urllib.error.URLError as e:
        print(f"Error: couldn't reach bridge server: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Send notifications between Hermes and OpenHome")
    parser.add_argument("message", nargs="?", help="Notification text")
    parser.add_argument("--source", default="hermes", help="Source identifier")
    parser.add_argument("--severity", default="normal", choices=["critical", "normal", "silent"],
                        help="Notification severity")
    parser.add_argument("--bridge", default=DEFAULT_BRIDGE, help="Bridge server URL")
    parser.add_argument("--stdin", action="store_true", help="Read message from stdin")

    args = parser.parse_args()

    if args.stdin:
        text = sys.stdin.read().strip()
    elif args.message:
        text = args.message
    else:
        print("Usage: hermes-notify \"message\" or echo \"msg\" | hermes-notify --stdin", file=sys.stderr)
        sys.exit(1)

    if not text:
        print("Error: empty message", file=sys.stderr)
        sys.exit(1)

    send_notification(args.bridge, text, args.source, args.severity)


if __name__ == "__main__":
    main()
