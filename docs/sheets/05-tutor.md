# 05 - Tutor

## Cosa fa
Chat con un tutor AI che usa gli appunti dell'utente. Risponde in streaming, puo cercare e leggere le note con due strumenti, cita le note usate, e puo fare una domanda a scelta multipla a cui lo studente risponde indicando quanto e sicuro.

## Come funziona
- `backend/app/tutor/router.py` (`/api/lab/tutor`): `POST|GET /chats`, `GET|DELETE /chats/<id>`, `POST /chats/<id>/messages` (risposta SSE con eventi tipo `text`).
- `turn.py`: un turno chiama il modello, esegue gli strumenti, ripete (max `MAX_MODEL_CALLS = 8`), salva i messaggi solo se il turno riesce. Il prompt di sistema e composto dai frammenti numerati in `tutor/prompts/` (ruolo, metodo, citazioni, formato).
- `tools.py`: `search_notes` (fino a 5 note con estratto), `read_note` (fino a 20.000 caratteri), `ask_question` (2-5 opzioni, chiude il turno). Vedono solo le note del proprietario.
- `adapters/`: `anthropic.py`, `gemini.py`, `claude_code.py`, `agy_gemini.py` dietro lo stesso `ChatModel` (`model.py`).
- Frontend: `frontend/src/features/tutor/` (`TutorPage`, `QuestionCard`, `DictationBar`, ...).

```mermaid
flowchart TD
  U[Messaggio] --> T[turn.run_turn]
  T --> M[ChatModel: adapter scelto]
  M -->|testo| SSE[SSE al browser]
  M -->|tool call| X[tools.run_tool]
  X -->|note racchiuse in tag note| M
  M -->|ask_question| Q[Domanda con confidenza]
```

## Come provarlo
1. Crea alcune note e configura un provider AI (scheda 08).
2. Apri Tutor, nuova chat, chiedi "spiegami <argomento delle tue note>".
3. Guarda le citazioni; rispondi a una domanda a scelta multipla.

## Cosa manca / non verificato
- Non ho verificato dal codice come sono mostrate le citazioni nel dettaglio dell'interfaccia.
- Il tutor legge solo le note (`/notes`), non direttamente i file `.md` della sezione File: non l'ho trovato nei tool.
- La dettatura (`DictationBar`) non e stata controllata.
