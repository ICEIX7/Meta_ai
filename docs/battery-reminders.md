# Model-Written Full-Charge Reminders

When macOS reports an available reading of exactly 100 percent with AC power connected, NIVA requests a new Thai reminder from the configured local Ollama fast model. The request contains only a round number, a rotating delivery-style hint, and up to eight recent reminder texts; no conversation history, screen content, audio, or files are sent. This helper does not change the active conversation's model/profile or execute tools. Non-loopback Ollama endpoints are excluded.

The model returns structured JSON. Text must mention a full charge and unplugging, fit the length bound, avoid recently similar wording, and pass checks against alarmist claims or fabricated numerical readings. The prompt asks for friendly variation, including light banter, without claiming that staying plugged in necessarily damages the battery or that a full battery cannot accept electricity. These checks reduce unwanted output, but are not a proof of semantic correctness or unlimited novelty.

The first reminder is eligible on a full-charge reading. Subsequent reminders are spaced at least five minutes apart (subject to the battery polling interval), replacing the previous fixed eighteen-line, one-minute loop. A full-charge plug-in does not also produce a redundant plug-in announcement. Mute and Do Not Disturb are respected; the full-charge reminder is not a critical alert.

The generation request is bounded to six seconds on the backend and seven seconds on the desktop. If the model is unavailable, slow, invalid or repetitive, a varied local fallback keeps the reminder usable; diagnostic metadata distinguishes `local_model` from `fallback`. No real-model latency/voice quality is claimed from mocked tests.

Before speaking, the battery is read again and suppression/mute/DND/quit state is checked. Concurrent polls cannot launch duplicate generations. Unplugging, suppressing the charge reminder, or quitting invalidates pending output. Existing `ไม่ต้องเตือนเรื่องชาร์จ` / `ยังไม่ถอด` commands keep suppressing reminders for the current charging session. No battery charge limit, power-management settings or physical charger state is changed automatically.

Reminder history is bounded to twenty-four lines in memory and resets with the process; this does not promise never to repeat across restarts. Tests cover model payload/profile isolation, local-only access, wording validation, cooldown, concurrency, stale output, mute/suppression, and fallback variation.

Battery wording context: https://support.apple.com/en-ie/102338 (Optimised Battery Charging).
