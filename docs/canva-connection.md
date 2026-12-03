# Direct Canva Connection

## Setup Required From The Owner

Create a Canva developer integration and configure its OAuth credentials in the local backend .env (never in chat, frontend code or Git):

```env
CANVA_CLIENT_ID=
CANVA_CLIENT_SECRET=
CANVA_REDIRECT_URI=http://127.0.0.1:8000/integrations/canva/callback
CANVA_GENERATION_ENABLED=false
```

Register exactly the same callback URL in Canva. If NIVA selected another backend port, change both URLs to that port. Restart the backend, then use Settings > Canva > Connect in NIVA. The secret stays server-side; OAuth uses PKCE and single-use, expiring state. Credentials are saved with owner-only permissions in backend/data/canva-token.json, not returned through status APIs. Disconnect revokes Canva access before removing local credentials.

Required scopes: design:meta:read, design:content:read, design:content:write. The app lists/reads authorized designs. Generating a presentation requires the developer-preview generation API, an eligible account with design_generation capability, and AI credits. Enable CANVA_GENERATION_ENABLED only after checking that eligibility. Every generation still requires a visible owner approval before sending a brief or consuming credits.

When a creation request is approved NIVA starts a job, then checks its status for a bounded period. A job ID is not a completed design. Completion requires a successful Canva result containing a design ID. Changing chats stops UI polling, not the remote Canva job. Interrupted or long-running jobs must be inspected before retrying; do not create a duplicate blindly.

Current limitations: arbitrary editing of existing design elements is not implemented; edit requests must not silently create a new design. No account has been connected or charged during development tests. Unit tests use mocked Canva responses, so live authorization and entitlement remain owner acceptance steps.

Official references:
- https://www.canva.dev/docs/apps/rest-apis/authentication/
- https://www.canva.dev/docs/apps/rest-apis/reference/generations/create-design-generation-job/
- https://www.canva.dev/docs/apps/rest-apis/reference/generations/get-design-generation-job/

## Additional Reviewer

Settings lets the owner select an already-configured reviewer provider. The additional per-chat consent defaults off, resets when changing chats or reviewer, and does not authorize writes. Choosing a provider alone never sends the context. A reviewer sharing the primary provider is skipped. The current provider choice lasts for the backend process; REVIEW_PROVIDER in .env sets a restart default.
