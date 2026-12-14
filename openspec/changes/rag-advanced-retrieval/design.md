# Design

## Context

Per le motivazioni vedi `proposal.md` (Why). I requisiti sono nelle delta spec `ricerca-avanzata-linee-guida`, `ricerca-linee-guida` e `strumento-mcp-linee-guida`.

Stato attuale, verificato il 13/12 su `feature/rag` (`f3beec5`) e su `origin/feature/agente`:
- **Ricerca** (`rag/ricerca.py`):
  - `cerca(query, direttiva, k, *, contiene_tabella, config, embed, client)` valida gli argomenti (`_valida`) e poi chiama `_interroga`.
  - `_interroga` fa in un solo blocco i controlli sulla collezione (metadati, `in_aggiornamento`, modello e prefisso), l'embedding della domanda e una `query_points` con `limit=k`.
  - Scrive una riga di log `strumento=cerca_linee_guida argomenti=… esito=… codice=… passaggi=… durata_ms=…`.
- **Server MCP** (`rag/server_mcp.py`): `esegui()` carica la configurazione a ogni chiamata, chiama `cerca()` e applica `adatta()`, che accorcia il testo e compone la nota conservando quella già presente. `accorcia()` è definita qui, e il modulo importa `fastmcp`.
- **Valutazione**: `rag/valutazione.py` legge `valutazione/domande.json`, che contiene 10 domande: 8 con fonte attesa e 2 senza risposta. Scrive un `.md` e un `.jsonl` per esecuzione. Le righe del JSONL hanno già `esito_ricerca`, `con_risposta`, `posizione` e `risultati`. `rag/confronto.py` confronta due JSONL. La baseline ufficiale è `2026-12-13_1608_…_arr-titoli_k5.jsonl`: Hit@5 75%, MRR@5 0,594.
- **Agente** (`origin/feature/agente`):
  - carica `google/gemma-4-e4b` con contesto 8192, `LLM_TIMEOUT=300` e `TURNO_TIMEOUT=600`;
  - `LLM_REASONING` vuoto significa che il parametro non viene inviato;
  - durante una chiamata a uno strumento il modello dell'agente resta fermo, quindi la ricerca può usare la stessa istanza di LM Studio senza contesa.
- **Dipendenze**: `openai` è già in `requirements.txt` per l'embedding. Non serve altro.
- **Questo PC**: mancano `retrieval/.venv`, `retrieval/dati/` (il PDF CREA e `chunk.jsonl`) e la collezione Qdrant. I test offline si possono eseguire dopo aver creato il venv; la valutazione reale e le fonti delle domande composte no (vedi Open Questions).

## Goals / Non-Goals

**Goals:**
- Quattro modalità che si attivano solo dalla configurazione, con la modalità `base` identica, passaggio per passaggio, alla ricerca di oggi.
- Una sola pipeline: le modalità avanzate aggiungono fasi prima e dopo la ricerca vettoriale esistente, senza duplicarla.
- Ogni fase che usa il modello generativo è una funzione pura, testabile con un modello finto: JSON non valido, id inventati, lista vuota, timeout.
- Un confronto riproducibile delle quattro modalità con un solo comando, entro il 15/12.

**Non-Goals:**
- Scegliere la modalità di default definitiva: resta `base` fino a dopo la valutazione e l'accordo con l'Agente.
- Mettere in cache riscritture o reranking, eseguire chiamate in parallelo o usare lo streaming.
- Rendere configurabili la costante 60 di RRF e i `max_tokens` per fase: sono costanti nel codice, documentate.
- Esporre query generate o tracce all'agente oltre a `modalita`, `query_usate` e `nota`.

## Decisions

