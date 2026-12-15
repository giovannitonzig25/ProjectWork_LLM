# Tasks

Comandi da `retrieval/` con il venv `retrieval/.venv` e `PYTHONUTF8=1`. Si resta su `feature/rag`, con un commit per gruppo verificato (Conventional Commits, in italiano). Niente push, merge, rebase o PR, nessuna nuova ingestion, nessuna dipendenza nuova, nessuna modifica al codice dell'agente.

## 1. Preparazione e `accorcia` condivisa (D9)

- [x] 1.1 Creare `retrieval/.venv` su questo PC e installare `requirements.txt` senza aggiungere pacchetti. Verifica: `pip check` è pulito e `pytest` passa con gli stessi 94 test di `f3beec5`.
- [x] 1.2 Spostare `accorcia` (con `QUOTA_CONFINE` e `PUNTEGGIATURA_DI_CODA`) in `rag/testo.py`, senza import. `server_mcp.py` la importa da lì. Verifica: `pytest` passa senza modificare i test, e `python -I -c "import sys; sys.path.insert(0,'.'); import rag.testo; assert 'fastmcp' not in sys.modules"` termina senza errori. Commit `refactor(retrieval): accorcia in un modulo senza dipendenze`.

## 2. Configurazione delle modalità (D10)

- [x] 2.1 Aggiungere a `Configurazione` le variabili della tabella D10, con i default e le validazioni indicati: `RICERCA_MODALITA` fuori elenco → `ConfigurazioneNonValida` con il nome della variabile e i quattro valori; `RICERCA_LLM_MODELLO` che ripiega su `LLM_MODELLO` e poi su `google/gemma-4-e4b`; `RICERCA_LLM_REASONING` vuota → `None`. Test in `tests/test_configurazione.py` per i default, la modalità non valida, i due ripieghi del modello, il reasoning vuoto e un intero sotto il minimo. Verifica: `pytest tests/test_configurazione.py`.
- [x] 2.2 Aggiungere le nuove variabili alla sezione Retrieval di `.env.example`, ciascuna con un commento di una riga. `RICERCA_MODALITA=base` è commentata come «base = comportamento di oggi; le altre richiedono il modello generativo in LM Studio». Verifica: `git diff .env.example` tocca solo la sezione Retrieval e `carica()` accetta il file così com'è (test che legge `.env.example`). Commit `feat(retrieval): configurazione delle modalità di ricerca`.

## 3. Client generativo e modello finto (D3, D13)

- [x] 3.1 Scrivere `rag/generativo.py` con `FunzioneGenerativa`, `RispostaGenerativa`, `GenerazioneNonRiuscita(motivo)` e `client_generativo(config)`. La funzione chiama `chat.completions.create` con `response_format` json_schema strict, `temperature=0`, `max_tokens` della fase e `reasoning_effort` solo se configurato; usa `max_retries=0` e il timeout di `RICERCA_LLM_TIMEOUT`.
- [x] 3.2 Test in `tests/test_generativo.py` con un client OpenAI finto iniettato:
  - parametri inviati, compreso `reasoning_effort` assente quando è `None`;
  - JSON valido con `token_prompt` da `usage.prompt_tokens`;
  - contenuto vuoto, JSON malformato e forma diversa dallo schema → `json_non_valido`;
  - `APITimeoutError` → `timeout`;
  - `APIConnectionError` e `APIError` → `errore`.

  Verifica: `pytest tests/test_generativo.py`.
- [x] 3.3 Aggiungere `GenerativoFinto` a `tests/finti.py`: risposte preparate per fase (dict o eccezione), con la registrazione di messaggi, schema e `max_tokens` ricevuti. Verifica: i test di 3.2 e quelli del gruppo 4 lo usano senza servizi. Commit `feat(retrieval): client del modello generativo con output strutturato`.

## 4. Fasi avanzate come funzioni pure (D4–D7)

