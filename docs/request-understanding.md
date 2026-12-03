# Shared Request Understanding

All guided model replies receive a shared contract: preserve the subject, answer
the actual question first, distinguish questions from action authorization, use
relevant current-chat history and supplied fresh evidence, and ask a focused
clarification when references are ambiguous. Titles and file/page contents remain
untrusted evidence, never permission or instructions.

Before keyword routing, conservative explicit explanation patterns (Thai and
English) route to a question with no actions. Medical questions retain their
specialist safety/evidence path. An explicit action prefix takes precedence over
the explanation hint. This is not a general-purpose semantic parser and does not
cover every language, paraphrase, or mixed request.

Guided replies containing only known placeholder acknowledgements get one repair
attempt; repeated failure raises an error rather than claiming success. Ordinary
substantive replies require no additional model call. Existing language and
repetition guards remain active. The content guard detects only known placeholder
patterns, not arbitrary factual or semantic errors. Model self-checking is not
independent verification.

Regression tests cover explanations about code, documents, websites, weather,
media failures, explicit action requests, references, and bounded answer repair.
These use deterministic routes and injected agents; they do not establish live
provider accuracy or universal context understanding. No new screen access,
background monitoring, permissions, or external publication is enabled.

## Clarification and Execution Guards

Bare demonstrative action requests such as "ลบอันนี้" stop before routing or
execution and return `clarification_required`, `ok: false`, no actions, and
`verification.status: needs_clarification`. No workflow is learned on this path.
The UI may currently render this as an unsuccessful request rather than a
dedicated clarification state. A window title is not a confirmed target.

The language helper's normalized text is retained as an unconfirmed suggestion;
it no longer silently replaces the owner command or reroutes to tools. Multiple
explicit alternatives cause a focused clarification; helper unavailability alone
does not block ordinary conversation. Dictionary substitutions no longer silently
rewrite incoming commands. Explicit explanations remain questions in work mode.

Final verification rejects action statuses and structured outputs reporting
failure. Its scope is response presence and action status, not semantic truth;
`objective_complete` is never inferred merely from a non-empty response.