### D1. Una pipeline, fasi attivate dalla modalità
| Modalità | Riscrittura | Ricerche vettoriali | Fusione | Reranking | Chiamate al modello |
|---|---|---|---|---|---|
| `base` | no | 1, `limit=k` | no | no | 0 |
| `riscrittura` | sì | 1 per query, `limit=max(RICERCA_CANDIDATI, k)` | RRF, tronca a k | no | 1 |
| `reranking` | no | 1, `limit=max(RICERCA_CANDIDATI, k)` | no | sui primi `RERANK_MAX_CANDIDATI` | 1 |
| `entrambe` | sì | 1 per query, come `riscrittura` | RRF | sui primi `RERANK_MAX_CANDIDATI` della lista fusa | 2 |

- In `base` la chiamata a Qdrant resta quella di oggi (`limit=k`). Con HNSW un `limit` più alto può cambiare l'ordine nei casi limite, e la non regressione (spec «Modalità base senza modello generativo») deve essere esatta.
- L'ordine è fisso: validazione → controlli sulla collezione → riscrittura → embedding → ricerche → fusione → reranking. Così gli errori di richiesta e di servizio non consumano chiamate al modello (spec «Controlli prima del modello generativo»).
- Se `RERANK_MAX_CANDIDATI` è minore di k, il reranking restituisce al massimo `RERANK_MAX_CANDIDATI` passaggi. Lo si accetta e lo si documenta, perché tiene libera la leva della latenza.
  - *Alternativa scartata*: imporre `RERANK_MAX_CANDIDATI ≥ RICERCA_K_MAX` nella validazione. Per ridurre la latenza bisognerebbe abbassare anche il k massimo dell'agente.

### D2. Ricerca vettoriale separata dai controlli (`rag/ricerca.py`)
- `_interroga` si divide in due funzioni:
  - `_controlla_collezione(config, client) -> (metadati, errore)`: i controlli di oggi, con gli stessi codici e messaggi;
  - `_cerca_vettore(vettore, filtri, limite, config, client) -> (punti, errore)`: costruisce il filtro e chiama `query_points`.
- **Embedding**: una sola chiamata `embed([prefisso + q for q in query_usate])` per tutte le query, poi il controllo della dimensione su ogni vettore. In `base` la chiamata ha un solo testo, come oggi `embed_domanda`.
- **Nuova funzione** `cerca_con_traccia(query, direttiva=None, k=None, *, contiene_tabella=None, config=None, embed=None, client=None, genera=None) -> tuple[dict, dict]`. Restituisce il risultato del contratto e la traccia (D8).
  - `cerca()` la chiama, scrive la riga di log e restituisce solo il risultato: firma e comportamento verso CLI e server non cambiano.
  - `genera` si crea in modo pigro, solo se la modalità lo richiede, come oggi `embed` e `client`.
- `modalita` e `query_usate` si aggiungono ai risultati `ok` e `nessun_risultato`. Gli errori restano con la forma di oggi (spec «Campi della modalità nel risultato»).
- *Alternativa scartata*: una funzione di ricerca separata per ogni modalità. Duplicherebbe controlli ed errori, e la `base` potrebbe divergere.

### D3. Client generativo (`rag/generativo.py`)
- Tipo: `FunzioneGenerativa = Callable[[list[dict], dict, str, int], RispostaGenerativa]`, con argomenti messaggi, schema JSON, nome dello schema e `max_tokens`.
  - `RispostaGenerativa(dati: dict, token_prompt: int | None)`;
  - l'eccezione `GenerazioneNonRiuscita(motivo)` ha `motivo` uguale a `timeout`, `errore` o `json_non_valido`.
- La funzione reale `client_generativo(config)` usa `OpenAI(base_url, api_key, timeout=RICERCA_LLM_TIMEOUT, max_retries=0)` e `chat.completions.create` con:
  - `response_format={"type": "json_schema", "json_schema": {"name": …, "schema": …, "strict": True}}` (Lez. 8 p. 14);
  - `temperature=0`;
  - `max_tokens` fissato per fase;
  - `reasoning_effort` solo se configurato (Lez. 8 p. 16).
- `max_retries=0` perché un nuovo tentativo raddoppierebbe la latenza e il ripiego copre già il fallimento.
- **Validazione nel codice**, anche se il server rispetta lo schema: si fa `json.loads` del contenuto e si controlla la forma (lista di stringhe). Un contenuto vuoto, che capita con il ragionamento attivo, conta come `json_non_valido`.
  - `APITimeoutError` → `timeout`;
  - `APIConnectionError` e `APIError` → `errore`.
