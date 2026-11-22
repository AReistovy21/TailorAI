# Stato delle attività (2026-11-22)

## P1b Auth: backend fatto, in attesa del Figma

Branch `feat/P1b-auth` (da `test/p1-integration`, non spinto, nessuna PR). P1b.1 password (8 caratteri, maiuscola, speciale), P1b.2 codice di 6 cifre per email, P1b.3 Google e GitHub: committati, revisione `revisore` (Sonnet) fatta e corretta. Report: `docs/steps/P1b.md`. Controlli: 915 passati, 9 saltati, ruff e mypy strict verdi.

- **Da fare:** P1b.4 (schermate, `agy`) dopo i design FigCraft del proprietario. Il proprietario riavvia la sessione per abilitare i server MCP `figcraft` e `figcraft-app` di `.mcp.json`; poi si controlla che le viste coprano i casi del backend e si scrive il brief per `agy` dal contratto `contracts/P01.0.openapi.json`.
- **Decisione aperta:** `POST /signup` risponde ancora 409 per una email già registrata (si può sapere quali email hanno un account). Alternativa: sempre 202 più email al proprietario.
- **Nuove variabili d'ambiente:** `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`. Redirect da registrare: `http://localhost:5173/api/auth/oauth/<google|github>/callback`. Senza SMTP il codice va nel log del backend.
- **Ambiente locale (non nel repo):** container `tailor-test-pg2` (porta 56432, database `core_dev` migrato alla 0004, `core_test_p1b` per i test) e `tailor-dev-redis` (porta 56379, immagine locale `redis:7-alpine`). Backend con `python -m scripts.dev` dal venv, frontend con `node node_modules/vite/bin/vite.js` (pnpm non è nel PATH di Git Bash).
- **P1c (UI rifatta):** vedi `ROADMAP.md`. La first answer passa nella pagina singola del modello, con un benchmark eseguibile e salvato su quella scheda; scelta dei pesi e download semplificati.
- Con la UI attuale l'iscrizione non funziona (si aspetta la sessione subito dopo `POST /signup`).

Branch di integrazione: `test/p1-integration`, PR verso `new-scope` (mai `main`).

## P1: chiusa

La riga Done di `ROADMAP.md` è stata verificata sullo stack reale in due prove end-to-end (`docs/steps/P1.24.md`): iscrizione, download dal catalogo Setup (GGUF e cartella safetensors, SHA-256 verificato), vista Machines, risposta in streaming con llama.cpp (sessione gestita e integrato), Transformers su CPU e Ollama (openai-compatible).

Passi chiusi in questa sessione: P1.16 a P1.23 (incluse 1.18b, 1.23b), P1.24, P1.25, P1.26 (F1, F2, F4, F6), P1.27 (N1).

Controlli finali: backend 864 passati / 9 saltati, ruff, format, mypy strict verdi; frontend lint, tsc, 90 test, build verdi.

## Non verificato (limiti noti)

- Codice POSIX del process group (non eseguito su questa macchina, Windows).
- vLLM reale e Transformers su CUDA (nessun torch CUDA, nessun vLLM installato; il percorso VRAM `calibrated: true` non provato).
- Fallback su 400 con un vero vLLM senza chat template.
- Modelli con accesso ristretto (nessun `HF_TOKEN`).
- Installazione di un engine dal catalogo (`engines_catalog.json` vuoto: l'unica via nella UI è "Import engine").
- La UI è testata nei test con `fetch`/`EventSource` finti; i percorsi reali sono coperti solo dalle due prove P1.24.

## Limiti conosciuti, non corretti

- F3: `managed` risulta "Installato" anche senza sessione attiva.
- F5: la stima di velocità presume la GPU anche quando l'engine gira su CPU.
- Con "Token massimi" 256 la sessione gestita produce 257 token.
- Il motivo di un `generation_failed` è solo nel log del backend.
- `chat` su un GGUF base senza template usa il chatml di llama-server (si può scegliere `raw`); alcune build di llama.cpp potrebbero aggiungere un secondo BOS.

## Da fare

1. Rivedere e unire la PR su `new-scope`; il merge in `main` lo decide il proprietario.
2. Scegliere se correggere F3 e F5 in un passo a parte.
3. P2 (vedi `ROADMAP.md`): prima di partire, tabella di assegnazione da confermare.
4. Pulizia: worktree vecchi `TailorAI-p111`, `p112`, `p115` e due `.t3` (factory-TAILOR-46/47), database `core_test_21`, `core_test_23`, `core_test_26` nel container `tailor-test-pg2`.

## Note pratiche

- Non committare: `argomenti-studio.txt`, `engine.md`, `example.png` (file del proprietario, non tracciati).
- Test backend: container `tailor-test-pg2` (porta 56432, utente `postgres`, password da `docker exec tailor-test-pg2 printenv POSTGRES_PASSWORD`); `uv run python -m pytest`, `uv run python -m mypy --strict app`.
- `agy`: il completamento del comando in background non significa che abbia finito; controllare `tasklist | grep agy.exe`.
- Docker Desktop va avviato a mano; il container `tailor-test-pg` non parte (porta 55432 riservata da Windows).
- Una prova P1.24 ha scaricato per errore `redis:7` da Docker Hub (fuori dalle fonti autorizzate); rimossa dopo.
