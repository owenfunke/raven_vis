# Raven Retrosynthesis Visualizer

Initial implementation scaffold for a mockup-aligned retrosynthesis MVP.

## Project Layout

- `backend/` FastAPI service that invokes Raven through SSH using environment-based confidential config.
- `frontend/` React + TypeScript app that follows the provided mockup and calls backend `/api/retrosynthesis`.
- `RavenEOH.md` project description.
- `Mockup.png` UI visual reference.

## Backend Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```powershell
cd backend
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and fill values.
4. Choose provider mode:

- `LLM_PROVIDER=raven` to execute through Raven SSH (default)
- `LLM_PROVIDER=openai` to use GPT temporarily

When using OpenAI mode, set at minimum `OPENAI_API_KEY`.
5. Run API:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Frontend Setup

1. Install dependencies:

```powershell
cd frontend
npm install
```

2. Copy `.env.example` to `.env` and set backend URL if needed.
3. Start frontend:

```powershell
npm run dev
```

## Confidential SSH Configuration

All SSH details and remote command templates live in backend environment variables. No host, user, key paths, or command strings should be hardcoded.

Required vars are documented in `backend/.env.example`.

## Temporary GPT Mode

Set `LLM_PROVIDER=openai` in backend `.env`, then configure:

- `OPENAI_API_KEY`
- `OPENAI_MODEL` (default `gpt-4o-mini`)

The API response schema remains the same, so frontend behavior does not change.
