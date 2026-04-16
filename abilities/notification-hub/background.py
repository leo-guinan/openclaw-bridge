"""
Notification Hub — OpenHome Background Daemon
Routes alerts between terminal agent and speaker based on priority and context.

Messages from Hermes are categorized by severity:
  - critical: speaks immediately, interrupts anything
  - normal: queues, speaks when speaker is idle
  - silent: logs only, no voice output

Also monitors for OpenHome-originated notifications (user said "remind me", etc.)
"""

import json
import requests
from src.agent.capability import MatchingCapability
from src.main import AgentWorker
from src.agent.capability_worker import CapabilityWorker
from time import time

# --- CONFIG ---
BRIDGE_URL = "https://arc.metaspn.network/bridge"
POLL_INTERVAL = 10.0  # notifications are less time-critical
SILENT_HOURS_START = 23  # 11 PM
SILENT_HOURS_END = 7     # 7 AM

# Severity routing
SPEAK_SEVERITY = {"critical", "normal"}
LOG_SEVERITY = {"critical", "normal", "silent"}


class NotificationHubBackground(MatchingCapability):
    worker: AgentWorker = None
    capability_worker: CapabilityWorker = None
    background_daemon_mode: bool = False

    # Do not change following tag of register capability
    #{{register capability}}

    async def first_function(self):
        self.worker.editor_logging_handler.info("=== Notification Hub v1.0 starting ===")
        self.worker.editor_logging_handler.info(f"Bridge URL: {BRIDGE_URL}")
        self.worker.editor_logging_handler.info(f"Silent hours: {SILENT_HOURS_START}:00-{SILENT_HOURS_END}:00")

        while True:
            try:
                notifications = self._fetch_notifications()

                for notif in notifications:
                    await self._handle_notification(notif)

            except Exception as e:
                self.worker.editor_logging_handler.error(f"[poll] Error: {type(e).__name__}: {e}")

            await self.worker.session_tasks.sleep(POLL_INTERVAL)

    def call(self, worker: AgentWorker, background_daemon_mode: bool):
        self.worker = worker
        self.background_daemon_mode = background_daemon_mode
        self.capability_worker = CapabilityWorker(self)
        self.worker.session_tasks.create(self.first_function())

    def _fetch_notifications(self) -> list:
        try:
            resp = requests.get(
                f"{BRIDGE_URL}/pending?consumer=openhome&type=notification",
                timeout=10,
            )

            if resp.status_code == 200:
                return resp.json().get("messages", [])
            else:
                self.worker.editor_logging_handler.error(f"[fetch] {resp.status_code}")
                return []

        except requests.RequestException as e:
            self.worker.editor_logging_handler.error(f"[fetch] Failed: {e}")
            return []

    async def _handle_notification(self, notif: dict):
        text = notif.get("text", "")
        source = notif.get("source", "hermes")
        severity = notif.get("severity", "normal")
        msg_id = notif.get("id", "")

        if not text:
            return

        # Always log
        self.worker.editor_logging_handler.info(
            f"[{severity}] {source}: {text[:120]}"
        )

        # Check silent hours
        from datetime import datetime
        hour = datetime.now().hour
        is_silent_hours = SILENT_HOURS_START <= hour or hour < SILENT_HOURS_END

        # Route by severity
        if severity == "critical":
            # Always speak critical, even during silent hours
            await self.capability_worker.send_interrupt_signal()
            await self.capability_worker.speak(f"Alert from {source}: {text}")

        elif severity == "normal" and not is_silent_hours:
            # Speak normal only outside silent hours
            await self.capability_worker.send_interrupt_signal()
            prefix = f"{source}: " if source != "hermes" else ""
            await self.capability_worker.speak(f"{prefix}{text}")

        # severity == "silent" or during silent hours: log only, no voice

        # Acknowledge
        if msg_id:
            self._acknowledge(msg_id)

    def _acknowledge(self, msg_id: str):
        try:
            requests.post(
                f"{BRIDGE_URL}/ack",
                json={"id": msg_id, "consumer": "openhome"},
                timeout=5,
            )
        except requests.RequestException:
            pass