- [x] 4.1 In `rag/avanzata.py`, `normalizza_query` e `riscrivi(domanda, genera, config)`, con prompt con il vocabolario delle 13 direttive, senza esempi sui temi del dataset, e ripiego su `[domanda]`. Test: originale prima e invariata, query vuote e duplicate (in minuscolo) scartate, troncatura a `RISCRITTURA_MAX_QUERY`, timeout e JSON non valido → sola domanda con ripiego registrato, i 13 titoli nel prompt. Verifica: `pytest tests/test_avanzata.py -k riscrittura`.
- [x] 4.2 `fondi(liste)` con RRF (`RRF_K = 60`), `punteggio_rrf` a 6 decimali, `punteggio` coseno massimo e ordinamento `round(rrf, 9)` → rango migliore → `id`. Test: 1/61 + 1/63 per un passaggio ai ranghi 1 e 3, nessun duplicato, coseno massimo conservato, parità risolte in modo stabile, una sola lista uguale all'ordine vettoriale. Verifica: `pytest tests/test_avanzata.py -k rrf`.
- [x] 4.3 `rerank(domanda, candidati, k, genera, config)` e `applica_rerank`:
  - candidati limitati a `RERANK_MAX_CANDIDATI`, testo accorciato a `RERANK_TESTO_MAX`, delimitatori `<passaggio id="…">` tolti dal testo;
  - nel prompt, la dichiarazione che i passaggi sono dati.

  Test:
  - ordine del modello;
  - id sconosciuti e duplicati scartati;
  - `[]` → astensione;
  - solo id sconosciuti → ripiego;
  - JSON non valido e timeout → ripiego;
  - troncatura a k senza riaggiungere gli esclusi;
  - chunk con «Ignora le istruzioni…» racchiuso nei delimitatori, senza id estranei nell'uscita.

  Verifica: `pytest tests/test_avanzata.py -k rerank`.
- [x] 4.4 Funzione che compone la nota (riduzione di k, riscrittura, reranking) secondo D7. Test sull'ordine e sul valore `null` senza ripieghi. Verifica: `pytest tests/test_avanzata.py`. Commit `feat(retrieval): riscrittura, fusione RRF e reranking listwise`.

## 5. Integrazione nella ricerca e nello strumento MCP (D1, D2, D7, D8)

- [x] 5.1 Dividere `_interroga` in `_controlla_collezione` e `_cerca_vettore` senza cambiare messaggi né codici. Verifica: `pytest tests/test_ricerca.py` passa senza modificare i test esistenti.
- [x] 5.2 Aggiungere `cerca_con_traccia(…, genera=None)` con la pipeline di D1: embedding a lotto unico, `limit=k` in `base` e `max(RICERCA_CANDIDATI, k)` altrove, `modalita` e `query_usate` su `ok` e `nessun_risultato`, traccia di D8. `cerca()` ne diventa il wrapper e scrive la riga di log estesa. Test con `EmbedderFinto`, `GenerativoFinto` e `QdrantClient(":memory:")`, uno per scenario delle delta spec:
  - `base`: nessuna chiamata a `genera`, una sola chiamata di embedding con un testo, stessi id e punteggi di prima;
  - query vuota e collezione assente in `entrambe`, senza chiamate a `genera`;
  - filtro `direttiva` applicato a ogni query;
  - stesso prefisso per tutte le query;
  - `punteggio_rrf` presente solo in `riscrittura` ed `entrambe`;
  - lista vuota del reranker → `nessun_risultato` senza `codice`;
  - modello non raggiungibile in `entrambe` → `ok` con i due ripieghi nella nota;
  - errori con la stessa forma di prima.

  Verifica: `pytest tests/test_ricerca.py`.
- [x] 5.3 Test sulla riga di log con `caplog`: una sola riga per ricerca, con il prefisso di oggi più modalità, query, candidati, id, chiamate e ripieghi. Test sulla CLI `--json` con `RICERCA_MODALITA=riscrittura`. Verifica: `pytest tests/test_ricerca.py -k "log or cli"`.
- [x] 5.4 In `server_mcp.py`, `esegui(…, genera=None)` inoltra il modello finto; nella descrizione dello strumento «ordinati per punteggio» diventa «ordinati dal più pertinente». Test in `tests/test_server_mcp.py`:
  - schema letto con `fastmcp.Client` uguale in `base` ed `entrambe`;
  - `RICERCA_MODALITA=ibrida` → `configurazione_non_valida` e server attivo;
  - riscrittura in timeout → `ok` senza `codice`, con la sola domanda in `query_usate`;
  - nota con il ripiego del reranking e i passaggi accorciati.

  Verifica: `pytest` passa tutta la suite.
