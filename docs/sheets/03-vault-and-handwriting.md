# 03 - Vault e scrittura a mano

## Cosa fa
Si carica una cartella di un vault Obsidian: i `.md` e gli allegati diventano file dell'app. Se il vault usa il plugin **Handwriting** (inchiostro salvato come JSON in `.handwriting/`), i tratti vengono disegnati in immagini PNG e **letti dall'AI dell'utente** (OCR): il testo trascritto finisce nella nota.

## Come funziona
- `backend/app/files/vault.py` : import dei file caricati; `POST /api/lab/files/vault-import`. Limiti per chiamata: 200 file, profondita 8, 20 MiB per file, 5 MiB per inchiostro, 200 MiB totali. Un vault piu grande viene spezzato dal frontend in gruppi importati uno dopo l'altro (`splitVault`): una nota e il suo file di inchiostro restano nello stesso gruppo; i link non vengono risolti all'import, quindi note e immagini possono stare in gruppi diversi.
- `backend/app/files/ink.py` : funzione pura JSON -> pagine PNG (Pillow). Il JSON non e fidato: max 20.000 tratti, 500.000 punti, 6 gruppi per pagina. Errore -> stato `ink_failed`; senza tratti -> `no_ink`.
- `backend/app/notes/importer/ocr.py` : `build_ocr` sceglie il provider (Anthropic, Gemini, Claude Code, agy); `guarded` trasforma ogni errore in `ocr_failed` (il testo dell'SDK potrebbe contenere la chiave).
- `backend/app/core/ai_settings/deps.py` : `user_ocr_ai` prende il provider OCR scelto dall'utente.
- Risposta: elenco di note create e file saltati con il motivo (`VaultResult`). Frontend: `VaultResultPanel.tsx`.
- Contratti: `contracts/N14.vault-import.openapi.json`.

```mermaid
sequenceDiagram
  participant U as Utente
  participant R as files/router
  participant V as vault.py
  participant I as ink.render
  participant O as OCR (AI dell'utente)
  U->>R: POST vault-import (file del vault)
  R->>V: import
  V->>I: JSON inchiostro
  I-->>V: pagine PNG
  V->>O: una pagina alla volta
  O-->>V: testo
  V-->>U: note create + file saltati
```

## Come provarlo
1. In Impostazioni, salva una chiave AI e scegli il provider OCR (scheda 08).
2. Nella pagina File scegli "importa vault" e seleziona la cartella del vault.
3. Guarda il pannello del risultato: note create, file saltati.

## Cosa manca / non verificato
- Provato dal vivo con un vault Handwriting reale (titolo, testo, evidenziatore e formula in LaTeX letti con `agy`), sia caricando la cartella sia importandola da Drive. Con altri modelli la qualita puo cambiare.
- Le pagine sono lette una dopo l'altra: vault molto grandi sono lenti (circa 30 secondi a pagina).
- Caselle di testo e immagini dentro il file dei tratti (`textBoxes`, `images`) sono ignorate: nel campione erano vuote.
- Se l'import si interrompe a meta, i file gia creati restano.

## Traduzione in Markdown standard

All'import, `backend/app/files/obsidian_md.py` riscrive ogni nota: un callout il cui titolo inizia con `#` diventa un titolo vero (il corpo perde il `>`), gli altri callout diventano una citazione con l'etichetta in grassetto, `##  titolo` diventa `## titolo`, i punti elenco `*` e `+` diventano `-`, `[[nota|alias]]` diventa testo e i commenti `%%..%%` spariscono. Blocchi di codice e `![[immagine]]` restano com'erano. Vale solo per le note importate da ora in poi.
