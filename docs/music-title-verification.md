# Music Title Verification

The owner-confirmed title `Lost Stars` accepts the scoped spellings `ลอสตา`
and `loststars`. Wake-prefix variants, including `ในว่า`, are removed from a
music search command, not from arbitrary Thai prose. This is a known-title
correction, not proof of generally accurate English ASR or fuzzy name repair.

Named YouTube requests require all title query terms to match the candidate.
An unrelated first result is rejected. Generic random music requests retain
their existing random-selection behavior. Public-page and API search results
are candidate metadata, never playback evidence.

The desktop checks the player's current video ID against the watch URL and
reads its actual title. Ads, missing/stale metadata, title mismatch, paused
or ended media cannot be reported as successful named playback. The title
and video ID travel through the desktop bridge's postcondition verification.
Chat and speech report that observed title after confirmed playback, rather
than a search title or the generic "command succeeded" message.

Backend wording before desktop execution says a candidate was selected and
is being opened; it no longer claims that playback has already succeeded.
If matching fails, speech asks for the artist instead of opening an unrelated
result. Playback verification uses player state, not microphone audibility.

## Generic Music And Playback Failures

The screenshot command `นี่ว่าเปิด YouTube ให้หน่อย เพลงอะไรก็ได้` treats
the leading platform as a destination and resolves to generic music, not a
song named YouTube. A named song after the same destination still retains
its title. Generic selection does not require the search phrase to appear
in the actual player's title; playback still requires its matching video ID,
observed title and playing state.

Chrome JavaScript/Automation permission errors and a missing pinned tab stop
immediately with an actionable message. Browser exceptions are no longer
silently swallowed into a playback timeout. Bounded polling retains its last
observed cause: advertisement, metadata loading, player loading, navigation
loading or blocked playback. No global play/pause toggle is used. These are
unit-tested outcomes, not confirmation that live YouTube playback succeeds.

## Artist Requests

Explicit `เพลงของ ...` / `songs by ...` requests carry `musicRequestKind=artist`.
A whitespace-separated trailing NIVA wake address is removed before searching.
The screenshot's exact Katy Perry Thai transliteration and a bounded list of
equivalent spellings canonicalize only in artist requests; unknown artists and
ordinary song titles are not guessed. Artist query terms must still match the
candidate and actual player title. Failure asks for a song title, rather than
asking for the artist that was already supplied. Tests cover the screenshot,
unknown names, song-title preservation, unrelated search results and failure
wording. This does not certify broader ASR accuracy or live playback.

Unit tests cover the screenshot's exact command, title matching, unrelated
results, actual player titles, stale IDs, ads, missing metadata and failed
playback. Browser smoke tests use simulated bridge/postcondition data on
desktop and mobile viewports. They do not certify a live YouTube session.

## Track Transport

Explicit leading requests such as `เพลงถัดไป`, `เปลี่ยนเพลงหน้า`, `ข้ามเพลง`,
`เพลงก่อนหน้า`, `next song` and `previous track` route to media transport
before incidental coding keywords such as `Test`. They do not request code
or require a project. Explanations and code requests mentioning these phrases
are not interpreted as leading media commands.

The existing read-only YouTube inventory selects an unambiguous normal tab.
Only one visible/enabled next/previous control is clicked, guarded by its
browser, window ID, tab ID and original URL. Readback remains pinned to that
same tab, permits its expected YouTube navigation, and requires a changed
video ID, matching player metadata and playing state. Readback never clicks
again. Missing controls, ads, unchanged/stale/paused media and inaccessible or
ambiguous tabs cannot produce a success claim. Reported speech uses the newly
observed title, not the old tab title or a guessed song name.
