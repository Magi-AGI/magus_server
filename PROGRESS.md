# MAGUS Decision Server – Progress Snapshot

Date: 2025-11-12

## Context
- Nested repo: `neoterics/magus_server`
- Branch: `feature/magus-decision-server`
- Remote: `origin https://github.com/Magi-AGI/magus_server.git`
- Server tech: FastAPI + uvicorn; REST + WebSocket APIs; Python MVP engine with MAGUS-like modulators; optional MeTTa/Hyperon wiring via env flag.

## Implemented
- Endpoints
  - `GET /healthz`
  - `POST /api/v1/decision`
  - `WS /ws/decision`
- Engine (MVP)
  - Base utility from `expectedUtility` or weighted aggregation of `goalSatisfactions`.
  - Modulators: arousal, pleasure, dominance, focus, resolution, exteroception.
  - Optional MeTTa path (env `MAGUS_USE_METTA=1`), binds per‑candidate consideration OperationAtoms and calls `calculate-base-utility`; safe fallback to Python if Hyperon not present.
- Deployment assets
  - systemd unit: `deploy/systemd/magus.service`
  - Nginx conf: `deploy/nginx/magus.conf` (includes WS pass‑through)
- Docs & samples
  - README with usage, Unity HTTP/WS snippets, deployment notes
  - `client_example.py` for quick REST testing

## Key Files
- `main.py` – FastAPI app
- `engine.py` – MAGUS engine adapter (Python MVP + optional MeTTa)
- `schemas.py` – Pydantic models
- `requirements.txt` – runtime deps
- `deploy/systemd/magus.service` – example unit (update paths before use)
- `deploy/nginx/magus.conf` – example reverse proxy (WS enabled)
- `README.md` – instructions

## Run Locally
```
python -m venv .venv
. .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r neoterics/magus_server/requirements.txt
uvicorn neoterics.magus_server.main:app --host 0.0.0.0 --port 8080 --reload
```
- Swagger: http://localhost:8080/docs
- Optional MeTTa: `MAGUS_USE_METTA=1` (requires Hyperon 0.2.x installed on Linux/WSL)

## Production (EC2 + Nginx + Cloudflare)
- DNS: create `api.<domain>` (A record) → Elastic IP; Cloudflare proxy on (orange cloud).
- Cloudflare
  - Prefer SSL/TLS “Full (strict)” with an Origin Cert on the EC2 host; else “Flexible” (origin HTTP only).
  - Enable WebSockets; add cache bypass rules for `/api/*` and `/ws/*`.
- EC2
  - Security Group inbound: 80/443 (don’t expose 8080).
  - systemd: install `magus.service`, update `WorkingDirectory` and `ExecStart`, then `systemctl enable --now magus`.
  - Nginx: deploy `magus.conf` (WS headers in `/ws/`), test and reload.
  - TLS: if Full (strict), install Cloudflare Origin Cert+Key and use `listen 443 ssl http2;`.

## Next Steps (Open Items)
- Full M3 wiring: use metagoals/antigoals/overgoal in scoring; return explainability trace.
- Harden CORS to allowed origins.
- Add unit tests (engine + schemas) and CI health checks.
- Confirm Cloudflare mode (Flexible vs Full/strict) and finalize TLS server blocks.
- Optionally add rate limiting and auth (e.g., API token) in Nginx or app.

## Unity Integration Notes
- HTTP: UnityWebRequest to `/api/v1/decision` with JSON payload.
- WS: `wss://api.<domain>/ws/decision` for WebGL; `ws://` or `wss://` for native targets. Same request/response JSON.

---
This file captures the current state so we can resume quickly after restarting Codex.
