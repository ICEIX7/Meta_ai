# Groq Free hybrid routing

NIVA can use a Groq Free account without sending every turn to the cloud.

## Roles

- Routine conversation and simple desktop/browser commands: local `qwen3:8b`.
- Analysis, planning and complex spoken requests: Groq `qwen/qwen3.8-27b`.
- Coding tasks and explicitly selected hard work: Groq `openai/gpt-oss-120b`.
- Speech recognition, speech output and vision remain local under the desktop
  text-only cloud profile.
- A local dialogue that produces no first token within eight seconds is
  cancelled and regenerated once with the pinned Groq smart model. This retries
  text generation only; browser, desktop and other tool actions are never run
  again. Unapproved compatible endpoints and paid providers are not eligible.
- Before local generation, NIVA checks whether Qwen is resident in Ollama. The
  warm first-token deadline stays at eight seconds; a cold model receives up to
  eighteen seconds to load. Total local generation is capped at thirty seconds.
  The existing one-minute keep-alive remains bounded so the 8B model does not
  occupy memory all day.
- Hermes and JEV remain planners/advisers. They do not bypass approvals or
  verification.

The desktop accepts only `https://api.groq.com/openai/v1`, refuses redirects,
and pins the two cloud model IDs above. A rate-limit response starts a five-minute
cooldown and the current request falls back to local Ollama. It never switches
to a paid model automatically.

If the local 8B model stalls and Groq reaches its free limit at the same time,
NIVA makes one final text-only attempt with the installed `qwen2.5:3b` model.
It uses a compact copy of the current context and never repeats tools, browser
actions, or desktop actions.

## Setup

Run `desktop/niva-desktop/configure-groq.command`, confirm `FREE`, and paste the
Groq key into the hidden Terminal prompt. The key is stored owner-only under the
NIVA application-support directory, outside the app bundle and repository.
Restart NIVA afterward. Configuring Groq makes it the active cloud profile;
Gemini remains supported but is not called automatically in this profile.

The app cannot inspect the account's billing state or guarantee future free-tier
availability. Keep the Groq project on its Free tier if paid usage is unwanted.
