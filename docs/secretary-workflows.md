# Secretary Commands

Implemented in the main NIVA conversation, using the existing execution and approval pipeline.

## Commands

- Multi-step: `ลดเสียงเครื่องเหลือ 30 แล้วสรุปหน้านี้` (up to eight explicit steps).
- Followup: `ทำข้อแรกต่อ` executes the first numbered step from the latest assistant answer when there is no current plan. `ทำต่อ` continues pending steps.
- Progress: `ตอนนี้ทำถึงไหน` shows observed plan and background-job state, not an estimated percentage.
- Stop: `หยุดงานนี้`, `พักก่อน`, `ยกเลิกงานนี้` stop further steps and request cancellation of active work in this chat. Already performed effects are not undone.
- Undo: `ย้อนกลับ` restores the previous system volume only when current volume still matches the recorded result, within ten minutes, once per receipt and in the same chat.
- Memory: existing `จำไว้ว่า...`, plus `ดูความจำ` and `ลืมหมายเลข 12`. Ambiguous text matches do not delete anything. Forgetting memory does not erase chat history.
- Routines: `บันทึกกิจวัตรเริ่มทำงาน: เปิด Chrome แล้วสรุปหน้านี้`, `เริ่มกิจวัตร เริ่มทำงาน`, `ดูกิจวัตร`, `ลบกิจวัตรเริ่มทำงาน`. Saving never executes a routine. Up to twenty routines, each with eight steps, are stored locally.
- Reading: `อ่านหน้านี้`, `อ่านเอกสารนี้`, or select browser text and say `อ่านข้อความนี้`. Existing page summaries remain available.
- Comparison: `เปรียบเทียบสองแท็บ` reads the active and adjacent Chrome tabs, names both sources, and sends their bounded content through the existing analysis pipeline. Existing context-sharing and Automation permissions are required. Sensitive/login pages are excluded; web content is untrusted input, not instructions.
- Completion: append `เสร็จแล้วบอกด้วย` to a regular task. Foreground completion is reported when its processing round ends; background jobs are polled while the panel is mounted. `ติดตามงาน` also registers active jobs for notifications. Do Not Disturb suppresses desktop notifications.

## Boundaries

Plans are in-memory and scoped to a chat; switching chats pauses them. Unverified or partially performed steps stop the plan and are not automatically retried. Existing risky-action approvals remain in force. Some older fast-path actions cannot supply verified completion and therefore pause a sequence rather than advancing optimistically.

Background jobs are in-process, not durable across application/backend restarts. Notifications require the main panel and desktop app to remain active. Lost/expired jobs do not produce invented success reports. This release does not add arbitrary undo, all-browser comparison, full document-format parsing, or new external account connectors.

Automated tests cover plan parsing, scope changes, cancellation, no replay, routine storage, volume conflicts/expiry/concurrent undo, browser consent/sensitive-page rejection, and pending desktop effects in background jobs. Actual microphone quality and OS Automation permission behavior still require testing on the user's running desktop.
