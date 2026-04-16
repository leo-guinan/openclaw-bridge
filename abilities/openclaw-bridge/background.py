"""
OpenClaw Bridge — OpenHome Background Daemon
Bidirectional command/response bridge between OpenHome speaker and Hermes terminal agent.

Architecture:
  OpenHome user says something → daemon sends command to bridge server
  Hermes polls bridge server → executes command → sends response back
  Daemon polls for responses → speaks result to user
"""

import json
import requests
from src.agent.capability import MatchingCapability
from src.main import AgentWorker
from src.agent.capability_worker import CapabilityWorker
from time import time

# --- CONFIG ---
BRIDGE_URL = "https://arc.metaspn.network/bridge"
POLL_INTERVAL = 5.0
RESPONSE_TIMEOUT = 30  # seconds to wait for Hermes response
MAX_COMMAND_LENGTH = 500
MAX_RESPONSE_LENGTH = 1000


class OpenClawBridgeBackground(MatchingCapability):
    worker: AgentWorker = None
    capability_worker: CapabilityWorker = None
    background_daemon_mode: bool = False
    pending_responses: dict = {}  # track_id -> {status, started_at}

    # Do not change following tag of register capability
    #{{register capability}}

    async def first_function(self):
        self.worker.editor_logging_handler.info("=== OpenClaw Bridge v1.0 starting ===")
        self.worker.editor_logging_handler.info(f"Bridge URL: {BRIDGE_URL}")
        self.worker.editor_logging_handler.info(f"Poll interval: {POLL_INTERVAL}s")

        while True:
            try:
                # Check for responses from Hermes
                await self._check_responses()

                # Check for commands that need spoken delivery
                await self._check_delivery_queue()

            except Exception as e:
                self.worker.editor_logging_handler.error(f"[poll] Error: {type(e).__name__}: {e}")

            await self.worker.session_tasks.sleep(POLL_INTERVAL)

    def call(self, worker: AgentWorker, background_daemon_mode: bool):
        self.worker = worker
        self.background_daemon_mode = background_daemon_mode
        self.capability_worker = CapabilityWorker(self)
        self.worker.session_tasks.create(self.first_function())

    async def send_command(self, command: str, source: str = "openhome") -> str:
        """Send a command to Hermes and wait for response. Returns response text."""
        try:
            if len(command) > MAX_COMMAND_LENGTH:
                command = command[:MAX_COMMAND_LENGTH]

            self.worker.editor_logging_handler.info(f"[cmd] Sending: {command[:80]}")

            # Send command to bridge
            resp = requests.post(
                f"{BRIDGE_URL}/send",
                json={"text": command, "source": source, "type": "command"},
                timeout=10,
            )

            if resp.status_code != 200:
                self.worker.editor_logging_handler.error(f"[cmd] Send failed: {resp.status_code}")
                return "Failed to send command to the terminal agent."

            data = resp.json()
            track_id = data.get("id", "")

            if not track_id:
                return "Command sent but no tracking ID returned."

            # Wait for response
            self.worker.editor_logging_handler.info(f"[cmd] Waiting for response: {track_id}")
            start = time()

            while time() - start < RESPONSE_TIMEOUT:
                await self.worker.session_tasks.sleep(2.0)

                try:
                    resp = requests.get(
                        f"{BRIDGE_URL}/response/{track_id}",
                        timeout=10,
                    )

                    if resp.status_code == 200:
                        result = resp.json()
                        response_text = result.get("text", "")

                        if response_text:
                            if len(response_text) > MAX_RESPONSE_LENGTH:
                                response_text = response_text[:MAX_RESPONSE_LENGTH] + "... truncated."

                            self.worker.editor_logging_handler.info(f"[cmd] Got response: {response_text[:80]}")
                            return response_text

                    elif resp.status_code == 202:
                        # Still processing
                        self.worker.editor_logging_handler.info(f"[cmd] Still waiting... ({int(time() - start)}s)")
                        continue

                except requests.RequestException as e:
                    self.worker.editor_logging_handler.error(f"[cmd] Response fetch error: {e}")

            return "The terminal agent didn't respond in time. It might be busy."

        except requests.RequestException as e:
            self.worker.editor_logging_handler.error(f"[cmd] Failed: {type(e).__name__}: {e}")
            return "Couldn't reach the terminal agent."

    async def _check_responses(self):
        """Check for any pending responses from Hermes."""
        # Poll for completed responses
        for track_id in list(self.pending_responses.keys()):
            info = self.pending_responses[track_id]

            # Timeout stale requests
            if time() - info["started_at"] > RESPONSE_TIMEOUT:
                del self.pending_responses[track_id]
                continue

            try:
                resp = requests.get(
                    f"{BRIDGE_URL}/response/{track_id}",
                    timeout=5,
                )

                if resp.status_code == 200:
                    result = resp.json()
                    response_text = result.get("text", "")

                    if response_text:
                        del self.pending_responses[track_id]

                        await self.capability_worker.send_interrupt_signal()
                        await self.capability_worker.speak(
                            f"Response from terminal: {response_text[:200]}"
                        )

                        self.worker.editor_logging_handler.info(
                            f"[response] Delivered: {response_text[:80]}"
                        )

            except requests.RequestException:
                pass

    async def _check_delivery_queue(self):
        """Check for notifications needing voice delivery."""
        try:
            resp = requests.get(
                f"{BRIDGE_URL}/pending?consumer=openhome&type=notification",
                timeout=5,
            )

            if resp.status_code == 200:
                data = resp.json()
                messages = data.get("messages", [])

                for msg in messages:
                    text = msg.get("text", "")
                    source = msg.get("source", "hermes")
                    msg_id = msg.get("id", "")

                    if not text:
                        continue

                    await self.capability_worker.send_interrupt_signal()

                    prefix = f"{source} says: " if source != "hermes" else ""
                    await self.capability_worker.speak(f"{prefix}{text}")

                    if msg_id:
                        self._acknowledge(msg_id)

                    self.worker.editor_logging_handler.info(
                        f"[notify] Delivered {msg_id}: {text[:80]}"
                    )

        except requests.RequestException as e:
            self.worker.editor_logging_handler.error(f"[notify] Error: {e}")

    def _acknowledge(self, msg_id: str):
        try:
            requests.post(
                f"{BRIDGE_URL}/ack",
                json={"id": msg_id, "consumer": "openhome"},
                timeout=5,
            )
        except requests.RequestException:
            pass
