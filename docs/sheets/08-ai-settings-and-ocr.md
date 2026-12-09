# 08 - Impostazioni AI e OCR

## Cosa fa
Ogni utente sceglie quale AI usare per tutor, esami e grafo, e quale per l'OCR (leggere immagini, PDF scansionati e inchiostro). Le chiavi API sono sue e restano cifrate sul server.

## Come funziona
- Provider (`backend/app/core/ai_settings/schemas.py`): `anthropic`, `gemini`, `claude_code` e `agy_gemini` (gli ultimi due senza chiave: usano la CLI gia loggata sul PC).
- `router.py` (`/api/lab/settings/ai`): `GET ""`, `PUT /keys/<provider>`, `DELETE /keys/<provider>`, `PUT /preference` (provider e modello principali), `PUT /ocr` (provider e modello OCR).
- `service.py`: `resolve_ocr` usa la scelta OCR, altrimenti quella principale; `None` se nessuna e usabile. Le preferenze stanno in una riga `ai_prefs` di `provider_credentials`.
- `core/provider_credentials/` + `core/crypto.py`: chiavi cifrate con Fernet; la chiave di cifratura e `CREDENTIALS_KEY`.
- CLI locali: `core/claude_cli.py` e `core/agy_cli.py`; si attivano solo con `CLAUDE_CODE_ENABLED`.
- OCR: `notes/importer/ocr.py` (`build_ocr`). Frontend: `settings/components/AiSettingsSection.tsx`. Contratto: `contracts/P11.providers.openapi.json`.

```mermaid
flowchart LR
  UI[AiSettingsSection] -->|PUT keys| S[ai_settings/service]
  S --> C[crypto.TokenCipher]
  C --> DB[(provider_credentials cifrato)]
  F[files / tutor / exams / graph] -->|user_ai, user_ocr_ai| S
```

## Come provarlo
1. Impostazioni -> AI: incolla una chiave Anthropic o Gemini e salva.
2. Scegli provider e modello; scegli anche il provider OCR.
3. Apri una chat del tutor: usa la scelta fatta.

## Cosa manca / non verificato
- Le chiavi non sono state provate contro i servizi reali in questa scheda.
- Se `CREDENTIALS_KEY` cambia, le chiavi salvate non si leggono piu (`decrypt` restituisce `None`).
- Le CLI condividono il login del PC: pensate per un solo proprietario in locale.
