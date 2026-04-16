"""
Ambient Logger — OpenHome Background Daemon (Observer)
Silently logs conversation context and system state for Hermes to review.
The most underused and powerful archetype — listens, analyzes, logs.

Never speaks. Never interrupts. Just watches.
"""

import json
import requests
from datetime import datetime
from src.agent.capability import MatchingCapability
from src.main import AgentWorker
from src.agent.capability_worker import CapabilityWorker

# --- CONFIG ---
BRIDGE_URL = "https://arc.metaspn.network/bridge"
LOG_INTERVAL = 60.0  # log state every 60 seconds
CONTEXT_WINDOW = 20  # last N messages to include in context snapshots


class AmbientLoggerBackground(MatchingCapability):
    worker: AgentWorker = None
    capability_worker: CapabilityWorker = None
    background_daemon_mode: bool = False
    last_context_dump: float = 0

    # Do not change following tag of register capability
    #{{register capability}}

    async def first_function(self):
        self.worker.editor_logging_handler.info("=== Ambient Logger v1.0 starting ===")
        self.worker.editor_logging_handler.info(f"Bridge URL: {BRIDGE_URL}")
        self.worker.editor_logging_handler.info("Mode: silent observer. Never speaks.")

        while True:
            try:
                # Log current session state
                await self._log_session_snapshot()

                # Log conversation context
                await self._log_conversation_context()

            except Exception as e:
                self.worker.editor_logging_handler.error(f"[log] Error: {type(e).__name__}: {e}")

            await self.worker.session_tasks.sleep(LOG_INTERVAL)

    def call(self, worker: AgentWorker, background_daemon_mode: bool):
        self.worker = worker
        self.background_daemon_mode = background_daemon_mode
        self.capability_worker = CapabilityWorker(self)
        self.worker.session_tasks.create(self.first_function())

    async def _log_session_snapshot(self):
        """Log a snapshot of current session state."""
        try:
            snapshot = {
                "timestamp": datetime.now().isoformat(),
                "timezone": self._get_timezone(),
                "session_active": True,
            }

            # Try to get user info
            try:
                timezone = self.capability_worker.get_timezone()
                snapshot["user_timezone"] = timezone
            except Exception:
                pass

            # Send to bridge as a context log
            requests.post(
                f"{BRIDGE_URL}/log",
                json={
                    "type": "session_snapshot",
                    "source": "ambient-logger",
                    "data": snapshot,
                },
                timeout=10,
            )

            self.worker.editor_logging_handler.info(f"[log] Session snapshot sent")

        except Exception as e:
            self.worker.editor_logging_handler.error(f"[log] Snapshot failed: {e}")

    async def _log_conversation_context(self):
        """Log recent conversation history for Hermes to review."""
        try:
            # Get message history
            history = self.capability_worker.get_full_message_history()

            if not history:
                return

            # Take last N messages
            recent = history[-CONTEXT_WINDOW:] if len(history) > CONTEXT_WINDOW else history

            # Summarize
            summary = {
                "timestamp": datetime.now().isoformat(),
                "total_messages": len(history),
                "recent_count": len(recent),
                "recent_messages": [
                    {
                        "role": msg.get("role", "unknown"),
                        "content": str(msg.get("content", ""))[:200],
                    }
                    for msg in recent
                ],
            }

            requests.post(
                f"{BRIDGE_URL}/log",
                json={
                    "type": "conversation_context",
                    "source": "ambient-logger",
                    "data": summary,
                },
                timeout=10,
            )

            self.worker.editor_logging_handler.info(
                f"[log] Conversation context: {len(recent)} messages"
            )

        except Exception as e:
            self.worker.editor_logging_handler.error(f"[log] Context failed: {e}")

    def _get_timezone(self) -> str:
        try:
            return self.capability_worker.get_timezone()
        except Exception:
            return "unknown"
