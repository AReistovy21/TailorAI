# 04 - Google Drive

## Cosa fa
L'utente collega il suo Drive con OAuth (con PKCE), sceglie una cartella, la sincronizza come copia locale, cerca nei file, apre e modifica i testi nell'app, e puo importare una cartella Drive come vault (anche con inchiostro).

## Come funziona
- `backend/app/drive/router.py` (prefisso `/api/lab/drive`):
  `GET /status`, `POST /connect`, `GET /callback`, `DELETE ""` (scollega), `GET /folders`, `PUT /folder`, `POST /sync`, `GET /browse`, `GET /files/<id>`, `GET /files/<id>/content`, `GET|PUT /files/<id>/text`, `POST /vault-import`.
- `service.py`: connessione. Genera `state` e `verifier` casuali, salva `drive_state:<state>` in Redis (uso singolo, scade), manda all'utente l'URL di consenso con la `challenge`. Al ritorno controlla il cookie di stato con `hmac.compare_digest`, cambia il codice con i token e verifica lo scope concesso.
- Il **refresh token** e salvato cifrato (tabella `provider_credentials`, vedi scheda 09).
- `client.py`: chiamate HTTP a Google. `live.py`: lettura/scrittura di testi (max 2 MiB). `sync.py`: sync come job (max 500 file, 200 cartelle, profondita 6, 1 GiB, 30 minuti). `vault.py`: import da Drive.
- Contratti: `contracts/P11.8k-oauth.openapi.json`, `N14b.drive-vault-import.openapi.json`, `N13.openapi.json`.

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as Backend
  participant R as Redis
  participant G as Google
  B->>A: POST /drive/connect
  A->>R: state + PKCE verifier (monouso)
  A-->>B: URL di consenso (challenge)
  B->>G: consenso
  G-->>B: redirect /drive/callback?code&state
  B->>A: callback (+ cookie di stato)
  A->>R: leggi e cancella state
  A->>G: code + verifier
  G-->>A: token
  A->>A: salva refresh token cifrato
```

## Come provarlo
1. Imposta `GOOGLE_DRIVE_CLIENT_ID`, `GOOGLE_DRIVE_CLIENT_SECRET`, `GOOGLE_DRIVE_REDIRECT_URI`.
2. Impostazioni -> Drive (`DriveSettingsSection.tsx`) -> Collega.
3. Scegli una cartella e premi sincronizza; segui il job.
4. Pagina Drive (`DrivePage.tsx`): sfoglia, apri un `.md`, modifica e salva.

## Cosa manca / non verificato
- Non provato con un account Google reale in questa scheda (serve client OAuth configurato).
- Il passaggio "leggi poi cancella" dello stato in Redis non e atomico (c'e un commento `shortcut` nel codice); il cookie lega lo stato a un solo browser.
- Le vecchie connessioni hanno solo lo scope di sola lettura: la modifica richiede di ricollegare.
