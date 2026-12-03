# GPT Text Cloud Opt-In (v59)

Owner explicitly approved OpenAI API text and necessary selected context on
2026-10-24, including usage charges. Desktop consent is stored in
userData/cloud-text.json, mode 0600, outside the application bundle. The setup
script copies only the existing OpenAI credential, never the complete .env.
No credential is returned to the renderer or embedded in a packaged release.
The file is owner-readable plaintext, not Keychain encryption; protect the Mac
account and its backups. Fresh installations without that profile remain local.

## Routing And Boundaries

- Primary conversation, planning and coding: `gpt-6.1-sol`, reasoning effort low.
- Deterministic simple machine actions can still use local handlers/Qwen.
- Speech recognition and synthesis remain local; remote voice is not enabled.
- Only the official HTTPS api.openai.com/v1 text endpoint is allowed, apart
  from loopback Ollama. Other cloud providers and image/audio model inputs
  remain blocked in desktop mode. Tool approvals are unchanged.
- Fast text output budget: 2048 completion tokens; other profiles: 4096.
- Requests set store=false and do not automatically retry. This setting is not
  a promise of zero provider-side logging or retention.
- Existing context-selection controls still determine what context accompanies
  a request. Text may include recent conversation and selected document/code
  excerpts; raw audio is not sent by this change.

Settings > Connected services > Primary brain can switch back to local Qwen.
Re-enabling GPT asks for explicit confirmation of data transfer and API costs.
Changes persist atomically and future OpenAI calls from earlier request
snapshots are also blocked after disabling. Already sent requests cannot be
unsent. Backend reuse requires protocol and the matching limited-cloud policy.

## Actual Account Verification

The existing credential could read model metadata for gpt-6.1-sol (HTTP 200).
A short synthetic generation request returned HTTP 429:
`type=insufficient_quota`, `code=credit_balance_exhausted`.
**No successful GPT text generation was demonstrated.** API credit must be
replenished before GPT can answer. This is not repaired by increasing NIVA's
timeout. NIVA reports this as a credit problem rather than a generic timeout
or a successful GPT response; it does not silently substitute Qwen for a quota
failure. Quota errors suppress further requests for five minutes. After adding
credit, explicitly select local then GPT again, or restart NIVA, to retry.

## Official References Checked

- https://developers.openai.com/api/docs/models/gpt-6.1-sol
- https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create

Tests use fake credentials and mocked HTTP except for the disclosed metadata
and short synthetic generation probes. Live microphone and OS permission flows
were not retested in this change.
