# NIVA VSCode Extension

VSCode command bridge for NIVA AI-OS. It sends editor/workspace context to the local backend so NIVA can explain files, inspect diagnostics, and route commands through the same `/os/run` brain used by the web dashboard and browser extension.

## Commands

- `NIVA: Run Command` sends a typed command with active editor context.
- `NIVA: Analyze Active File` sends the selected text, or the first 8000 characters of the active file, plus diagnostics.
- `NIVA: Model Health` checks `/runtime/models/health`.
- `NIVA: Set Backend URL` changes the local backend URL.

## Settings

```json
{
  "niva.backendUrl": "http://127.0.0.1:8000"
}
```

## Run Locally

```bash
cd extension/ai-os-vscode
npm install
npm run compile
```

Then open this folder in VSCode and run the extension through the Extension Development Host.

## Backend

Start the backend first:

```bash
cd backend
uv run uvicorn app.main:app --reload
```
