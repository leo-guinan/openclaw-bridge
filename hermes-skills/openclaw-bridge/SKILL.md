---
name: openclaw-bridge
description: Bidirectional communication between Hermes terminal agent and OpenHome voice speaker. Send commands, get responses, route notifications.
tags: [openhome, hermes, bridge, voice, speaker, bidirectional]
---

# OpenClaw Bridge — Hermes Side

Bidirectional bridge: Hermes (terminal) ↔ OpenHome (speaker).

## Architecture

```
Hermes ──POST──▶ Bridge Server ──GET──▶ OpenHome Daemon
       ◀──────                ◀────────
       (response)              (commands)
```

Two channels:
1. **Hermes→Speaker**: `hermes-say` — terminal agent speaks through speaker
2. **Speaker→Hermes**: `hermes-cmd` — speaker sends commands, gets responses

## CLI Tools

All zero-dependency (Python stdlib only). Located in `~/clawd/openclaw-bridge/cli/`.

### hermes-say — speak through speaker

```bash
hermes-say "Build scored 0.97898. Rank 213."
hermes-say --source marvin "The gap is closing."
echo "build done" | hermes-say --stdin
```

### hermes-cmd — receive commands from speaker

```bash
# This is called BY the OpenHome daemon, not manually.
# But you can test it:
hermes-cmd "what's the kaggle rank"
hermes-cmd --timeout 60 "run the irrigation pipeline"
```

### hermes-notify — one-way alerts

```bash
hermes-notify "build finished"
hermes-notify --source kaggle --severity critical "submission failed"
hermes-notify --severity silent "log rotation complete"
```

Severity routing:
- `critical` — always spoken, interrupts anything
- `normal` — spoken during active hours (7AM-11PM)
- `silent` — logged only

## Bridge Server

Deployed: `arc-vps` at `https://arc.metaspn.network/bridge/`

### Key Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/bridge/send` | POST | Queue message to speaker |
| `/bridge/pending` | GET | Speaker fetches messages |
| `/bridge/command` | POST | OpenHome sends command to Hermes |
| `/bridge/pending-cmd` | GET | Hermes fetches commands |
| `/bridge/respond` | POST | Hermes sends response |
| `/bridge/response/{id}` | GET | OpenHome fetches response |
| `/bridge/notify` | POST | One-way notification |
| `/bridge/health` | GET | Health check |

### Health Check

```bash
curl https://arc.metaspn.network/bridge/health
```

## Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `HERMES_RELAY_URL` | `https://arc.metaspn.network/bridge` | Speaker endpoint |
| `HERMES_RELAY_SOURCE` | `hermes` | Default source name |
| `BRIDGE_URL` | `https://arc.metaspn.network/bridge` | Bridge endpoint |

## Cloudflare Gotcha

Cloudflare blocks non-browser HTTP clients from local machine. Send from VPS:

```bash
ssh arc-vps 'curl -s -X POST https://arc.metaspn.network/bridge/notify \
  -H "Content-Type: application/json" \
  -d "{\"text\": \"hello\", \"source\": \"marvin\"}"'
```

## Abilities (OpenHome Side)

The OpenHome daemons that power the other side of this bridge:
- **openclaw-bridge/background.py** — receives commands, delivers responses
- **notification-hub/background.py** — routes alerts by severity
- **ambient-logger/background.py** — silent observer, logs context for Hermes

Built and uploaded from `~/clawd/openclaw-bridge/scripts/build.sh`.
