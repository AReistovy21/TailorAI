# 02 - Editor Markdown

## Cosa fa
Editor `.md` nel browser in stile Obsidian: il testo si scrive in Markdown e formule, diagrammi e immagini si vedono renderizzati nel punto in cui si scrive (live preview). C'e un menu con `/` per inserire blocchi e un avviso se si esce con modifiche non salvate.

## Come funziona
- Frontend, basato su **CodeMirror 6**: `frontend/src/features/files/components/MarkdownEditor.tsx`.
- `features/files/editor/livePreview.ts` : formule con **KaTeX** (blocchi e inline), diagrammi **Mermaid** (`@/lib/mermaid`), immagini.
- `features/files/editor/syntax.ts` : trova i tratti da renderizzare (`findMathBlocks`, `findInlineMath`, `findImages`).
- `features/files/editor/slash.ts` : comandi `/` con filtro.
- `features/files/useUnsavedGuard.ts` : blocco uscita se non salvato.
- Salvataggio: `PUT /api/lab/files/<id>/content`; lettura: `GET /files/<id>/content`. Immagini incollate: `POST /api/lab/files/images`.

```mermaid
flowchart LR
  T[Testo .md] --> CM[CodeMirror 6]
  CM --> LP[livePreview.ts]
  LP --> K[KaTeX]
  LP --> M[Mermaid]
  CM -->|PUT content| API[/api/lab/files/id/content/]
```

## Come provarlo
1. Apri un documento `.md` dalla pagina File.
2. Scrivi `$E=mc^2$` e un blocco ```` ```mermaid ````: appaiono renderizzati.
3. Scrivi `/` per il menu dei blocchi.
4. Modifica e prova a uscire senza salvare: compare l'avviso.

## Cosa manca / non verificato
- Gli embed di immagini di Obsidian (`![[nome.png]]`, anche con `|didascalia` o `|larghezza`) si vedono: l'immagine si cerca per nome tra le immagini dell'utente (`wikiImages.ts`, al massimo 500 immagini); se non c'e resta il testo. I callout di Obsidian (`> [!note] Titolo`, anche con `+` o `-`) hanno una barra colorata per tipo a sinistra e il nome del tipo come etichetta; sono sempre aperti (il ripiegamento `+`/`-` non e gestito) e i tipi sconosciuti sono viola. I link tra note `[[nota]]` si vedono come testo semplice e non si possono seguire. Un blocco `---` vuoto a inizio nota (proprieta vuote di Obsidian) e nascosto.
- Non verificato: elenco completo dei comandi `/` (sta in `SLASH_COMMANDS` in `slash.ts`).
