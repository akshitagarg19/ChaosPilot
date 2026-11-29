# Run and deploy

## Local
```
pip install -r requirements.txt
cp .env.example .env            # fill in Flagsmith, LLM and REVIEWER_TOKENS
python -m pytest -q             # 17 tests
python -m uvicorn backend.main:app --reload
cd frontend && cp .env.example .env && npm install && npm run dev
```
Enter a reviewer token from `REVIEWER_TOKENS` (the part after `name:`) in the sidebar to approve, start runs and read the audit trail.

## Flagsmith
Create a multivariate flag `recovery_strategy` with values `standard_retry`, `exponential_backoff`, `circuit_breaker` (34/33/33).
Use the environment key for `FLAGSMITH_ENVIRONMENT_KEY`; the management/API key and project id are server-side only.
For long runs set `FLAGSMITH_LOCAL_EVAL=1` (needs a server-side environment key) to avoid one network call per request.

## Backend on Render
New Blueprint from this repo (uses `render.yaml`), then fill the secret env vars. Set `CORS_ORIGINS` to the Vercel URL.
Verify `GET /api/health`, then `GET /api/flags` (proves the management key works).

## Frontend on Vercel
Root directory `frontend`, framework Vite, env var `VITE_API_BASE_URL` = the Render URL. Redeploy after setting it.

## Run flow
Lab: create draft -> Ask for approval -> Approvals: approve -> Lab: Start run -> Results -> Propose rollout -> approve. Roll back from the audited proposal via `POST /api/rollback/propose`.
Local (non-Flagsmith) runs are dev-only and off unless `ENABLE_LOCAL_APPROVAL=1`.
