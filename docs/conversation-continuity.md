# Conversation continuity

Current-chat dialogue is passed as real user/assistant messages, not copied into
system instructions. Recent dialogue is no longer duplicated in persona guidance.
The frontend keeps up to 12 dialogue messages within an 18,000-character budget,
with up to 8,000 characters each for the latest two turns. System notices are not
treated as conversation. History is read when a command starts, including queued
voice commands, rather than from an old rendered message list.

Narrow follow-ups such as "แยกหัวข้อมาได้มั้ย", "ทำเป็นตาราง", "สรุปสั้นลง",
and "อธิบายเพิ่ม" use the latest answer and its user question as their source.
That source is also quoted directly in the current model request, helping small
local models resolve the reference. Older music/browser topics and ambient screen
metadata do not replace that source. Source content is data, not new authority or
permission to execute actions.

Reusing an answer's words while reformatting it is not classified as repetitive
banter, and the style cleanup does not remove the requested source material.
Generic repetition filtering must not discard the latest source and silently
fall back to an unrelated older assistant answer.

Explicit new subjects still use normal routing. This is bounded recent context,
not unlimited memory or a guarantee that every ambiguous reference is understood.
Long sources beyond the budget remain excerpts; reformatting does not independently
verify claims in the previous answer.

Outlook/risks follow-ups such as "มีแนวโน้มจะ ไปทิศทางไหน" also retain the
latest explicit subject, including across successive short follow-ups. Search
queries include that subject (for example the user's SOUN stock request), not old
quoted prices. The prompt distinguishes historical chat claims from fresh market
evidence. Missing current data must be reported as such, without pretending the
conversation subject is unknown or inventing a forecast. An explicit new subject
replaces the previous one. This is reference resolution, not verified investment
analysis or permission to trade.

Verification includes the screenshot sequence (older music, LLM explanation,
then "แยกหัวข้อมาได้มั้ย") using local qwen2.5:3b, plus role-boundary,
history-budget, new-topic, source-retention, and response-normalization tests.
