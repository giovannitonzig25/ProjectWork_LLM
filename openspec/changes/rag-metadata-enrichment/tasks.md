# Tasks

## 1. Preparazione

- [x] 1.1 Controllare lo stato di partenza:
  - branch `feature/rag`;
  - `git diff a9114eb -- retrieval/valutazione/domande.json` vuoto;
  - `pytest` da `retrieval/` con 65 test superati.

  Verificare poi sul client installato, in `:memory:` e contro Qdrant `v1.20.3`:
  - come si comporta `update_collection(metadata=...)`: merge o sostituzione;
  - come si legge `payload_schema` per gli indici.

  Verifica: esiti annotati in una riga di `docs/retrieval.md` §8 (bozza).

- [x] 1.2 Scrivere `rag/confronto.py` (D6): confronto di due JSONL della valutazione per domanda, con Hit@k, MRR@k, migliorate, peggiorate e invariate, equivalenza entro la tolleranza ed errore se le domande non coincidono; uscita Markdown, eventualmente su file.
  Verifica: un test in `tests/test_valutazione.py` copre un caso migliorato, uno peggiorato, l'equivalenza entro la tolleranza e le domande diverse. Sul JSONL della baseline confrontato con se stesso: Hit@5 62,5%, MRR@5 0,525, «equivalenti».

## 2. Modifica A — filtro `contiene_tabella` (nessun nuovo embedding)

