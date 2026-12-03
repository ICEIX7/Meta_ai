# Verified Spoken Reminders

NIVA creates reminders locally in the desktop application's `niva-reminders.json`.
Creation is confirmed only after the persisted ID, topic, due time and status have
been read back. Status questions read these records rather than asking an LLM to
guess whether a reminder exists. These are NIVA reminders, not Apple Clock or
Reminders entries.

Examples:

- `นีว่า เตือนกินข้าวตอนสิบโมง`
- `อีก 20 นาทีเตือนให้พัก`
- `ตั้งนาฬิกาปลุก 10:00 เรื่องประชุม Project 123`
- `ตอนนี้ตั้งนาฬิกาหรือยัง`

An alarm with an explicit time but no topic uses a generic timed reminder. NIVA
does not invent a topic from unrelated conversation. Missing time or topic for
an incomplete reminder is requested separately. Recurring schedules and named
weekdays are not supported by this parser. Clock times use Asia/Bangkok.

The desktop polls every second. Before dispatch it persists a delivery ID so
subsequent polls cannot duplicate that delivery. The notification and speech
include the saved topic. The renderer acknowledges speech only after playback
completes; cancelled, failed or skipped speech is not marked spoken. This is an
application playback acknowledgment, not proof that a person heard it.

Mute suppresses speech but retains notification delivery. Do Not Disturb defers
delivery until disabled. The app must remain running (a hidden window is fine),
and the Mac must be awake. Fully quitting or sleeping prevents an on-time alert;
pending overdue reminders are delivered when the app next runs and can poll.
macOS notification permissions also affect whether a system banner is shown.
Delivery claimed just before a crash is not automatically replayed, to avoid
duplicate speech. Records retain unconfirmed speech status in that case.

Coverage includes parser units and seconds, exact persisted readback, real
status lookup, due delivery, nonce-bound/idempotent speech acknowledgment,
muted/DND behavior, failure-before-dispatch and simulated browser playback.
Physical speaker audibility and macOS banner permission require a device test.
