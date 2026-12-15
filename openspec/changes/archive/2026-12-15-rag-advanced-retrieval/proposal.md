# Proposal

## Why

L'esercizio 3 della Lez. 8 (p. 25) è obbligatorio e chiede di confrontare riscrittura, scomposizione e reranking sulle stesse domande. Oggi la ricerca è solo vettoriale (Hit@5 75%, MRR@5 0,594) e ha due limiti misurati (`docs/retrieval.md` §8.4):
- **errori di vocabolario**: girovita («giro vita» nella domanda, «circonferenza vita» nel testo) e alcol («vino o birra» contro «unità alcolica») restano mancati;
- **nessuna astensione possibile**: la ricerca restituisce sempre k passaggi, e lo score non separa le domande senza risposta (margine 0,023).

La riscrittura della domanda attacca il primo limite. Il reranking listwise può restituire una lista vuota, cioè il segnale di astensione che lo score non dà (Lez. 8 p. 7, 13).

Il change va chiuso entro il 15/12 senza disturbare l'integrazione con l'Agente. Per questo la modalità di default resta `base`, cioè il comportamento di oggi. La scelta della modalità definitiva si fa dopo la valutazione.

## What Changes

- **Quattro modalità di retrieval**, scelte dalla configurazione del server con `RICERCA_MODALITA`: `base` (default), `riscrittura`, `reranking` ed `entrambe`. La modalità **non** è un argomento dello strumento MCP (Lez. 8 p. 19).
- **Riscrittura e scomposizione** della domanda:
  - una sola chiamata al modello generativo di LM Studio, con output vincolato da schema JSON, temperatura 0 e ragionamento disattivato se il modello lo consente;
  - la domanda originale resta sempre la prima query;
  - al massimo 3 query in totale (configurabile), senza query vuote o duplicate;
  - in caso di errore, timeout o JSON non valido si usa solo la domanda originale.
- **Fusione con Reciprocal Rank Fusion**:
  - una ricerca vettoriale per query, con gli stessi filtri della richiesta e più candidati del k finale;
  - le liste si fondono sommando 1/(60 + rango), senza duplicati e con un ordine deterministico a parità di punteggio;
  - il punteggio RRF resta separato da `punteggio`, che rimane la similarità coseno.
- **Reranking listwise**:
  - una sola chiamata, con la domanda originale e al massimo 10 candidati (configurabile), il cui testo è accorciato;
  - l'uscita JSON contiene gli id pertinenti in ordine di rilevanza; id sconosciuti e duplicati si scartano;
  - una lista vuota è un risultato valido e porta a `nessun_risultato`;
  - output inutilizzabile, timeout o errore portano all'ordine precedente;
  - il testo dei passaggi è trattato come dato.
- **Risultato della ricerca e dello strumento MCP**: si aggiungono `modalita` e `query_usate`. La `nota` dichiara anche i ripieghi. Restano invariati firma `cerca_linee_guida(query, direttiva=None, k=None)`, campi esistenti, id citabili, pagine e troncatura finale. Nuovo campo facoltativo per passaggio: `punteggio_rrf`.
- **Osservabilità**: la riga di log di ogni ricerca riporta modalità, query generate e usate, candidati, id finali, chiamate al modello con la loro durata, latenza e ripieghi. Lo stdout resta riservato al protocollo MCP.
- **Valutazione delle quattro modalità**:
  - nuovo file `valutazione/domande_composte.json` con almeno 3 domande composte su direttive diverse, con le fonti lette nel PDF prima di ogni ricerca. `domande.json` non cambia;
  - un comando riproducibile esegue le quattro configurazioni e scrive il confronto: Hit@5, MRR@5, copertura delle composte, liste vuote corrette ed errate, chiamate al modello, latenza media e massima, ripieghi, domande migliorate e peggiorate;
  - `rag.valutazione` e `rag.confronto` vengono estesi, non riscritti.
- **Documentazione**: `docs/retrieval.md` §10, la parte Retrieval di `docs/rag-agente.md`, il contratto 1 in `docs/contratti.md` (solo campi aggiunti), `.env.example`, `retrieval/README.md` e lo stato in `CLAUDE.md`.

Fuori dal change:
- soglie sullo score e campo `affidabilita` (esercizio 4, change dedicato);
- nuova ingestion e modifiche a parser, chunking, payload, UUID e modello di embedding;
- reranking pointwise, cross-encoder e ricerca ibrida;
- codice dell'agente e scelta della modalità definitiva.

## Capabilities

### New Capabilities
- `ricerca-avanzata-linee-guida`: modalità avanzate della ricerca. Copre la selezione da configurazione, la riscrittura e scomposizione della domanda, la fusione RRF, il reranking listwise, i ripieghi e la traccia di ogni ricerca.

### Modified Capabilities
- `ricerca-linee-guida`:
  - il contratto di uscita aggiunge `modalita`, `query_usate` e `punteggio_rrf`; l'ordine dei passaggi dipende dalla modalità;
  - l'embedding vale anche per le query aggiuntive;
  - il divieto di usare un modello generativo vale solo per la modalità `base`;
  - nuova valutazione delle quattro modalità, con domande composte e confronto.
- `strumento-mcp-linee-guida`: il risultato dello strumento contiene i nuovi campi; schema e parametri restano identici in tutte le modalità; un ripiego non diventa mai un errore verso l'agente.

## Impact

- **Codice nuovo**:
  - `retrieval/rag/generativo.py`: client del modello generativo con structured output;
  - `retrieval/rag/avanzata.py`: riscrittura, RRF, reranking e ripieghi;
  - `retrieval/rag/testo.py`: la funzione `accorcia`, condivisa con il reranking;
  - `retrieval/valutazione/domande_composte.json`;
  - test offline con un modello generativo finto.
- **Codice modificato**, senza riscrivere la pipeline:
  - `rag/ricerca.py`: la ricerca vettoriale per singola query si separa dai controlli sulla collezione; si aggiungono la scelta della modalità e la traccia;
  - `rag/configurazione.py`: nuove variabili;
  - `rag/server_mcp.py`: importa `accorcia` da `rag/testo.py`;
  - `rag/valutazione.py` e `rag/confronto.py`: modalità, nuove metriche e confronto tra più file.
- **Dipendenze**: nessuna nuova. Si usano `openai` (già presente) per il modello generativo e `qdrant-client`.
- **Servizi**: con le modalità avanzate LM Studio deve avere caricato anche il modello generativo (default `google/gemma-4-e4b`, lo stesso dell'agente). In modalità `base` nulla cambia.
- **Agente**: nessuna modifica al codice. I campi aggiunti sono ignorati da `passaggi_citabili` e `Fonte` (`origin/feature/agente` `3aad297`). Prima del merge si avvisa Alberto del cambio additivo del contratto 1.
- **Collezione Qdrant**: invariata, nessuna nuova ingestion.