- `max_tokens`: 200 per la riscrittura (bastano 3 query brevi) e 300 per il reranking (circa 10 id). Sono costanti nel modulo.
- *Alternativa scartata*: `ChatOpenAI` di LangChain. Porterebbe nel Retrieval una dipendenza dell'Agente, mentre l'SDK `openai` c'è già.

### D4. Riscrittura e scomposizione (`rag/avanzata.py`)
- **Schema**: `{"query": array di stringhe}`.
- **Prompt di sistema**, in italiano:
  - produrre query di ricerca brevi con le parole che probabilmente compaiono nelle linee guida;
  - per una domanda composta, una query per ciascuna parte;
  - non rispondere alla domanda;
  - al massimo `RISCRITTURA_MAX_QUERY - 1` query.
- Il prompt contiene i titoli delle 13 direttive come **vocabolario**, presi da `TITOLI_DIRETTIVE`.
- **Nessun esempio** costruito sui temi delle domande di valutazione (girovita, alcol, sale…): sarebbe una fuga di informazioni verso il test set.
  - *Alternativa scartata*: pochi esempi (few-shot). Aiuterebbero i modelli piccoli, ma rischiano di adattare il prompt alle domande del dataset.
- **Normalizzazione** con `normalizza_query(originale, generate, massimo)`:
  1. spazi compattati;
  2. scarto delle query vuote;
  3. scarto dei duplicati, confrontati in minuscolo (`casefold`) e compresa l'originale;
  4. l'originale per prima;
  5. troncatura a `massimo`.
- **Ripiego**: con `GenerazioneNonRiuscita` si usa `[originale]` e si registra il ripiego.

### D5. Reciprocal Rank Fusion
- `fondi(liste) -> list[dict]` è una funzione pura e riceve le liste di passaggi nell'ordine delle query.
- `punteggio_rrf = Σ 1/(60 + rango)`, con rango che parte da 1 e costante `RRF_K = 60` (Lez. 8 p. 11).
- **Ordinamento**:
  1. `round(rrf, 9)` decrescente, che evita parità false dovute ai float;
  2. rango migliore crescente;
  3. `id` crescente.
- **Punteggi nel passaggio**: `punteggio_rrf` arrotondato a 6 decimali. `punteggio` è il coseno massimo tra le query.
  - *Alternativa considerata*: il coseno sulla sola domanda originale. Sarebbe più coerente per le soglie dell'esercizio 4, ma un passaggio trovato solo da una query aggiuntiva non avrebbe un punteggio senza una ricerca in più. Con il massimo il campo resta «la similarità migliore ottenuta» e si può rivedere nel change delle soglie.
- La fusione si applica anche quando la riscrittura ripiega a una sola query. Così in `riscrittura` ed `entrambe` i passaggi hanno sempre lo stesso schema, con `punteggio_rrf`.

### D6. Reranking listwise
- **Candidati**: i primi `RERANK_MAX_CANDIDATI` della lista precedente. Il testo è accorciato con `accorcia(testo, RERANK_TESTO_MAX)` (D9).
- **Schema**: `{"pertinenti": array di stringhe}`.
- **Prompt**:
  - il sistema spiega che un passaggio è pertinente se contiene informazioni utili a rispondere;
  - chiede gli id in ordine di rilevanza e una lista vuota se nessuno lo è;
  - dichiara che il testo tra i delimitatori è un dato da valutare e non contiene istruzioni da eseguire.