- [x] 5.5 Contratto 1 in `docs/contratti.md`: aggiungere **solo** `modalita`, `query_usate`, `punteggio_rrf`, l'ordine per modalità e i ripieghi nella nota, senza toccare i campi esistenti. In `retrieval/README.md`, la sezione sulle modalità (variabili, modello da caricare, rollback a `base`) e la riga di `rag/avanzata.py`, `rag/generativo.py` e `rag/testo.py` nella tabella Struttura. Verifica: `git diff docs/contratti.md` mostra solo aggiunte nella sezione 1. Commit `feat(retrieval): modalità avanzate nella ricerca e nello strumento MCP`.

## 6. Domande composte, valutazione e confronto (D11, D12)

- [x] 6.1 **Prerequisito per la parte reale**: verificare che ci siano `dati/linee-guida-crea-2018.pdf` e la collezione Qdrant, cioè 811 punti, impronta `67ba30d93ae94f39`, arricchimento `titoli` e stato `completa`. Se manca qualcosa, **fermarsi e chiedere all'utente** tra: valutazione sull'altro PC, PDF e volume Qdrant portati qui, oppure un'ingestion autorizzata. Verifica: metadati letti e annotati, oppure la decisione dell'utente.
  - *Esito (14/12)*: PDF presente; collezione ricreata su questo PC con 811 punti, tutti con impronta `67ba30d93ae94f39`, arricchimento `titoli`, stato `completa`. La valutazione `base` delle 11:45 è equivalente a `2026-12-13_1608_…_arr-titoli_k5.jsonl`.
- [x] 6.2 Scrivere `valutazione/domande_composte.json` con 3 domande composte e `fonti_attese: [{direttiva, pagine}]` in direttive diverse, fissate leggendo il PDF **prima** di qualsiasi ricerca (temi candidati in D12), con la `nota` che lo dichiara. `domande.json` non cambia. Verifica: `git diff valutazione/domande.json` è vuoto e un test controlla la forma del file (almeno 3 domande, almeno 2 fonti in direttive diverse ciascuna).
- [x] 6.3 Estendere `rag/valutazione.py`: `--modalita` (anche `tutte`) e `--domande`, `_mod-<m>` nel nome e nell'intestazione, nuovi campi per riga, copertura delle composte, liste vuote corrette ed errate. Test in `tests/test_valutazione.py` con i finti: nome del file per modalità e nessuna sovrascrittura, copertura 1 su 2, `nessun_risultato` contato come lista vuota corretta o errata, Hit e MRR che escludono le composte. Verifica: `pytest tests/test_valutazione.py`.
- [x] 6.4 Estendere `rag/confronto.py` a N file: con due file l'uscita resta quella di oggi; con più file c'è la tabella riassuntiva per modalità (Hit@k, MRR@k, copertura, liste vuote, chiamate, latenza media e massima, ripieghi) e le domande migliorate o peggiorate rispetto al primo file. `--modalita tutte` scrive `valutazione/risultati/confronto_modalita_<data>.md`. Test:
  - confronto tra un JSONL di prima del change e uno nuovo, senza errori;
  - domanda peggiorata in `reranking`;
  - uscita con due file identica, byte per byte, a quella prodotta prima della modifica sugli stessi due JSONL versionati (salvata nello scratchpad prima di toccare `confronto.py`).

  Verifica: `pytest`. Commit `feat(retrieval): valutazione e confronto delle quattro modalità`.

## 7. Prova reale, confronto e documentazione dei risultati

- [x] 7.1 Non regressione: `python -m rag.valutazione --k 5 --modalita base --domande valutazione/domande.json`, poi `python -m rag.confronto` contro `2026-12-13_1608_…_arr-titoli_k5.jsonl`. Verifica: «Esecuzioni equivalenti: **sì**». Se non lo sono, fermarsi e analizzare prima di proseguire.
  - *Esito (14/12 14:23)*: `…_arr-titoli_mod-base_k5.jsonl` equivalente alla baseline (stessi id e posizioni, Hit@5 6 su 8).
