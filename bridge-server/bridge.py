"""
OpenClaw Bridge Server — Bidirectional Communication Hub
Extends the hermes-relay pattern with command/response tracking.

Endpoints:
  /bridge/send        POST  — send message (text, command, audio, notification)
  /bridge/pending     GET   — fetch undelivered messages by consumer
  /bridge/ack         POST  — acknowledge delivery
  /bridge/command     POST  — send command to Hermes (OpenHome → terminal)
  /bridge/pending-cmd GET   — Hermes polls for commands
  /bridge/respond     POST  — Hermes sends response back
  /bridge/response/:id GET  — OpenHome fetches response
  /bridge/notify      POST  — one-way notification
  /bridge/log         POST  — ambient logging endpoint
  /bridge/logs        GET   — retrieve logs
  /bridge/health      GET   — health check

Deployed: arc-vps /opt/bridge-server/
"""

import os
import uuid
import time
from flask import Flask, request, jsonify

app = Flask(__name__)

# In-memory stores
messages = {}       # id -> {text, type, source, status, created_at, ...}
commands = {}       # id -> {text, source, status, response, created_at, ...}
logs = []           # [{type, source, data, timestamp}]
MAX_LOG_ENTRIES = 1000
MESSAGE_TTL = 60    # seconds before unclaimed messages expire
COMMAND_TTL = 300   # seconds before commands expire


def _now():
    return time.time()


def _cleanup():
    """Remove expired entries."""
    cutoff = _now() - MESSAGE_TTL
    for mid in list(messages.keys()):
        if messages[mid]["created_at"] < cutoff and messages[mid]["status"] == "pending":
            del messages[mid]

    cmd_cutoff = _now() - COMMAND_TTL
    for cid in list(commands.keys()):
        if commands[cid]["created_at"] < cmd_cutoff:
            del commands[cid]

    # Trim logs
    if len(logs) > MAX_LOG_ENTRIES:
        del logs[:len(logs) - MAX_LOG_ENTRIES]


# --- MESSAGE ENDPOINTS (hermes-relay compatible) ---

@app.route("/bridge/send", methods=["POST"])
def send_message():
    """Send a message to the queue. Returns tracking ID."""
    _cleanup()
    data = request.json or {}
    msg_id = str(uuid.uuid4())[:8]

    messages[msg_id] = {
        "id": msg_id,
        "text": data.get("text", ""),
        "type": data.get("type", "text"),
        "source": data.get("source", "unknown"),
        "severity": data.get("severity", "normal"),
        "url": data.get("url", ""),
        "title": data.get("title", ""),
        "status": "pending",
        "created_at": _now(),
    }

    return jsonify({"ok": True, "id": msg_id})


@app.route("/bridge/pending", methods=["GET"])
def get_pending():
    """Get undelivered messages for a consumer. Filters by type if provided."""
    _cleanup()
    consumer = request.args.get("consumer", "openhome")
    msg_type = request.args.get("type")  # optional filter

    pending = []
    for msg in messages.values():
        if msg["status"] != "pending":
            continue
        if msg_type and msg.get("type") != msg_type:
            continue
        pending.append(msg)

    return jsonify({"messages": pending, "count": len(pending)})


@app.route("/bridge/ack", methods=["POST"])
def acknowledge():
    """Acknowledge message delivery."""
    data = request.json or {}
    msg_id = data.get("id", "")

    if msg_id in messages:
        messages[msg_id]["status"] = "delivered"
        return jsonify({"ok": True})

    return jsonify({"ok": False, "error": "not found"}), 404


# --- COMMAND ENDPOINTS (bidirectional bridge) ---

@app.route("/bridge/command", methods=["POST"])
def send_command():
    """OpenHome sends a command to Hermes. Returns track ID for response polling."""
    _cleanup()
    data = request.json or {}
    cmd_id = str(uuid.uuid4())[:8]

    commands[cmd_id] = {
        "id": cmd_id,
        "text": data.get("text", ""),
        "source": data.get("source", "openhome"),
        "status": "pending",
        "response": None,
        "created_at": _now(),
    }

    return jsonify({"ok": True, "id": cmd_id})


@app.route("/bridge/pending-cmd", methods=["GET"])
def get_pending_commands():
    """Hermes polls for pending commands."""
    _cleanup()
    pending = [c for c in commands.values() if c["status"] == "pending"]
    return jsonify({"commands": pending, "count": len(pending)})


@app.route("/bridge/respond", methods=["POST"])
def respond_to_command():
    """Hermes sends response to a command."""
    data = request.json or {}
    cmd_id = data.get("command_id", "")
    response_text = data.get("text", "")

    if cmd_id not in commands:
        return jsonify({"ok": False, "error": "command not found"}), 404

    commands[cmd_id]["status"] = "completed"
    commands[cmd_id]["response"] = response_text

    return jsonify({"ok": True})


@app.route("/bridge/response/<cmd_id>", methods=["GET"])
def get_response(cmd_id):
    """OpenHome fetches response for a command."""
    _cleanup()

    if cmd_id not in commands:
        return jsonify({"error": "not found"}), 404

    cmd = commands[cmd_id]

    if cmd["status"] == "completed":
        return jsonify({"text": cmd["response"], "status": "completed"})
    elif cmd["status"] == "pending":
        return jsonify({"status": "pending"}), 202
    else:
        return jsonify({"status": cmd["status"]})


# --- NOTIFICATION ENDPOINTS ---

@app.route("/bridge/notify", methods=["POST"])
def send_notification():
    """One-way notification (either direction)."""
    _cleanup()
    data = request.json or {}
    msg_id = str(uuid.uuid4())[:8]

    messages[msg_id] = {
        "id": msg_id,
        "text": data.get("text", ""),
        "type": "notification",
        "source": data.get("source", "unknown"),
        "severity": data.get("severity", "normal"),
        "status": "pending",
        "created_at": _now(),
    }

    return jsonify({"ok": True, "id": msg_id})


# --- LOGGING ENDPOINTS ---

@app.route("/bridge/log", methods=["POST"])
def receive_log():
    """Ambient logger sends context data."""
    data = request.json or {}
    logs.append({
        "type": data.get("type", "unknown"),
        "source": data.get("source", "unknown"),
        "data": data.get("data", {}),
        "timestamp": _now(),
    })
    return jsonify({"ok": True})


@app.route("/bridge/logs", methods=["GET"])
def get_logs():
    """Retrieve recent logs. Optional ?limit=N."""
    limit = request.args.get("limit", 50, type=int)
    return jsonify({"logs": logs[-limit:], "total": len(logs)})


# --- HEALTH ---

@app.route("/bridge/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "messages_pending": sum(1 for m in messages.values() if m["status"] == "pending"),
        "commands_pending": sum(1 for c in commands.values() if c["status"] == "pending"),
        "logs_count": len(logs),
    })


# --- HERMES-RELAY COMPATIBILITY ---
# Old endpoints still work so hermes-relay daemon doesn't break

@app.route("/hermes-relay/send", methods=["POST"])
def relay_send():
    return send_message()


@app.route("/hermes-relay/pending", methods=["GET"])
def relay_pending():
    return get_pending()


@app.route("/hermes-relay/ack", methods=["POST"])
def relay_ack():
    return acknowledge()


@app.route("/hermes-relay/health", methods=["GET"])
def relay_health():
    return health()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7890))
    print(f"OpenClaw Bridge Server starting on port {port}")
    app.run(host="0.0.0.0", port=port)
