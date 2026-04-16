# OpenHome SDK Reference — Quick Reference for OpenClaw Bridge

Source: https://docs.openhome.com/OpenHome_SDK_Reference

## Runtime Objects

| Object | Purpose |
|--------|---------|
| `self.capability_worker` | SDK — I/O, speech, audio, LLM, files, flow control |
| `self.worker` | Agent — logging, session management, memory, user info |

## Entry Points

| File | Signature | When |
|------|-----------|------|
| `main.py` | `call(self, worker)` | Triggered by voice/hotword |
| `background.py` | `call(self, worker, background_daemon_mode)` | Auto-starts on session |

## Speaking & Listening

| Method | Async | Purpose |
|--------|-------|---------|
| `speak(text)` | yes | TTS to user |
| `text_to_speech(prompt, voice_id)` | yes | TTS with specific voice |
| `user_response()` | yes | Wait for user input |
| `wait_for_complete_transcription()` | yes | Capture long-form input |
| `run_io_loop(text)` | yes | speak() + user_response() |
| `run_confirmation_loop(text)` | yes | Loops until yes/no |

## LLM

| Method | Async | Purpose |
|--------|-------|---------|
| `text_to_text_response(prompt, history, system)` | **NO** | LLM call — NEVER await |

## Audio

| Method | Purpose |
|--------|---------|
| `play_audio(bytes)` | Play audio bytes |
| `play_from_audio_file(name)` | Play bundled MP3 |
| `start_audio_recording()` | Begin recording |
| `stop_audio_recording()` | End recording |
| `get_audio_recording()` | Get WAV bytes |

### Music Mode (for long audio)

```python
self.worker.music_mode_event.set()
await self.capability_worker.send_data_over_websocket("music-mode", {"mode": "on"})
# ... play audio ...
await self.capability_worker.send_data_over_websocket("music-mode", {"mode": "off"})
self.worker.music_mode_event.clear()
```

## Storage

### File Storage
- `write_file(path, content, in_ability_directory=False)` — defaults to append
- Use `mode="w"` or delete-then-write for JSON
- `in_ability_directory=False` = shared user data

### Key-Value (Context Storage)
- `create_key(name, value)` / `update_key(name, value)`
- `get_single_key(name)` / `get_all_keys()`

## Flow Control

| Method | Purpose |
|--------|---------|
| `resume_normal_flow()` | **REQUIRED** for skills — return control to agent |
| `send_interrupt_signal()` | Stop current output (daemon use) |
| `session_tasks.sleep(secs)` | Daemon-safe sleep (NOT asyncio.sleep) |
| `session_tasks.create(coro)` | Launch managed task |

## User Info

| Method | Purpose |
|--------|---------|
| `get_timezone()` | User's local timezone |
| `get_token(platform)` | OAuth for google/slack/discord/microsoft/tesla |
| `get_api_keys()` | User's custom API keys |
| `get_full_message_history()` | Session transcript |
| `update_personality_agent_prompt(text)` | Durable personality instructions |

## Blocked Patterns

| Blocked | Alternative |
|---------|-------------|
| `print()` | `editor_logging_handler` |
| `open()` | File Storage API |
| `asyncio.sleep()` | `session_tasks.sleep()` |
| `redis` | Key-value storage |
| `exec()`, `eval()` | — |
| `pickle` | — |
