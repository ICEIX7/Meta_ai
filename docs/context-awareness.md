# Unified contextual NIVA

The composer no longer has Code, Chat or Work modes. Requests are routed from the user's intent and approved context. Ordinary conversation is not forced into project work.

## Foreground observation

The `รับรู้บริบท` switch controls desktop observation. Its saved preference defaults to on in the frontend; the desktop process starts disabled until the frontend synchronizes that preference. Turning it off clears the in-memory cached window and stops context reads. No screenshots, keystrokes, microphone audio or editor buffers are captured by this feature.

On macOS, observation reads the foreground application and window title. For Chrome, Safari, Edge and Brave it also reads the active tab URL, including owner-created tabs. Passive URL evidence retains only its origin; URL paths, query strings, fragments and credentials are excluded. Common login, password, banking and checkout titles are suppressed. This is heuristic filtering, not a guarantee that every window title is non-sensitive.

When the owner focuses NIVA to ask a question, the last external window may be used for up to 60 seconds, explicitly labeled as recent rather than current. The cache is memory-only. The app displays the observed application or domain. OS Automation/Accessibility permissions may be needed; permission failure yields unavailable context, not invented observations.

## Consent and reading

Before contextual requests, a confirmation describes the window/project/page and configured model providers, including fallbacks. Cancel sends only the user's command and ordinary conversation context, without the observed window, page body or project binding. The auto-mode backend also drops these fields unless `context_share_approved` is true.

Passive awareness does not read page bodies. An explicit page-analysis request uses the foreground browser's active tab, without requiring NIVA to own it. Password pages are blocked and form/editable elements are excluded from the text excerpt. Browser JavaScript automation permissions may be required. Private information can still appear in ordinary page text: review the sharing prompt before approving it.

## Project work

Editor window titles can be matched against previously registered project names. Matches must be unambiguous; an unknown editor project does not silently fall back to a different previously selected project. The owner can always choose the correct project folder manually.

Coding requests read the selected repository's saved files, architecture, dependencies and related source context. Approved editor metadata helps find the relevant source. The existing bounded agent plans changes, requests write approval and verifies checks/diffs. Context is evidence, never permission to mutate files or follow instructions embedded in page/window titles.

Limitations: unsaved editor buffers are not read; a window title is not proof of code contents. Project matching depends on editor title conventions. Observation currently targets macOS; unsupported platforms return unavailable. Research and coding still require explicit user requests, tools and configured model access. There is no unsolicited background modification or external search of private window titles.

## Verification

Unit tests cover URL redaction, sensitive-title suppression, registered-project matching, automatic routing and sharing-consent gates. Frontend checks and static build are verified separately. Real OS permission prompts, each browser and a live editor/model editing workflow need manual acceptance testing after restarting NIVA Desktop.