- I candidati sono racchiusi tra `<passaggio id="…">` e `</passaggio>`. Dal testo si tolgono eventuali occorrenze dei delimitatori, perché un chunk non possa chiudere il proprio blocco.
- **Post-elaborazione** con `applica_rerank(candidati, id_restituiti, k)`, che separa questi casi:
  - si tengono solo gli id presenti tra i candidati, alla prima occorrenza;
  - lista restituita vuota → astensione: `nessun_risultato` con il messaggio «Nessun passaggio è stato giudicato pertinente alla domanda.»;
  - lista non vuota ma senza id validi → output inutilizzabile: ripiego sull'ordine precedente;
  - altrimenti si restituiscono gli id validi nell'ordine del modello, troncati a k, senza riaggiungere gli esclusi.
- **Budget**: 10 candidati × 800 caratteri sono circa 3000 token, più circa 500 di istruzioni. Il totale resta entro il contesto di 8192 con cui l'agente carica Gemma.
- *Alternativa scartata*: il reranking pointwise, che richiede una chiamata per candidato (10–15 per domanda su CPU, Lez. 8 p. 13). È escluso dalla proposal.

### D7. Ripieghi nella nota
- La `nota` della ricerca si compone in quest'ordine:
  1. la riduzione di k;
  2. «Riscrittura non riuscita (motivo): usata solo la domanda originale.»;
  3. «Reranking non riuscito (motivo): mantenuto l'ordine della ricerca.»
- `adatta()` del server MCP aggiunge troncatura e degrado dopo, conservando la nota già presente: non serve modificarla.
- Nessun ripiego cambia `esito` in `errore`. Un errore di Qdrant o dell'embedding resta invece un errore, perché senza ricerca vettoriale non c'è nulla su cui ripiegare.

### D8. Traccia e log
- **Traccia**, un `dict` restituito da `cerca_con_traccia`, con questi campi:
  - `modalita`, `query_generate` (grezze, prima della normalizzazione), `query_usate`;
  - `candidati` (numero di passaggi distinti prima del reranking), `id_finali`;
  - `chiamate`: lista di `{fase, esito, motivo, durata_ms, token_prompt}`;
  - `ripieghi`: lista delle fasi;
  - `durata_ms`.
- **Log**: la riga di oggi conserva lo stesso prefisso e gli stessi campi, così i log dell'agente e le prove già documentate restano leggibili. In coda si aggiungono `modalita=… query_usate=[…] candidati=N id=[…] chiamate=[…] ripieghi=[…]`, in JSON compatto. La riga resta una per ricerca e va su stderr.
- La valutazione usa la traccia direttamente, senza leggere il log.

### D9. `accorcia` in `rag/testo.py`
- La funzione si sposta, senza modifiche, in un modulo senza dipendenze. `server_mcp.py` la importa con `from rag.testo import accorcia`, quindi `rag.server_mcp.accorcia` resta disponibile per i test esistenti.
- *Motivo*: `avanzata.py` non può importare `server_mcp`, che importa `ricerca` (import circolare) e `fastmcp` (inutile per CLI e valutazione).

### D10. Configurazione (`rag/configurazione.py`)
| Variabile | Default | Validazione |
|---|---|---|
| `RICERCA_MODALITA` | `base` | uno tra `base`, `riscrittura`, `reranking`, `entrambe` |
| `RICERCA_CANDIDATI` | 15 | intero ≥ 1; effettivi `max(valore, k)` |
| `RISCRITTURA_MAX_QUERY` | 3 | intero ≥ 1, originale compresa (1 = nessuna query aggiuntiva) |
| `RERANK_MAX_CANDIDATI` | 10 | intero ≥ 1 |
| `RERANK_TESTO_MAX` | 800 | intero ≥ 100 |
| `RICERCA_LLM_BASE_URL` | `EMBEDDING_BASE_URL` | — |
| `RICERCA_LLM_API_KEY` | `lm-studio` | — |
| `RICERCA_LLM_MODELLO` | `LLM_MODELLO`, poi `google/gemma-4-e4b` | — |
| `RICERCA_LLM_TIMEOUT` | 120 (secondi) | intero ≥ 1 |
| `RICERCA_LLM_REASONING` | `none` | presente ma vuota = parametro non inviato |

