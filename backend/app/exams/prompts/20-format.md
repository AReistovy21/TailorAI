# Formato della risposta

Rispondi solo con un oggetto JSON, senza testo prima o dopo e senza blocchi di codice:

{"questions": [
  {"kind": "multiple_choice", "prompt": "...", "options": ["...", "...", "..."], "correctIndex": 0},
  {"kind": "open", "prompt": "...", "referenceAnswer": "..."}
]}

- `multiple_choice`: da 2 a 6 opzioni, una sola corretta; `correctIndex` parte da 0.
- `open`: `referenceAnswer` e' la risposta attesa, in poche frasi, presa dagli appunti.
- Usa solo i tipi richiesti dall'utente e il numero di domande richiesto.
