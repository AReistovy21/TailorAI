# TailorAI

**Un hub per studiare:** appunti Markdown e PDF in cartelle, un editor in stile Obsidian, un tutor in chat che cita le tue note, esami e flashcard generati dai tuoi appunti, e un grafo della conoscenza. L'intelligenza artificiale e quella dell'utente: ognuno usa le proprie chiavi, salvate cifrate sul server. Online su <https://tailorai.cloud>.

> Progetto d'esame. La presentazione e in [`docs/TailorAI.pdf`](docs/TailorAI.pdf) (sorgente modificabile: `docs/TailorAI-esame.pptx`). Il nome definitivo del prodotto non e deciso: `TailorAI` e il nome del repository.

## Cosa fa

| Funzione | In breve |
|---|---|
| **Note e file** | Cartelle, documenti `.md`, PDF e immagini su disco; ricerca; tag; condivisione con altri utenti in lettura o scrittura. |
| **Editor** | Markdown con anteprima live: formule LaTeX, diagrammi, immagini, menu `/` per i blocchi. |
| **Vault Obsidian e Drive** | Import di un vault (anche con l'inchiostro del plugin Handwriting, letto dall'AI) e sincronizzazione di una cartella di Google Drive. |
| **Tutor in chat** | Risposte in streaming che cercano e leggono le tue note e le citano; domande a scelta multipla con la confidenza dello studente. |
| **Esami e flashcard** | L'AI genera un esame dalle note scelte; le chiuse si correggono da sole, le aperte le valuta l'AI. Mazzi di flashcard dagli stessi appunti. |
| **Grafo della conoscenza** | Proposizioni e catene logiche estratte dalle note, unite tra note diverse e navigabili, con la citazione della fonte. |
| **Impostazioni AI** | Scelta del provider (Anthropic, Gemini, CLI locali) e del modello per OCR e chat. |

### Come appare

![Elenco di cartelle e note](docs/img/01-files.png)
*Pagina File: cartelle con tag, ricerca e condivisione.*

![Editor Markdown con formule](docs/img/02-editor.png)
*Editor: link `[[wiki]]`, tabelle e formule renderizzate nel punto in cui si scrive.*

![Tutor in chat con fonti citate](docs/img/05-tutor.jpg)
*Tutor: la risposta indica da quali note arriva (riga "Fonti dalle note").*

![Grafo della conoscenza](docs/img/03-graph.jpg)
*Grafo di un account reale: 134 proposizioni e 25 catene, un colore per cartella di origine.*

![Impostazioni del provider AI](docs/img/04-settings.png)
*Impostazioni: le chiavi API sono dell'utente e non vengono piu mostrate dopo il salvataggio.*

## Architettura

```mermaid
flowchart LR
  B[Browser<br/>React + Vite + Tailwind] -->|/api, cookie di sessione + CSRF| F[Flask<br/>router]
  F --> S[Service<br/>regole e accesso ai dati]
  S --> DB[(PostgreSQL<br/>utenti, note, chat, esami, grafo)]
  S --> R[(Redis<br/>sessioni, CSRF, limiti)]
  S --> D[(DATA_DIR<br/>file md, pdf, immagini)]
  S --> A[Adapter AI<br/>Anthropic, Gemini, CLI]
  S --> G[Google Drive / Calendar<br/>OAuth con PKCE]
  S -.->|lavori lenti: 202 + SSE| J[Job in background]
```

- **Monolite modulare:** un solo backend Flask e un solo frontend React. Ogni funzione e un modulo in `backend/app/` (`notes`, `files`, `drive`, `search`, `tutor`, `exams`, `flashcards`, `graph`, `podcasts`, `core` per auth e job) con tre strati: router (HTTP), service (regole e database), models (SQLAlchemy 2.0 async). Un modulo parla con gli altri solo attraverso i loro service.
- **Dati:** i file veri stanno su disco in `DATA_DIR`; PostgreSQL tiene percorso e metadati; Redis tiene sessioni, token CSRF e limiti ai tentativi di login.
- **AI dietro un adapter:** il tutor usa un'interfaccia `ChatModel` con piu implementazioni, quindi cambiare provider non tocca la logica.
- **Lavori lenti come job:** sincronizzazione Drive, OCR e costruzione del grafo rispondono `202` e mandano l'avanzamento in SSE.
- **API e contratti:** percorsi `/api/auth/...` e `/api/lab/...`, contratti OpenAPI in `contracts/`, errori nella forma `{"detail": {"code", "message"}}`.
- **Sicurezza:** sessione lato server (cookie `httponly`, niente JWT in `localStorage`), CSRF, password con Argon2id, chiavi e token cifrati con Fernet, isolamento per utente in ogni service, percorsi file validati, prompt injection ridotta racchiudendo le note in tag. Il dettaglio e in `docs/sheets/09-security.md`.
- **Deploy:** AWS dietro Caddy con gunicorn e Redis (`deploy/README.md`).

Le schede di dettaglio di ogni funzione (cosa fa, come funziona, come provarla, cosa manca) sono in `docs/sheets/`.

## AI usate per programmare

Il codice è stato scritto con assistenti AI, guidati e controllati da me:

- **Claude Code (Anthropic), Sonnet 5.5:** assistente principale. Pianifica i passi, scrive i test, implementa backend e parti del frontend, con subagenti per le singole funzioni e la revisione del codice prima di ogni merge.
- **Gemini con Antigravity (`agy`, Google):** schermate del frontend dai contratti API, diagrammi Mermaid, tabelle degli endpoint e report dei passi.

Sono cose diverse dai modelli che l'app usa a runtime (Anthropic, Gemini, Amazon Bedrock), descritti nella sezione Architettura.

## Limiti noti

- Due persone che modificano lo stesso `.md` insieme: vince l'ultimo salvataggio, non c'e sincronizzazione in tempo reale.
- Il testo estratto con l'OCR non e modificabile.
- Il trascinamento di intere cartelle non e supportato (i file singoli si).
- Nessun audit di sicurezza esterno; le difese contro la prompt injection riducono il rischio, non lo eliminano.

## Come si avvia in locale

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
