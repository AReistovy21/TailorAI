# Sprint S01 — Stato e Piano di Implementazione

File di tracciamento aggiornato ad ogni implementazione completata.

## Gia implementato nel repository

- **Epica `TAILOR-45` (base)**
  - [x] `TAILOR-46` — CLI `create-admin`, login/logout/me con Redis, RBAC
  - [x] `TAILOR-47` — Hashing password Argon2id
  - [x] `TAILOR-48` — Flag sicurezza cookie di sessione
  - [x] `TAILOR-49` — Protezione CSRF
  - [x] `TAILOR-50` — Logout e revoca server-side delle sessioni
  - [x] `TAILOR-51` — Rate limiting brute-force sul login
  - [x] `TAILOR-53` — Stream SSE autenticato (`useJobStream`)
  - [x] `TAILOR-54` — Suite test automatici endpoint protetti (401, 403, CSRF)
- **Epica `TAILOR-55` (Inviti & Utenti)**
  - [x] `TAILOR-56` / `TAILOR-57` / `TAILOR-58` / `TAILOR-59` — Inviti Suite, accettazione, token hash SHA-256 + scadenza + revoca, copia manuale link
  - [x] `TAILOR-60` — Disattivazione utente con revoca immediata sessioni *(da estendere con revoca API key in `TAILOR-52`)*
  - [x] `TAILOR-61` — Limite massimo utenti (`MAX_USERS`)
  - [x] `TAILOR-62` — CLI `invite-admin`
  - [x] `TAILOR-63` — Modalita account singolo Tailor-Fit
- **Epica `TAILOR-64` (Gruppi, Ruoli & Permessi)**
  - [x] `TAILOR-68` — `@require_permission` e ruoli configurabili a DB (backend)
  - [x] `TAILOR-65` / `TAILOR-66` / `TAILOR-67` — Gruppi di sistema e personalizzati, CRUD e gestione membri (PR #16)
  - [x] `TAILOR-69` — Navigazione React Router adattiva ai permessi

---

## Ordine di implementazione senza dipendenze bloccanti

### Fase 1 — Residui Epica `TAILOR-45` (1 PR)
Nessuna dipendenza esterna; sblocca anche la revoca API key per `TAILOR-60` e la registrazione eventi auth in Fase 2.
- [x] `TAILOR-52` `[S1.7]` Autenticazione client automatici tramite **API key** con hash a database, CRUD/revoca e revoca automatica alla disattivazione utente
- [x] `TAILOR-107` **Bloom Filter** per pre-verifica rapida credenziali / email (Login/Signup)

### Fase 2 — Epica `TAILOR-75` — Audit Log & GDPR (1 PR)
Dipende solo dai modelli utente/sessione esistenti (e puo tracciare anche gli eventi API key di Fase 1).
- [x] `TAILOR-77` `[T5.2]` Log di autenticazione con conservazione limitata e cancellazione automatica
- [x] `TAILOR-78` `[S5.3]` Richieste degli interessati: accesso, esportazione e cancellazione dati dell'account

### Fase 3 — Epica `TAILOR-70` — 2FA TOTP, OAuth & SSO (1 PR)
Si innesta sul flusso di autenticazione e sugli audit log delle fasi precedenti.
- [ ] `TAILOR-73` `[S4.3]` Autenticazione a due fattori (**2FA TOTP**)
- [ ] `TAILOR-74` `[T4.4]` Obbligatorieta 2FA per ruoli admin e disaccoppiamento per installazioni air-gapped
- [ ] `TAILOR-71` `[S4.1]` Accesso utente tramite **GitHub OAuth**
- [ ] `TAILOR-72` `[S4.2]` **Single Sign-On aziendale (SAML 2.0 / OIDC)** con corrispondenza dei gruppi
