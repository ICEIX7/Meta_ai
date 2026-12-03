# YouTube Music Selection (v78)

The owner's default is now: a bare playback request such as "เปิดเพลงให้หน่อย"
authorizes selecting popular music without another preference interview. A bare
search request still asks for a target; a named search opens results, not autoplay.
Explicit genres and mood categories (including the follow-up "แนวสนุก") are
search categories, not literal song titles. Their highest-view eligible result
can play even when the genre word does not occur in that video's title.
Negations, explanations and unrelated pending tasks do not authorize playback.

For playback, NIVA searches, filters relevant candidates, excludes unsolicited
covers/karaoke/reactions/remixes/lyric variants, then selects the highest observed
view count. Official/phrase relevance breaks ties rather than beating a higher
view count among eligible matches. Explicit random requests retain random choice.
Explicit requests for a cover or other variant retain that requested variant.

With authenticated YouTube statistics, NIVA ranks returned matching candidates.
Without statistics, public HTML entries with placeholder zero views no longer
become a fake popularity ranking: the desktop opens results and reads visible
metadata from legacy video renderers or modern lockup elements, capped at 30 items.
English K/M/B and Thai view formats are supported. Displayed counts can be rounded.
Missing counts remain unknown; relevance is a labelled fallback, never evidence
of "most viewed". No global YouTube maximum or subjective "best song" is claimed.
This does not require a new paid YouTube API account.

Selection navigates only to HTTPS YouTube watch URLs with valid video IDs.
A selected ID, observed title, unmuted nonzero-volume player and advancing
playback time must agree before success. Search pages, stale metadata, changed
videos, ads, blocked autoplay and missing control permissions remain explicit
failures. Failure does not open repeated tabs or use global play/pause toggles.

Chrome requires the owner's Automation permission and Allow JavaScript from
Apple Events for the desktop's existing control transport. Unit tests cannot
establish those permissions or prove audible playback on the owner's speakers.
No physical speaker or live browser playback test is claimed in this release.
