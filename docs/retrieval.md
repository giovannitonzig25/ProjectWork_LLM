# Documenti e retrieval — diario, scelte ed evidenze

Parte Retrieval (`retrieval/`). Change OpenSpec: `openspec/changes/rag-ingestion-baseline/` (proposal, design, spec, task).
Corpus: *Linee guida per una sana alimentazione*, CREA, revisione 2018 (PDF di 231 pagine, ISBN 9788833850375).

## 1. Ispezione del PDF e delle librerie (12/12/2026)

Fatta **prima** di scrivere il parser, con PyMuPDF 2.2 (`page.get_text("dict")`) sul PDF reale, `qdrant-client` 1.20.1 e LM Studio.

### Pagine
- **Pagina stampata = pagina fisica − 1**, senza eccezioni: verificato su tutte le 192 pagine che riportano il numero.
- Il numero è uno span ArialMT 9,1 pt a y ≈ 798 (piè di pagina). Non ci sono intestazioni ricorrenti.
- Pagine senza numero: vuote, separatrici dei gruppi e le pagine delle Tabelle 9.1–9.3 (fisiche 131–141). Per queste si usa lo stesso scarto.

### Direttive
- Le 13 direttive iniziano alle pagine fisiche 22, 40, 52, 62, 76, 92, 102, 112, 126, 146, 184, 204 e 224 (stampate 21, 39, 51, 61, 75, 91, 101, 111, 125, 145, 183, 203, 223), in accordo con l'indice.
- Il titolo è la prima riga della pagina, in grassetto, a 13,9 pt. Fa eccezione la direttiva 12, dove il titolo è a y ≈ 89.
- Il titolo della direttiva 4 è estratto come `ϰ. BEVI OGNI GIORNO…`: è un glifo con la cifra «4» mappata male. Si risolve con la normalizzazione.

### Titoli delle sezioni
- **Il grassetto li distingue bene.** Il bit 16 dei flag, o `Bold` nel nome del font, è affidabile.
- Numero e titolo sono span diversi sulla stessa riga (`1.` a x=50, `Abbiamo bisogno del sale?` a x=71), e a volte il punto è su una linea base leggermente diversa. Per questo le righe si ricompongono per coordinata y, con una tolleranza di 3,5 pt.
- Alcuni span sono spezzati in singole lettere (`Fr u tta`): lo spazio si inserisce solo se tra due span c'è uno stacco reale (> 1,5 pt).
- **Scelta per D4: grassetto, non solo espressioni regolari.** È titolo di sezione una riga che rispetta tutte queste condizioni:
  - è interamente in grassetto, inizia a x < 90 e ha corpo ≥ 10,5 pt;
  - inizia con maiuscola o cifra e non ha colonne staccate (stacchi tra span ≤ 20 pt);
  - non è una didascalia `Tabella`/`Figura` né l'intestazione di una tabella. Dopo una didascalia, le righe in grassetto sono intestazione di tabella fino alla prima riga normale.
- Due eccezioni:
  - «COME COMPORTARSI» è sempre un titolo: a pagina fisica 204 non è in grassetto;
  - un titolo su due righe (distanza < 16 pt) diventa un solo titolo.
- Con queste regole il prototipo trova circa 220 titoli nelle 13 direttive.
- I titoli comprendono i numerati, i riquadri in maiuscolo (`FALSE CREDENZE…`) e alcuni sottotitoli in minuscolo (es. «Il valore nutrizionale dei cereali», «Lattanti», «Allattamento»). Questi ultimi sono stati tenuti come sezioni perché nel documento hanno lo stesso ruolo: nella direttiva 10 separano i gruppi di popolazione.
  - **Deviazione dal design**, che prevedeva tre soli schemi: è più fedele alla struttura reale.

### Caratteri anomali
In PyMuPDF sono meno di quelli visti con `pdftotext`:
- punti elenco con font SymbolMT (`•`) o Wingdings (`"`, `!`, `ü`): ogni span in font Wingdings diventa `•`;
- `ϰ` → 4 e `ϭ` → 1 (una volta ciascuno, nei titoli);
- `͘` (U+0358) → `.`, sette volte, nei titoli numerati della direttiva 4 e in «1͘ CEREALI»;
- `Ͳ` → `-`, una volta, nella didascalia della Tabella 4.2;
- caratteri raddoppiati solo nel testo delle figure (`IIMMCC==ppeessoo…`, pagina fisica 27).

### Qdrant e LM Studio
- **Qdrant**: si usa il servizio `qdrant` del `docker-compose.yml` di `feature/app`, senza duplicarlo. Comando di prova:

  ```bash
  git show origin/feature/app:docker-compose.yml > <cartella temporanea>/docker-compose.yml
  docker compose -p projectwork_llm -f <cartella temporanea>/docker-compose.yml up -d qdrant
  ```

  Si avvia solo `qdrant`: le avvertenze sulle variabili di PostgreSQL non contano. Il volume è `projectwork_llm_qdrant_dati`, lo stesso che il compose ufficiale crea dalla radice della repository.
- **`qdrant-client` 1.20.1** (verificato in memoria e con il server `v1.20.3`):
  - `create_collection(..., metadata={...})` registra i metadati, letti con `get_collection().config.metadata`. **Scelta per D10: metadati di collezione**; non serve il ripiego sul payload;
  - `create_payload_index` funziona sul server; in memoria non ha effetto (avviso della libreria);
  - `query_points` con `query_filter` filtra durante la ricerca;
  - `delete` con `FilterSelector` e `must_not` rimuove i punti obsoleti.
- **LM Studio**: `text-embedding-nomic-embed-text-v1.5` restituisce vettori di **768** dimensioni. Con i prefissi `search_document: ` / `search_query: `, la domanda «Quanto sale al giorno?» ha similarità 0,728 con una frase sul sale e 0,47 con una sull'acqua.
