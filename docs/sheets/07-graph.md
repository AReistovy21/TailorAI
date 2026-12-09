# 07 - Grafo della conoscenza

## Cosa fa
Dalle note l'AI estrae affermazioni (proposizioni) e catene logiche (premesse -> conclusione, con giustificazione), le unisce tra note diverse e le mostra come grafo che si puo esplorare. Ogni nodo ricorda da quali note viene, con la citazione.

## Come funziona
- `backend/app/graph/router.py` (`/api/lab/graph`): `POST /build` (job, risposta 202), `GET ""` (grafo), `GET /nodes/<id>`, `DELETE ""`.
- `extractor.py`: per ogni nota estrazione, controllo (`audit`) e unione (`merge`) con prompt in `graph/prompts/` (`20-extract`, `30-audit`, `40-merge`). Le risposte JSON sono validate con Pydantic. `make_handler` e il job che gira in background.
- `service.py` e `models.py`: nodi, fonti dei nodi, catene, premesse (migrazione `0014_graph.py`).
- Frontend: `frontend/src/features/graph/` (`GraphCanvas.tsx`, `force.ts` layout a forze, `pan-zoom.ts`, `ChainTable`, `NodeCard`).

```mermaid
flowchart LR
  B[POST /graph/build] --> J[Job]
  J --> X[extract_note per nota]
  X --> A[audit]
  A --> M[merge tra note]
  M --> DB[(nodi, catene, fonti)]
  DB --> UI[GraphCanvas]
```

## Come provarlo
1. Crea 2-3 note collegate.
2. Pagina Grafo -> costruisci; segui il job.
3. Clicca un nodo per vedere le note fonte e le catene.

## Cosa manca / non verificato
- Non verificato su insiemi grandi di note (tempo e costo AI).
- `frontend/src/features/graph/demo.ts` contiene dati di esempio: non e il grafo vero.