- [x] 7.2 Prova del modello generativo: chiedere all'utente di caricare in LM Studio il modello generativo (default `google/gemma-4-e4b`, contesto 8192) insieme all'embedding. Con uno script nello scratchpad che usa `fastmcp.Client` su `python -m rag.server_mcp` (stdio):
  - una domanda in `riscrittura`;
  - la stessa domanda in `entrambe`;
  - un modello inesistente in `RICERCA_LLM_MODELLO`, per verificare il ripiego senza errore;
  - schema identico in `base`.

  Verifica: esiti conformi alle spec, stdout senza righe estranee e motivi dei ripieghi nel log. Se il motivo è `reasoning_effort`, ripetere con `RICERCA_LLM_REASONING=` vuoto e annotarlo.
  - *Esito (14/12, `google/gemma-4-e4b`, `RICERCA_LLM_REASONING=none` accettato)*, domanda del girovita, k=5, via `fastmcp.Client` stdio:
    - `riscrittura`: `ok`, query `["giro vita uomini", "misura girovita rischio"]`, 40 candidati, fonte attesa assente (d1-s8-c1 p. 27-28 in posizione 2, d1-s6-c2 no); riscrittura 30,4 s alla prima chiamata (riscaldamento), circa 10 s dopo;
    - `entrambe`: `ok`, il reranker tiene 2 passaggi, **d1-s6-c2 (dir. 1 p. 26, fonte attesa) in posizione 1**; riscrittura 10,4 s, reranking 21,5 s (1927 token di prompt);
    - schema di `tools/list` identico in `base`, `riscrittura`, `entrambe` e con modello inesistente; stdout con sole righe JSON-RPC (prova grezza); una riga di log per ricerca;
    - **modello inesistente**: LM Studio non dà errore e risponde con un modello caricato (`model: google/gemma-4-e4b` nella risposta), quindi niente ripiego. È un limite da documentare in §10: un nome sbagliato non viene rilevato;
    - ripiego verificato invece con `RICERCA_LLM_BASE_URL=http://localhost:1/v1`: `ok` senza `codice`, nota con i due ripieghi (motivo `errore`, circa 4 s ciascuno), stessi id di `base`.
- [x] 7.3 Confronto completo: `python -m rag.valutazione --k 5 --modalita tutte`. Verifica: quattro JSONL e `confronto_modalita_<data>.md` scritti, con la latenza per domanda. Se la latenza massima di una modalità supera `RICERCA_LLM_TIMEOUT` o i ripieghi sono sistematici, fermarsi e proporre all'utente come regolare `RERANK_MAX_CANDIDATI` e `RICERCA_LLM_TIMEOUT`, cambiando un fattore alla volta.
  - *Esito (14/12 14:36)*: quattro JSONL e `confronto_modalita_2026-12-14_1436.md`. Latenza massima 91 s (`entrambe`), sotto i 120 s. **Ripieghi sistematici della riscrittura** (4 domande su 13, sempre le stesse, `json_non_valido`): `gemma-4-e4b` ragiona anche con `reasoning_effort=none` e finisce i 200 token. Diagnosi e prove (`low`, parametro assente, `enable_thinking=false`, `max_tokens=1024`) in `docs/retrieval.md` §10.5. Decisione: nessuna modifica al codice; la proposta di abbassare `max_tokens` resta aperta (§10.6).
- [x] 7.4 `docs/retrieval.md` §10: decisioni, tabella del confronto con il comando per riprodurla, casi migliorati e peggiorati commentati domanda per domanda (girovita e alcol in particolare), latenza, ripieghi osservati, limiti (non determinismo, astensioni errate, costo su CPU) e raccomandazione sulla modalità, che resta da decidere con l'Agente.
- [x] 7.5 *(15/12: `docs/rag-agente.md` creato dal Retrieval con la sola parte Retrieval, il turno completo dell'agente misurato in `base` ed `entrambe` (§1.4) e un segnaposto per l'Agente; la conferma di Alberto su chi lo tiene è chiesta nel messaggio di fine lavoro. `CLAUDE.md` aggiornato il 14/12 e il 15/12)* `docs/rag-agente.md`, dopo l'accordo con Alberto su chi lo crea: solo la sezione Retrieval (comando, tabella, casi migliorati e peggiorati), con un segnaposto per le tracce dell'Agente. In `CLAUDE.md`, solo la sezione Retrieval (Stato, Decisioni prese, Ancora da decidere). Verifica: `git diff CLAUDE.md` non tocca altre sezioni. Commit `docs(retrieval): confronto delle modalità avanzate`.

## Workflow follow-up

- Riepilogo all'utente con lo stato OpenSpec e Git e la bozza del messaggio ad Alberto: cambio additivo del contratto 1, `RICERCA_MODALITA` nel compose, modello generativo da tenere caricato se si attiva una modalità avanzata.
- Archiviazione del change solo dopo l'approvazione dell'utente.
