---
name: openhome-build
description: Build, test, and deploy OpenHome voice abilities from the terminal. Creates zip packages, manages ability lifecycle.
tags: [openhome, voice, abilities, build, deploy]
---

# OpenHome Build — Hermes Skill

Build and deploy OpenHome abilities from the terminal.

## Workspace

```
~/clawd/openclaw-bridge/abilities/
├── openclaw-bridge/    # Bidirectional command/response
├── notification-hub/   # Alert routing by severity
└── ambient-logger/     # Silent observer daemon
```

## Build

```bash
cd ~/clawd/openclaw-bridge && ./scripts/build.sh
```

Creates zips in `builds/`:
- `openclaw-bridge.zip`
- `notification-hub.zip`
- `ambient-logger.zip`

## Upload

1. Navigate to https://app.openhome.com
2. Abilities → Add Custom Ability
3. Upload .zip
4. Set trigger words (skills only — daemons don't need them)
5. Test in Live Editor

## Creating New Abilities

### Structure

```
my-ability/
├── __init__.py         # Required, can be empty
├── main.py             # Skill entry (voice-triggered)
└── background.py       # Daemon entry (auto-starts)
```

### Skill Template (main.py)

```python
from src.agent.capability import MatchingCapability
from src.main import AgentWorker

class MyAbility(MatchingCapability):
    worker: AgentWorker = None

    def call(self, worker: AgentWorker):
        self.worker = worker
        self.worker.session_tasks.create(self.run())

    async def run(self):
        try:
            await self.capability_worker.speak("Hello!")
        except Exception as e:
            self.worker.editor_logging_handler.error(f"Error: {e}")
        finally:
            self.capability_worker.resume_normal_flow()
```

### Daemon Template (background.py)

```python
import requests
from src.agent.capability import MatchingCapability
from src.main import AgentWorker
from src.agent.capability_worker import CapabilityWorker

class MyDaemonBackground(MatchingCapability):
    worker: AgentWorker = None
    capability_worker: CapabilityWorker = None
    background_daemon_mode: bool = False

    #{{register capability}}

    async def first_function(self):
        while True:
            self.worker.editor_logging_handler.info("[poll] working")
            await self.worker.session_tasks.sleep(30.0)

    def call(self, worker: AgentWorker, background_daemon_mode: bool):
        self.worker = worker
        self.background_daemon_mode = background_daemon_mode
        self.capability_worker = CapabilityWorker(self)
        self.worker.session_tasks.create(self.first_function())
```

## Critical Rules

| Rule | Why |
|------|-----|
| `resume_normal_flow()` on all skill exit paths | Agent goes silent without it |
| Never `resume_normal_flow()` in daemon loops | Daemons don't own the conversation |
| `session_tasks.sleep()` not `asyncio.sleep()` | Clean cancellation on session end |
| `background.py` named exactly that | Platform detects by filename |
| `#{{register capability}}` inside class body | Not at file end |
| No `print()` | Use `editor_logging_handler` |
| No `open()` | Use File Storage API |
| `text_to_text_response()` is sync | NEVER use `await` on it |

## Debugging

Logs are ONLY in the Live Editor (no API access):
1. app.openhome.com → Agent → Abilities → your ability
2. Click Live Editor → Start Live Test
3. Logs stream in real-time

Use verbose prefixed logging:
```python
self.worker.editor_logging_handler.info(f"[component] action: detail")
```

Prefixes: `[poll]`, `[fetch]`, `[daemon]`, `[relay]`, `[audio]`, `[cmd]`

## Build Script Gotchas

- Daemon-only abilities have no `main.py` — build script uses conditional copy
- Single top-level directory inside zip (files inside folder, not zip root)
- `__init__.py` required alongside entry file
