# NIVA Next Dashboard

Next.js dashboard for NIVA, the local assistant UI that connects to the AI-OS backend.

## Views

- Login
- Chat
- Planner View
- Task Graph
- Tool Monitor
- Memory Viewer
- Settings

## Run

Run the backend first:

```bash
cd ../backend
uv run uvicorn app.main:app --reload
```

Run the frontend:

```bash
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:3000
```

Default backend URL:

```text
http://127.0.0.1:8000
```

Override it with:

```text
NEXT_PUBLIC_BACKEND_URL=http://127.0.0.1:8000
```
