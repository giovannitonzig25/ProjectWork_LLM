# Proposal

## Why

La baseline archiviata (`rag-ingestion-baseline`: 811 chunk, Hit@5 62,5%, MRR@5 0,525) manca tre domande su otto: alcol, circonferenza vita e zuccheri. In questi casi il chunk giusto esiste, ma il suo testo, preso da solo, non dice di quale direttiva o sezione fa parte. L'esercizio 2 della Lez. 7 chiede due modifiche alla pipeline, ciascuna seguita da una nuova valutazione:
- **A**: un metadato con il relativo filtro;
- **B**: il contesto (titoli) nel testo indicizzato.

Le adattiamo al corpus CREA riusando la pipeline esistente, prima della consegna del 16/12/2026.

## What Changes

**Modifica A — filtro per tabelle (nessun nuovo embedding)**
- `cerca()` accetta un filtro facoltativo `contiene_tabella` (vero/falso), solo come argomento per nome. Si combina con `direttiva` e Qdrant lo applica durante la ricerca vettoriale.
- La CLI di ricerca ha l'opzione corrispondente.
- Senza il filtro, il comportamento resta identico.
- La collezione riceve un indice di payload booleano su `contiene_tabella`. L'indice si crea anche su una collezione già esistente, senza ricalcolare gli embedding.
- Lo schema concordato del futuro strumento MCP `cerca_linee_guida(query, direttiva=None, k=5)` **non cambia**.
- `contiene_tabella` resta un'informazione strutturale: non dice nulla sull'affidabilità del chunk.

**Modifica B — testo arricchito per l'embedding**
- Una nuova opzione di configurazione (`EMBEDDING_ARRICCHIMENTO`: `titoli` | `nessuno`; il default è `titoli`, scelto dopo la valutazione) aggiunge al testo inviato all'embedder il numero e il titolo della direttiva e il titolo della sezione. Il prefisso Nomic `search_document: ` resta in testa.
- Il `testo` nel payload e nei risultati resta quello originale.
- Chunking, dimensione, overlap, ID citabili e UUID non cambiano.
- L'arricchimento entra nell'impronta dell'ingestion e nei metadati della collezione.
- Passare da `nessuno` a `titoli`, o viceversa, ricalcola tutti gli embedding e aggiorna gli 811 punti con upsert, senza ricreare la collezione. Al termine la collezione dichiara la configurazione dei suoi vettori.
- La valutazione riporta nell'intestazione e nel nome del file l'arricchimento registrato nella collezione.

**Valutazione**
- Sulle stesse 10 domande, con lo stesso modello, k=5 e senza filtri, si confronta la configurazione arricchita con la baseline documentata.
- Il filtro A si verifica a parte, anche con una domanda sulle tabelle (fuori dal dataset).
- I risultati vanno in `docs/retrieval.md`, in una sezione nuova. La baseline del §7 resta com'è.
- `retrieval/valutazione/domande.json` resta identico al commit `a9114eb`.

## Capabilities

### New Capabilities
Nessuna.

### Modified Capabilities
- `ricerca-linee-guida`:
  - nuovo filtro facoltativo `contiene_tabella`, combinabile con `direttiva` e applicato durante la ricerca;
  - opzione corrispondente nella CLI;
  - la tabella di valutazione riporta l'arricchimento della collezione.
- `ingestion-linee-guida`:
  - testo arricchito, configurabile, inviato al modello di embedding;
  - indice di payload su `contiene_tabella`;
  - metadati della collezione e impronta che includono l'arricchimento;
  - cambio di arricchimento gestito con upsert e senza ricreare la collezione.

## Impact

- **Codice** (`retrieval/rag/`): `configurazione.py` (nuova variabile), `embedding.py` o `chunking.py` (costruzione del testo arricchito), `indice.py` (indice e metadati), `ingestion.py` (testo arricchito, opzione per i soli indici), `ricerca.py` (filtro e CLI), `valutazione.py` (intestazione e nome del file).
- **Test**: pochi test mirati negli esistenti `test_ricerca.py`, `test_indice.py`, `test_embedding.py` e `test_configurazione.py`. Usano Qdrant in memoria e l'embedder finto, senza servizi.
- **Configurazione condivisa**: una riga nella sezione Retrieval di `.env.example`.
- **Dati**: la collezione `linee_guida_crea` resta di 811 punti con gli stessi ID; cambiano i vettori, l'impronta e i metadati.
- **Documentazione**: nuova sezione in `docs/retrieval.md`, stato in `CLAUDE.md` (solo la sezione Retrieval).
- **Fuori ambito**: parser PDF, gestione delle tabelle, modello di embedding, MCP, riscrittura della domanda, RRF, reranking, soglie.
