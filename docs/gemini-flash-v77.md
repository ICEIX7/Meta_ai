# Gemini Flash Text Cloud (v77)

The desktop supports `gemini-3.6-flash` through Google's official generateContent
API. Fast, smart, pro-labelled and coding routes all stay on this Flash model.
Hermes uses the same policy-selected text provider. Audio and images stay local;
cloud scope remains text and selected context. No extra local model is loaded.

Open `desktop/niva-desktop/configure-gemini.command` to enter the key in Terminal.
The prompt uses hidden credential entry, never command-line arguments or chat.
It requires confirmation of an AI Studio Free Tier project WITHOUT linked billing.
The profile is atomically stored with owner-only permissions outside the app bundle
at `~/Library/Application Support/niva-desktop/cloud-text.json`. Restart the new
desktop build after setup. Cancelling before entry leaves Typhoon unchanged.

The application cannot inspect Google's project billing status. The confirmation
is an owner assertion, NOT a billing guarantee. A free-tier eligible model used
with a billed project can incur charges. Google says free-tier content may be
used to improve products. Never use a billed key for this setup.

On 429 the provider stops with a quota message and a five-minute cooldown. It does
not retry, upgrade to Pro or fall back to a different service. Redirects and ambient
proxy settings are disabled for the credential-bearing request. Thinking is low,
output bounded, and thought parts are excluded from spoken/displayed replies.

Model availability and free quotas depend on the account and may change. Missing
model/key, authentication failure or exhausted quota must remain a visible failure.
No live Gemini response has been verified until the owner supplies a local key.

References:
- https://ai.google.dev/gemini-api/docs/pricing
- https://ai.google.dev/gemini-api/docs/billing
- https://ai.google.dev/gemini-api/docs/generate-content/thinking
