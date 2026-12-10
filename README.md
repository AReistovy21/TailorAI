# TailorAI (hub di appunti, nome da decidere)

Hub per studiare: appunti e cartelle su disco, editor `.md` in stile Obsidian, upload di PDF, import di un vault Obsidian (anche con inchiostro Handwriting), connessione a Google Drive, tutor in chat con citazioni, esami, grafo della conoscenza. L'AI e quella dell'utente (chiavi sue, cifrate).

Le schede per le slide sono in `docs/sheets/`.

## Come si avvia

Servono Python 3.12+, `uv`, `pnpm`, PostgreSQL e Redis.

```bash
# Backend (da backend/)
uv run alembic -n core upgrade head             # migrazioni
uv run flask --app app.main run --debug         # server su :5000
uv run pytest                                   # test (i test DB vogliono TEST_CORE_DATABASE_URL)
uv run ruff check . && uv run mypy --strict app

# Frontend (da frontend/)
pnpm install
pnpm dev                                        # Vite, fa da proxy di /api verso localhost:5000
pnpm test && pnpm lint && pnpm build
```

### Variabili d'ambiente (solo i nomi, vedi `backend/app/core/settings.py`)

- Obbligatorie: `CORE_DATABASE_URL`, `REDIS_URL`, `ALLOWED_ORIGIN`.
- Dati e cifratura: `DATA_DIR` (vecchio nome `LAB_DATA_DIR`), `CREDENTIALS_KEY` (vecchio nome `HF_TOKEN_KEY`, chiave Fernet).
- Registrazione: `SIGNUP_ALLOWED_EMAILS`, `SIGNUP_REQUIRES_APPROVAL`, `ADMIN_EMAILS`, `TRUSTED_PROXY_HOPS`.
- Email: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`.
- Login social: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`.
- Drive: `GOOGLE_DRIVE_CLIENT_ID`, `GOOGLE_DRIVE_CLIENT_SECRET`, `GOOGLE_DRIVE_REDIRECT_URI`.
- CLI locali: `CLAUDE_CODE_ENABLED` (accende Claude Code e agy).
- Account CLI per utente: `CLI_HOMES=1` (ogni utente collega il proprio Claude Code / agy dalla web app; HOME separata in `<data>/cli-home/<userId>/<provider>/`; sostituisce `CLAUDE_CODE_ENABLED`). Limite: le CLI girano con lo stesso utente unix del backend.

Deploy (Caddy, gunicorn, Redis): `deploy/README.md`.

## Architettura in 10 righe

1. Un solo backend Flask (monolite modulare), un solo frontend React + Vite + Tailwind.
2. Strati per ogni funzione: router (HTTP) -> service (regole e DB) -> models (SQLAlchemy 2.0 async).
3. Database PostgreSQL "core" (utenti, note, file, chat, esami, grafo, job); migrazioni Alembic in `backend/migrations/core`.
4. Redis: sessioni, CSRF, limiti ai tentativi di login, stati OAuth monouso.
5. I file veri (md, pdf, immagini) stanno su disco in `DATA_DIR`; il DB tiene percorso e metadati.
6. Moduli in `backend/app/`: `core` (auth, job, AI settings), `notes`, `files`, `drive`, `search`, `tutor`, `exams`, `graph`.
7. I lavori lenti (sync Drive, costruzione grafo) sono job: POST che risponde 202, avanzamento su `/api/lab/jobs/<id>/stream` (SSE).
8. Il tutor risponde in streaming SSE; i modelli stanno dietro un adapter (Anthropic, Gemini, Claude Code CLI, agy).
9. API sotto `/api/auth/...` e `/api/lab/...`; contratti in `contracts/*.openapi.json`; errori `{"detail": {"code", "message"}}`.
10. Frontend per funzione in `frontend/src/features/<nome>/` (files, drive, tutor, exams, graph, settings).
