COMPITO: ESTRAZIONE.

Dalla nota ricevuta estrai le proposizioni vere e le catene inferenziali che la nota stessa sostiene.

Regole:
- `ref` e un identificativo breve e unico nella risposta ("p1", "p2", ...).
- `text` e l'affermazione autosufficiente, al massimo 300 caratteri.
- `quote` e una breve citazione copiata dalla nota che la sostiene, al massimo 200 caratteri.
- Una catena usa solo `ref` che hai definito; la conclusione non e una delle sue premesse.
- Non inventare nulla che la nota non dica o non implichi con chiarezza.

Formato:
{"propositions": [{"ref": "p1", "text": "...", "quote": "..."}],
 "chains": [{"premises": ["p1", "p2"], "conclusion": "p3", "justification": "..."}]}
