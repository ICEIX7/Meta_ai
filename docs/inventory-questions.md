# Read-Only Inventory Questions

Questions such as `ตอนนี้ไอซ์เปิดโปรแกรมอะไรบ้าง` and
`นีว่าตอนนี้ไอซ์เปิดแท็บอะไรบ้างในกูเกิ้ลโคม` use a deterministic local read
before any app-open disambiguation or LLM request. They cannot inspect an app
for launch, open a website, or switch a browser tab as a side effect.

Application questions enumerate permitted running GUI application names only.
Tab questions skip non-browser window enumeration and, when a browser is named,
enumerate only that browser's normal windows. Existing context-awareness and
inventory-source settings still gate access; permission failures are not an
empty successful inventory. Unsupported/private/protected tabs are not exposed.

Replies contain actual names from a new snapshot, not an inference from the
foreground app. Data older than 30 seconds is rejected. A request waits no more
than eight seconds before reporting that current inventory is unavailable.
Late responses after a chat switch are discarded. Scoped snapshots do not
replace the background full inventory used for project association.

Unit tests cover the screenshot wording, app/tab scope, actual titles,
missing/stale/denied coverage and absence of write requests. Browser smoke
checks use a simulated desktop bridge on desktop/mobile viewports and assert
zero model calls and zero desktop/browser actions. macOS permissions and the
user's actual open apps/tabs require a live device check.
