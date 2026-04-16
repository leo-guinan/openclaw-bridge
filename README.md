# OpenClaw Bridge

Bidirectional bridge between Hermes (terminal agent) and OpenHome (voice speaker). 

The missing direction: OpenHome can talk to the user, but can't talk to the agent that does the work. This repo fixes that.

## Architecture

```
┌─────────────────┐         ┌──────────────────┐         ┌─────────────────┐
│  Hermes Terminal │──POST──▶│  Bridge Server   │◀──GET───│  OpenHome Agent │
│  Agent (Marvin)  │◀────────│  (VPS Flask)     │────────▶│  (Speaker)      │
└─────────────────┘  resp   └──────────────────┘  resp   └─────────────────┘
     │                         │                          │
     │ hermes-say (text→spk)   │ bidirectional queue      │ openclaw (cmd→hermes)
     │ hermes-cmd (spk→agent)  │ request/response tracking│ ambient-logger
     │ hermes-notify (alerts)  │                          │ notification-hub
```

## Two Channels

| Channel | Direction | What it does |
|---------|-----------|-------------|
| **hermes-relay** | Hermes → OpenHome | Terminal agent speaks through the speaker |
| **openclaw-bridge** | OpenHome → Hermes | Speaker sends commands to terminal agent, gets responses |

## Abilities

| Ability | Type | Purpose |
|---------|------|---------|
| [openclaw-bridge](abilities/openclaw-bridge/) | Daemon | OpenHome sends commands to Hermes, delivers responses |
| [notification-hub](abilities/notification-hub/) | Daemon | Routes alerts between terminal and speaker |
| [ambient-logger](abilities/ambient-logger/) | Daemon | Observer — logs conversation context for Hermes |

## Quick Start

```bash
# Clone
git clone https://github.com/leo-guinan/openclaw-bridge.git
cd openclaw-bridge

# Build all abilities
./scripts/build.sh

# Deploy bridge server (already running on arc-vps)
# See bridge-server/README.md for fresh deployment

# Install CLI tools
cd cli && ./install.sh
```

## Bridge Server Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/bridge/send` | POST | OpenHome sends command to Hermes |
| `/bridge/pending` | GET | Hermes polls for commands |
| `/bridge/respond` | POST | Hermes sends response back |
| `/bridge/response/{id}` | GET | OpenHome fetches response |
| `/bridge/notify` | POST | One-way notification (either direction) |
| `/bridge/health` | GET | Health check |

## CLI Tools

```bash
# Send text to speaker (Hermes → OpenHome)
hermes-say "Build finished. Score 0.97898."

# Send command to Hermes (OpenHome → terminal)
hermes-cmd "what's the kaggle rank"

# Send notification (one-way alert)
hermes-notify --source kaggle "New submission scored 0.98"
```

## Existing Abilities (from openhome-abilities)

- **satoshi-music-player** — Plays Satoshi Musical tracks via Music Mode
- **phone-caller** — Outbound calls via Twilio
- **hermes-relay** — Terminal→speaker bridge (first channel)

## Dependencies

- Bridge server: Python 3.10+, Flask, requests
- OpenHome abilities: Python 3.10+, requests (stdlib + requests only)
- CLI tools: Python 3.10+ stdlib only (no pip install needed)

## License

MIT
