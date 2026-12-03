# Background Assistant and Display Control

NIVA remains a visible, user-controlled menu-bar application, not a root daemon or hidden system implant. Closing its window hides it without destroying the microphone renderer. Quit NIVA still ends the assistant. The microphone control and Do Not Disturb remain unchanged.

While background listening is enabled, Electron's `prevent-app-suspension` keeps the application active while allowing display sleep. It is released when background listening is disabled or the app quits. This can increase battery use. It does not override forced system sleep, shutdown, or lid-close behavior.

## Voice Commands

- `นีว่า ปิดจอ` / `ดับหน้าจอ`: invokes only `/usr/bin/pmset displaysleepnow`.
- `นีว่า เปิดจอ` / `ปลุกหน้าจอ`: invokes `/usr/bin/caffeinate -u -t 1`.
- An accepted wake-word call also requests display wake, including a wake word followed by a command. Unaddressed background speech does not intentionally wake the display.

Success means the OS command returned, not visual confirmation of the panel. The spoken result explicitly describes a request. Waking the display does not unlock macOS, type passwords, or change screen-lock/security settings. A powered-off or sleeping machine cannot run local speech recognition. Keep the lid open and the microphone enabled to use voice while only the display is dark.

## Login Startup

Packaged NIVA registers itself with `app.setLoginItemSettings` on startup. The menu-bar `Start NIVA at Login` checkbox disables this and persists the preference. Registration is checked with `getLoginItemSettings`; an unavailable/unconfirmed or approval-required state is shown in the menu instead of claiming installation succeeded. macOS may require approval in Login Items. The locally ad-hoc-signed, non-notarized build cannot guarantee login registration on every macOS installation. Startup occurs after user login, not before login or after shutdown without login. Use the current application build and do not remove its bundle if it is registered as a login item.

## Verification

Mocked unit tests verify exact allowlisted commands, bounded timeouts, error reporting, short-command parsing, and existing background lifecycle wiring. Actual display sleep/wake, continued microphone capture while dark, locked-screen behavior, and login/reboot must be tested on the physical Mac; tests do not turn off the user's display.

References: https://www.electronjs.org/docs/latest/api/power-save-blocker and https://www.electronjs.org/docs/latest/api/app#appsetloginitemsettingssettings ; local macOS `man caffeinate` and `man pmset`.
