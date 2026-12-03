# Startup Greeting

The packaged Mac app already registers itself as a login item. On the first
renderer readiness after NIVA starts, it requests the fixed local greeting
`สวัสดีค่ะ นีว่าอยู่ตรงนี้แล้ว` without invoking a language model. Existing Thai
female narration and microphone echo/interruption guards handle the audio.
It does not claim that the microphone or model is ready.

The main process reads `kern.boottime` through a bounded `/usr/sbin/sysctl`
call. A private per-boot lease reserves delivery for 30 seconds. The renderer
acknowledges the first actual audio start; only then is the durable receipt
written. Failed synthesis before playback releases the matching lease, and a
renderer crash before playback can be retried after lease expiry. Late reports
from an older lease cannot settle a newer one. Existing legacy receipts are
retained to avoid replaying audio whose delivery is unknown.

Muted output and Do Not Disturb consume the greeting without speaking later.
Busy user work/speech defers admission. Retries are bounded to two playback
attempts within a 45-second startup window. Started or partially played speech
is never retried. The renderer checks busy/chat state again after the IPC
result, and unmount cancels pending delivery. Boot detection or storage
failure skips the greeting rather than endlessly trying. There is no new
microphone capture, system-volume change, notification or cloud call.

This is first NIVA startup per boot, not every unlock/wake or logout/login on
the same boot. Start acknowledgement is not proof of audible output, and a
crash between audio start and receipt acknowledgement remains an ambiguous
delivery window. No exactly-once physical audio guarantee is claimed.

macOS must allow NIVA in Login Items for automatic startup. Before login,
FileVault/unlock and actual machine sleep are outside this app's lifecycle.
Tests simulate startup, duplicate claims and quiet mode; they do not reboot
the owner's Mac or prove login-item approval on this installation.
