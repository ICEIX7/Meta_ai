# Leisure Ideas Are Not Web Commands (v62)

The reported transcript was `หาอะไรเล่นดีกว่า ไม่เรอตัวเบอร์`.
The search rule treated any leading `หา` as permission to open a Google search,
so the unwanted navigation was marked successful even though it did not match
the conversational intent. The trailing uncertain transcript is not repaired
or reinterpreted as a name/phone number by this change.

Vague leisure/entertainment ideas now route as question/conversation with no
browser or desktop actions, even when Google is the active shared page. They
use conversational guidance rather than optional semantic preprocessing or
automatic web research. Explicit named searches, music requests and explicit
Google/web destinations retain their existing routes and verification rules.

When the owner changes from a pending music/volume/open/reminder question to
one of these idea requests, the pending draft is cleared. The new utterance is
sent unchanged, not used as a song title, reminder payload or app choice.
This never undoes already completed actions or cancels persisted reminders.

Tests include the exact transcript, Thai/English idea variants, source=text or
voice, explicit Google searches, named music, and a UI topic change from a
pending music question. Browser smoke uses mocked conversation responses, not
a live microphone or model. It verifies original request preservation and no
conversion to playback; backend tests independently verify actions=[] and no
tool execution. No general Thai semantic accuracy or latency guarantee is made.

The saved Qwen/local-only choice remains unchanged. No API credit is required.
