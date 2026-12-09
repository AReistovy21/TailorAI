# 01 - Note e file

## Cosa fa
Due modi di tenere materiale: le **note** (testo nel DB, `/api/lab/notes`) e i **file** (cartelle, `.md`, PDF, immagini su disco, `/api/lab/files`). Si possono creare cartelle, rinominare, spostare, cancellare, scaricare. La ricerca (`/api/lab/search`) guarda le note locali e, se Drive e collegato, anche Drive.

## Come funziona
- `backend/app/files/` : `router.py`, `service.py`, `paths.py`, `models.py` (tabella `FileEntry`, migrazioni 0015-0016).
- `backend/app/notes/` : note con titolo e corpo; `notes/importer/` importa PDF e immagini (testo estratto con `pypdf`, altrimenti OCR).
- `backend/app/search/service.py` : unisce risultati `source="local"` e Drive.
- Endpoint principali: `GET /api/lab/files`, `POST /files/folders`, `/files/documents`, `/files/upload` (PDF), `/files/images`, `POST /files/<id>/rename`, `/move`, `DELETE /files/<id>`, `GET/PUT /files/<id>/content`, `GET /files/<id>/download`; `GET/POST /api/lab/notes`, `GET/PUT/DELETE /notes/<id>`, `POST /notes/import`; `GET /api/lab/search`.
- Limiti (in `files/service.py`): `.md` 2 MiB, PDF 50 MiB, immagini 10 MiB; il PDF deve iniziare con `%PDF-`.
- Ogni funzione del service prende l'id del proprietario: nessuno legge i file di un altro.

```mermaid
flowchart LR
  UI[FilesPage] -->|upload / content| R[files/router.py]
  R --> S[files/service.py]
  S --> P[paths.safe_path]
  S --> D[(FileEntry in PostgreSQL)]
  P --> F[(DATA_DIR/utente/...)]
```

## Come provarlo
1. Accedi, apri la pagina File (`frontend/src/features/files/components/FilesPage.tsx`).
2. Crea una cartella e un documento; carica un PDF.
3. Sposta il documento nella cartella, rinominalo, scaricalo.
4. Cerca una parola dalla ricerca.

## Cosa manca / non verificato
- Cosa manca: non esiste un editor per i PDF (solo visualizzatore e testo estratto).
- Non verificato: la ricerca su Drive con molti file; il comportamento con `DATA_DIR` su disco di rete.
- Nota: il DB e uno solo (`core`); la separazione "lab" della roadmap vecchia non c'e piu in questo ramo (esiste solo `backend/migrations/core`).
