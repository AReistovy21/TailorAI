# Stato delle attività (2026-11-22)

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
