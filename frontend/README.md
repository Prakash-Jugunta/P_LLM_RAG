# React frontend

A React + Vite + TypeScript client for the Document Intelligence Platform. The existing Streamlit UI is still available.

## Run on Windows (PowerShell)

Requires Node.js 22.12 or newer. Make sure your PostgreSQL container is running.

Terminal 1 — from the project root, start the API using your existing virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn rag_platform.api.app:create_app --factory --host 127.0.0.1 --port 8000
```

Terminal 2 — from the project root, start the frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. Register or sign in, then upload documents and ask questions.

To check TypeScript and create a production build:

```powershell
npm run build
npm run preview
```

If PowerShell blocks activation of the virtual environment, start the API directly with `.\.venv\Scripts\uvicorn.exe rag_platform.api.app:create_app --factory --host 127.0.0.1 --port 8000`.

## Connect to the API

By default, the browser calls `/api/...`. Vite forwards these requests to `http://127.0.0.1:8000` and removes `/api`, so no backend CORS change is needed. The development server and `npm run preview` both use this proxy.

For another API location, copy `frontend/.env.example` to `frontend/.env.local`, set `VITE_API_URL` to the API base URL, and restart Vite. A direct cross-origin connection requires the API to allow that origin. A static production host must also provide its own reverse proxy or use `VITE_API_URL` at build time.

## Folder layout

| Path | Responsibility |
|---|---|
| `src/main.tsx`, `src/App.tsx` | Entry point; choose between sign-in and the workspace |
| `src/api/types.ts` | TypeScript versions of the backend Pydantic schemas |
| `src/api/client.ts` | All HTTP requests and error handling |
| `src/api/session.ts` | Stores the JWT in `sessionStorage` for the current tab |
| `src/hooks/` | Authentication, document loading/polling, and chat state |
| `src/pages/` | Sign-in/registration page and the main workspace |
| `src/components/` | Upload, document list, chat, and answers with citations |
| `src/index.css` | Plain CSS, including responsive styles |

Read `src/App.tsx` first, then follow the hooks into `src/api/client.ts`. Chat history lasts only while the workspace is open because each API query is independent.