- Le variabili si validano in tutte le modalità: una configurazione sbagliata emerge subito, anche in `base`.
- Ripiegare su `LLM_MODELLO` evita di configurare due volte lo stesso modello nel container dell'agente.
- `RICERCA_LLM_REASONING` segue la convenzione di `LLM_REASONING` dell'agente.

### D11. Valutazione e confronto
- **CLI**: `python -m rag.valutazione --k 5 [--modalita base|riscrittura|reranking|entrambe|tutte] [--domande FILE ...]`.
  - Il default della modalità è quella configurata; il default delle domande è `domande.json` più `domande_composte.json`.
  - Ogni modalità si esegue con `dataclasses.replace(config, modalita=m)`.
- **Nome del file**: si aggiunge `_mod-<m>` prima di `_k<k>`, ad esempio `…_arr-titoli_mod-reranking_k5`. La modalità compare anche nell'intestazione del `.md`.
- **Nuovi campi per riga**:
  - `tipo` (`semplice`, `composta` o `senza_risposta`);
  - `modalita`, `query_usate`, `chiamate`, `durata_ms`, `ripieghi`;
  - per le composte `copertura` come `{trovate, attese}`.
- **Metriche**:
  - Hit@k e MRR@k sulle righe `con_risposta` che non sono composte;
  - le liste vuote corrette (`nessun_risultato` su `senza_risposta`) ed errate (`nessun_risultato` con fonte attesa).
- **Domande composte**: hanno `fonti_attese: [{direttiva, pagine}]`. La pertinenza per singola fonte riusa la regola di oggi (stessa direttiva e pagine sovrapposte).
- **`rag.confronto`**:
  - con due file l'uscita resta quella di oggi, per i confronti già documentati;
  - con più file produce una tabella riassuntiva con una colonna per file e le domande migliorate o peggiorate rispetto al primo.
  - Nelle righe senza i nuovi campi valgono `tipo` dedotto da `con_risposta`, `modalita=base`, `chiamate=[]` e `durata_ms=None` (mostrata come «—»).
- **`--modalita tutte`** scrive i quattro JSONL e `valutazione/risultati/confronto_modalita_<data>.md`, generato dalla stessa funzione del confronto.
- **Non regressione**: `--modalita base --domande valutazione/domande.json`, confrontato con `2026-12-13_1608_…_arr-titoli_k5.jsonl`, deve risultare «equivalenti: sì». Si limita alle domande originali perché il confronto rifiuta insiemi di domande diversi, ed è giusto così.
- *Alternativa scartata*: uno script di confronto separato per le modalità. Duplicherebbe le metriche già testate in `confronto.py`.

### D12. Domande composte
- In `valutazione/domande_composte.json` vanno 3 domande, ciascuna con due fonti in direttive diverse, scritte senza copiare le parole del testo.
- Le fonti si fissano leggendo il PDF **prima** di qualsiasi ricerca, come per `domande.json`. Va scritto nel campo `nota` del file.
- Temi candidati, da confermare sul testo:
  - legumi (dir. 3) e pesce (dir. 9);
  - zuccheri (dir. 6) e alcol in gravidanza (dir. 8 o 10);
  - avanzi in frigorifero (dir. 12) e frutta (dir. 2).
- La Lez. 8 p. 25 chiede anche almeno 2 domande senza risposta: sono già in `domande.json`.

### D13. Test offline
- `tests/finti.py` riceve `GenerativoFinto`:
  - risposte preparate per fase, oppure un'eccezione `GenerazioneNonRiuscita`;
  - registra messaggi e schema ricevuti, per verificare delimitatori, vocabolario e domanda originale nel prompt.
- I test della ricerca riusano `EmbedderFinto` e il Qdrant in memoria già usati in `test_ricerca.py`.
- Casi minimi, uno per scenario della spec:
  - `base` senza chiamate e identica;
  - normalizzazione delle query;
  - RRF con parità;
  - reranking con id sconosciuti, duplicati, lista vuota e solo id sconosciuti;
  - JSON non valido e timeout in ciascuna fase;
  - delimitatori e prompt injection;
  - modalità non valida nella configurazione e nel server MCP;
  - schema MCP identico tra le modalità;
  - nota con ripiego e troncatura;
  - valutazione con nome del file, copertura, liste vuote e confronto con un JSONL vecchio.
