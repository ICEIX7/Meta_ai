# Conversation Clarification (v60)

The screenshot's utterance beginning `ดูอะไรดี` was routed to an optional Thai
semantic model before selecting the main response profile. The helper could
spend its generation deadline proposing near-identical paraphrases, which the
service then presented as alternatives and returned as clarification_required.

Changes:

- Everyday watch/listen/eat/read/free-time recommendation questions bypass the
  optional semantic pass and use the normal conversational response path.
- Recommendation questions are not authorization to open a player, buy, send,
  delete or otherwise run tools. Mixed-action and health/financial requests do
  not receive this shortcut. Existing target and approval checks remain.
- The semantic helper is optional and limited to 3 seconds. On timeout its
  request is cancelled and the original wording is preserved. A helper timeout
  alone is not evidence of ambiguity and does not force a clarification.
- Real unresolved requests ask one short question, not a slash-separated list
  of model paraphrases. Existing action requests still state no action occurred.
- Conversation continues using current-chat history; no ASR wording is silently
  corrected. This change does not prove acoustic transcription accuracy.

The 3-second limit covers the optional helper only, not context gathering,
model loading, main generation, transcription or speech output. No claim that
every voice turn is faster than three seconds is made.

The owner's saved local Qwen selection is preserved; this release neither
re-enables GPT nor spends API credit. New protocol prevents reuse of an older
backend that still has the paraphrase-selection behavior.