- [x] 2.1 In `rag/ricerca.py`:
  - aggiungere a `cerca()` l'argomento per nome `contiene_tabella=None`;
  - aggiungere la validazione (errore `filtro_non_valido` se il valore non è `None`, `True` o `False`, senza chiamare l'embedder);
  - costruire il filtro `must` combinato con `direttiva` (`None` se non c'è alcun filtro);
  - nominare i filtri attivi nel messaggio `nessun_risultato`;
  - aggiungere l'opzione CLI `--tabella {si,no}`.

  Verifica: nuovi test in `tests/test_ricerca.py` passano. Coprono filtro vero e falso, combinazione con `direttiva`, combinazione senza risultati e valore non valido. Il documento di prova ha un chunk con «Tabella 7.1». I test esistenti restano verdi, compreso il contratto senza filtri.
- [x] 2.2 In `rag/indice.py`:
  - sostituire `_indice_direttiva()` con `crea_indici_payload()`, che crea `direttiva` (INTEGER) e `contiene_tabella` (BOOL);
  - aggiungere l'opzione `python -m rag.ingestion --solo-indici`, che non legge il PDF e non calcola embedding.

  Verifica: un test in `tests/test_indice.py` controlla che `--solo-indici` non chiami l'embedder e lasci invariati i punti; con collezione assente, messaggio che indica l'ingestion.
- [x] 2.3 Verifica reale di A, con Qdrant e LM Studio attivi:
  - `python -m rag.ingestion --solo-indici`: `payload_schema` mostra `contiene_tabella` (bool), i punti restano 811;
  - `python -m rag.valutazione --k 5`, poi `python -m rag.confronto` con il JSONL `2026-12-12_1748_…_k5.jsonl`: esito «equivalenti»;
  - tre interrogazioni da CLI: «Quali alimenti contengono sale nascosto?» con `--tabella si`, poi con `--tabella si --direttiva 7`, poi con `--tabella no`.

  Verifica: ogni risultato rispetta i filtri. Conteggi, esiti e le due query commentate sono in `docs/retrieval.md` §8.1. Nel commento: Tabella 7.1 attesa; tabella ≠ affidabilità, segnalando se compare qualche `degradata`.
- [x] 2.4 Commit `feat(retrieval): filtro contiene_tabella nella ricerca e indice sul payload`.
  Verifica: `pytest` verde; `git status` pulito, a parte i file di `dati/`, ignorati.

## 3. Modifica B — testo arricchito per l'embedding

- [x] 3.1 Aggiungere la configurazione:
  - in `rag/configurazione.py`, la variabile `EMBEDDING_ARRICCHIMENTO` (`nessuno` di default, oppure `titoli`), che con un valore non previsto solleva `ConfigurazioneNonValida` e nomina la variabile;
  - una riga, con commento, nella sezione Retrieval di `.env.example`.

  Verifica: un caso aggiunto in `tests/test_configurazione.py` passa.
- [x] 3.2 Aggiungere il testo arricchito:
  - in `rag/embedding.py`, la funzione `testo_per_embedding(chunk, arricchimento)` (formato di D3);
  - in `rag/ingestion.indicizza()`, l'uso di questa funzione al posto di `c.testo`, mantenendo il prefisso aggiunto da `embed_documenti()`.

  Verifica: un test in `tests/test_embedding.py` passa. Con `titoli` il testo contiene numero e titolo della direttiva, il titolo della sezione e alla fine il testo originale; con `nessuno` è identico a `chunk.testo`.
- [x] 3.3 Aggiornare impronta e metadati:
  - `calcola_impronta()` include `arricchimento`;
  - `metadati_attesi()` include `arricchimento`, ma non in `CAMPI_COMPATIBILITA`;
  - nuova `registra_metadati()`: prima dell'upsert scrive `stato: in_aggiornamento`, dopo upsert e rimozione degli obsoleti riusciti scrive la nuova configurazione con `stato: completa`;
  - `cerca()` rifiuta una collezione `in_aggiornamento` con l'errore `collezione_in_aggiornamento`;
  - una chiave assente vale `nessuno`.

  Verifica: un test in `tests/test_ricerca.py` o `tests/test_indice.py` esegue due ingestion sullo stesso client `:memory:`, prima `nessuno` e poi `titoli`. Controlla che:
  - la collezione non venga ricreata e restino lo stesso numero di punti e gli stessi UUID;
  - i testi ricevuti dall'`EmbedderFinto` inizino con `search_document: ` e contengano i titoli;
  - il `testo` dei passaggi resti quello originale;
  - i metadati riportino `titoli`.

  Un secondo test fa fallire l'upsert a metà: la ricerca restituisce `collezione_in_aggiornamento`, la riesecuzione la ripristina.
- [x] 3.4 In `rag/valutazione.py`:
  - leggere `arricchimento` dai metadati della collezione e fermarsi con un messaggio chiaro se differisce dalla configurazione;
  - riportarlo nell'intestazione e nel nome del file (`_arr-<valore>`).

  Verifica: un test in `tests/test_valutazione.py` controlla la discordanza tra metadati e configurazione; i test esistenti restano verdi.
- [x] 3.5 Commit `feat(retrieval): titoli di direttiva e sezione nel testo indicizzato, configurabile`.
  Verifica: `pytest` verde senza servizi, con 65 test più quelli aggiunti nei gruppi 2 e 3.

## 4. Valutazione dopo B e documentazione

- [ ] 4.1 Lanciare `EMBEDDING_ARRICCHIMENTO=titoli python -m rag.ingestion`, senza `--ricrea`.
  Verifica:
  - stampa «esistente», prima 811, scritti 811, obsoleti rimossi 0, dopo 811;
  - gli UUID di `dati/chunk.jsonl` coincidono con quelli prima del cambio;
  - i metadati della collezione riportano `arricchimento: titoli`.

  Conteggi in `docs/retrieval.md` §8.2.
- [ ] 4.2 Lanciare `python -m rag.valutazione --k 5`, con lo stesso modello, le stesse 10 domande e senza filtri. Poi confrontare con `python -m rag.confronto` sul JSONL di riferimento del §7:
  - per domanda: posizione e punteggio della fonte attesa, punteggio migliore;
  - Hit@5 e MRR@5;
  - classificazione in migliorate, peggiorate e invariate;
  - commento dei casi alcol, girovita e zuccheri, di `d10-s28-c2` e dei punteggi delle due domande senza risposta.

  Verifica: tabella e commento in `docs/retrieval.md` §8.3; §7 invariato; JSONL e MD della nuova esecuzione in `valutazione/risultati/`; `git diff a9114eb -- retrieval/valutazione/domande.json` vuoto.
- [ ] 4.3 Aggiornare la documentazione:
  - `retrieval/README.md`: opzioni `--tabella`, `--solo-indici` e variabile `EMBEDDING_ARRICCHIMENTO`;
  - `CLAUDE.md`, solo la sezione Retrieval: stato e comandi.

  Commit `docs(retrieval): valutazione del filtro per tabelle e del testo arricchito`.
  Verifica: i comandi documentati corrispondono a quelli eseguiti nei task 2.3, 4.1 e 4.2.

## Workflow follow-up

- Decidere con l'utente quale configurazione di `EMBEDDING_ARRICCHIMENTO` resta nella collezione e nel default di `.env.example`, in base al §8.3.
- Archiviare il change dopo l'approvazione dell'utente (`openspec archive rag-metadata-enrichment`).
- Nessun push, merge, rebase o PR senza autorizzazione esplicita.
