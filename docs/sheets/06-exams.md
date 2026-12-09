# 06 - Esami

## Cosa fa
Dalle note scelte l'AI genera un esame (domande a scelta multipla e/o aperte). L'utente lo svolge e lo invia: le chiuse sono corrette in automatico, le aperte sono valutate dall'AI con punteggio e commento.

## Come funziona
- `backend/app/exams/router.py` (`/api/lab/exams`): `POST ""` (genera), `GET ""` (lista), `GET /<id>`, `POST /<id>/submit`, `DELETE /<id>`.
- `service.py`: `create_exam` legge le note del proprietario (testo tagliato a `NOTE_CHARS`), chiede al modello un JSON (`_ask`, 2 tentativi, poi errore `exam_generation_failed`), tiene solo i tipi richiesti e il numero richiesto. `submit_exam`: a scelta multipla 1.0 o 0.0; risposta vuota 0 ("Nessuna risposta."); aperta valutata dal modello con `prompts/30-grade.md`.
- Prompt in `exams/prompts/` (genera, formato, valuta). Tabelle: migrazione `0013_exams.py`.
- Frontend: `frontend/src/features/exams/components/` (`ExamsListPage`, `ExamDetailPage`).

```mermaid
flowchart LR
  N[Note scelte] --> G[create_exam + modello]
  G --> E[(Exam + domande)]
  E --> S[submit_exam]
  S -->|chiuse| A[confronto con correct_index]
  S -->|aperte| L[modello valuta]
  A --> R[punteggi]
  L --> R
```

## Come provarlo
1. Esami -> nuovo, scegli note, numero e tipo di domande.
2. Rispondi e invia.
3. Guarda punteggio e commenti.

## Cosa manca / non verificato
- La qualita delle domande e dei voti dipende dal modello: nessuna misura fatta.
- I prompt di generazione sono scritti in italiano nel codice (`Scrivi ... domande`).
