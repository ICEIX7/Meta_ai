# YouTube Playback and Local Model Consistency (v63)

## Scope

A music request must navigate to its managed Chrome tab, start playback, verify
the selected video and report the observed song title. An unavailable player or
search result is not successful playback. Desktop model selection must match the
local profiles reported by a backend before reusing that backend.

## Fixes

- Player metadata now has independent, ID-matched fallbacks: player video data,
  player response details, watch-page player data and structured VideoObject
  metadata. A browser title or search title alone is never sufficient.
- Explicit play can run while metadata is unavailable. A stale player ID or
  known title mismatch still blocks playback. Advertisements remain unverified.
- Success requires two consecutive observations of the same song with advancing
  playback time, ready media, nonzero player volume and no seek in progress.
- Playback polling executes only against the owned tab, without repeatedly
  activating Chrome or stealing focus.
- Health/build reports both local text profiles. Desktop refuses reuse when
  either profile differs from its requested primary local model.
- The workspace .env now selects Qwen3 8B for both text profiles and enforces
  local models and local speech. Credentials are not removed or bundled.
- The desktop and backend protocol is 2026-10-25-playback-model-v63.

## Verification

Desktop regression tests cover all metadata fallbacks, delayed metadata,
stale identities, blocked/zero-volume playback, advertisements, frozen playback
and model-profile compatibility. Backend tests cover the health contract.

A headless Chrome smoke test serves a local page at a mocked YouTube origin with
a real HTML media element. Metadata appears only after playback begins. The test
checks actual media time progression and rejection of a stale player. This is not
a live YouTube/Apple Events test or evidence that the physical speakers are audible.

Restart the running application to load this version. An already-running older
Electron instance can receive a second launch without replacing its loaded code.