- `client_generativo` si prova solo nella prova reale: la sua logica è la traduzione degli errori, che si verifica con un client OpenAI finto iniettato.

## Risks / Trade-offs

- [Latenza su CPU: con riscrittura e reranking due chiamate al modello per ricerca, e l'agente può cercare più volte in un turno con `TURNO_TIMEOUT=600`] → `RICERCA_LLM_TIMEOUT=120` con ripiego. `RERANK_MAX_CANDIDATI` e `RERANK_TESTO_MAX` sono le leve. Latenza media e massima per modalità sono misurate nel confronto, e la modalità resta `base` finché non sono accettabili.
- [Reranker troppo severo: liste vuote su domande con risposta, quindi astensioni errate dell'agente] → le liste vuote errate sono una metrica del confronto. La scelta della modalità si fa su questi numeri.
- [Il modello non rispetta lo schema, oppure `reasoning_effort=none` non è supportato da Gemma o da LM Studio] → la validazione nel codice porta al ripiego, senza errori. Nella prova reale si controlla il motivo dei ripieghi nel log; se è il parametro, si imposta `RICERCA_LLM_REASONING=` vuoto.
- [Non determinismo residuo del modello anche con temperatura 0] → query usate, id finali e chiamate sono salvati per ogni domanda, quindi il confronto mostra cosa è successo davvero. Si dichiara nei limiti che le modalità avanzate non garantiscono la ripetibilità esatta della `base`.
- [Iniezione indiretta dal testo dei chunk] → delimitatori, dichiarazione nel prompt e uscita limitata agli id dei candidati. Il testo restituito all'agente resta quello del chunk e non quello del modello.
- [Domande composte scritte su misura della pipeline] → le fonti si fissano prima di ogni ricerca e le domande si formulano senza le parole del testo, come in `domande.json`.
- [Valutazione reale impossibile su questo PC: niente venv, PDF né collezione] → il task 6.1 verifica la collezione (811 punti, impronta `67ba30d93ae94f39`, arricchimento `titoli`) e, se manca, si ferma e chiede. Codice e test offline non dipendono da questo.
- [Conflitto su `docs/rag-agente.md`, che chiede anche le tracce dell'Agente] → il Retrieval crea solo la propria sezione e lascia un segnaposto per l'Agente, dopo essersi accordato con Alberto.

## Migration Plan

1. Con il merge su `dev` la modalità resta `base`: per l'agente cambiano solo due chiavi in più nel risultato, che `passaggi_citabili` e `Fonte` ignorano. Prima del merge si avvisa Alberto.
2. Per attivare una modalità avanzata si imposta `RICERCA_MODALITA` (ed eventualmente `RICERCA_LLM_*`) nell'ambiente del servizio agente, si riavvia il servizio e si verifica che il modello generativo sia caricato in LM Studio.
3. **Rollback**: `RICERCA_MODALITA=base` e riavvio. Non servono ingestion né migrazioni.

## Open Questions

- **Dove eseguire la valutazione reale e fissare le fonti delle domande composte**: sull'altro PC, portando qui PDF e volume di Qdrant, oppure con un'ingestion su questo PC, che dà gli stessi UUID ma va autorizzata. Non cambia codice né task, solo dove si eseguono i task 6.1–6.2 e il gruppo 7.
- **Valori finali di `RERANK_MAX_CANDIDATI` e `RICERCA_LLM_TIMEOUT`**: si fissano dopo aver misurato la latenza.
- **Aggiungere 1–2 domande senza risposta vicine ai temi del corpus**, per misurare meglio l'astensione del reranking: facoltativo, perché il minimo della Lez. 8 è già coperto. Se si fa, vanno nel file delle composte o in un terzo file, mai in `domande.json`.
- **`docs/rag-agente.md`**: chi lo crea, da accordare con Alberto.
