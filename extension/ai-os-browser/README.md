# NIVA Browser Extension

Popup chat extension for Chrome/Edge that follows the user across browser tabs and sends commands to the local AI-OS backend.

## What It Does

- Injects a floating NIVA button on normal web pages
- Opens a green-white NIVA popup chat panel on each tab
- Sends commands to `POST /os/run`
- Supports Fast/Smart profile switching in settings
- Shows model health from `GET /runtime/models/health`
- Shows approval before running web automation actions
- Can click, fill, press, scroll, and extract page text after approval
- Adds page context to each command:
  - page title
  - page URL
  - selected text
- visible page text excerpt
  - recent popup conversation history

## Run Locally

1. Start the backend:

```bash
cd ../../backend
uv run uvicorn app.main:app --reload
```

2. Open Chrome or Edge extension settings.
3. Enable Developer Mode.
4. Choose "Load unpacked".
5. Select this folder:

```text
extension/ai-os-browser
```

6. Open any normal website and click the NIVA button at the bottom-right.

## Notes

- The extension cannot inject into restricted pages such as `chrome://`, browser stores, or some internal pages.
- Commands are sent to `http://127.0.0.1:8000` by default.
- Deep browser automation now starts in the extension content script and requires approval before execution.
- Backend planning can return JSON `web_actions`, and the extension will ask for approval before running them.

## Direct Automation Commands

These commands run locally in the current tab after you approve them:

```text
/click visible button text
/click-selector button.primary
/fill input[name="q"] | search text
/type textarea | hello
/press Enter
/scroll down
/scroll up
/extract
```

Backend/AI response can also return:

```json
{
  "web_actions": [
    {
      "type": "click_text",
      "text": "Sign in"
    },
    {
      "type": "fill",
      "selector": "input[name='q']",
      "value": "NIVA"
    }
  ]
}
```
