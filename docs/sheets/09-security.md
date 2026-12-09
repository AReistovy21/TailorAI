# 09 - Sicurezza

## Cosa fa
Cosa e protetto e come. Ogni punto indica il file.

## Come funziona
- **Sessioni**: cookie `session` lato server in Redis (`core/sessions.py`), `httponly`, `SameSite=Lax`, `secure` su HTTPS (`core/auth/router.py`). Nessun JWT in `localStorage`.
- **Password**: Argon2id (`core/security.py`). Limite ai tentativi falliti (`MAX_FAILED_ATTEMPTS = 5`, `core/auth/service.py`). Codici email con massimo di tentativi e invii (`core/auth/verification.py`).
- **CSRF**: ogni richiesta che modifica sotto `/api/auth/` e `/api/lab/` richiede `X-CSRF-Token` uguale a quello della sessione, confrontato con `hmac.compare_digest` (`core/auth/csrf.py`); token da `GET /api/auth/csrf`.
- **Accesso**: `@require_login` su ogni route fuori da `/api/auth`; ogni funzione dei service prende l'id del proprietario (isolamento tra utenti). Registrazione con approvazione opzionale (`SIGNUP_REQUIRES_APPROVAL`, `ADMIN_EMAILS`).
- **Token cifrati**: chiavi AI e refresh token Drive cifrati con Fernet (`core/crypto.py`, `core/provider_credentials/`); mai nelle risposte.
- **PKCE e state OAuth**: `state` e `verifier` casuali, monouso, con scadenza in Redis, legati al browser da un cookie (`drive/service.py`, `core/auth/oauth_service.py`).
- **Percorsi**: `files/paths.py` accetta un nome per volta (niente `/`, `..`, nomi riservati Windows, nomi che iniziano con punto), rifiuta symlink e verifica che il percorso resti nella cartella dell'utente (`safe_path`). Nomi Drive: `drive/names.py`.
- **Limiti di dimensione**: md 2 MiB, PDF 50 MiB (con controllo `%PDF-`), immagini 10 MiB; vault 200 file / 200 MiB; inchiostro 5 MiB, 20.000 tratti; testo Drive 2 MiB; sync Drive 500 file / 1 GiB / 30 min; output CLI 4 MiB.
- **Prompt injection**: il testo delle note nel tutor e racchiuso in tag `<note id= title=>` e il modello e istruito a trattarlo come dato (`tutor/tools.py: wrap_note`, stesso schema in `exams/service.py`); i tool vedono solo le note del proprietario e gli input sbagliati non sollevano errori; massimo 8 chiamate al modello per turno; JSON dei modelli validato con Pydantic.
- **CLI in sandbox**: `claude` gira con `--setting-sources ""`, senza sessione salvata, senza slash command, con ambiente ridotto (solo `PATH`, `HOME`, ...), timeout 120 s, 2 processi al massimo, argomenti come lista (mai shell) (`core/claude_cli.py`). `agy` con `--mode=plan --sandbox` (`core/agy_cli.py`). Gli errori non riportano stderr.
- **Errori OCR**: `guarded` nasconde il testo dell'SDK, che potrebbe contenere la chiave.

```mermaid
flowchart LR
  B[Browser] -->|cookie session + X-CSRF-Token| F[verify_csrf]
  F --> G[require_login]
  G --> S[service con user_id]
  S --> P[safe_path / limiti]
  S -->|chiavi| C[Fernet]
  S -->|CLI| X[subprocess ridotto]
```

## Come provarlo
1. Una POST senza `X-CSRF-Token`: risposta 403 `csrf_invalid`.
2. Cinque password sbagliate: l'accesso viene bloccato.
3. Crea una cartella chiamata `..` o `CON`: errore `invalid_name`.
4. Carica un file `.pdf` che non e un PDF: rifiutato.

## Cosa manca / non verificato
- Nessun audit esterno; la revisione di sicurezza non e documentata qui.
- Le difese contro prompt injection riducono il rischio ma non lo eliminano.
- Non ho verificato se i file di `DATA_DIR` sono cifrati su disco: dal codice non risulta.
- `CLAUDE_CODE_ENABLED` e solo per un uso locale con un solo proprietario.
