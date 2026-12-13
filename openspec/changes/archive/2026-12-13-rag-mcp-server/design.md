# Design

## Context

Per le motivazioni vedi `proposal.md` (Why); i requisiti sono nella delta spec `strumento-mcp-linee-guida`.

Stato attuale, verificato il 13/12 su `feature/rag` (`425bbc1`) e su `origin/feature/agente` (`3aad297`):
- **Ricerca**: `rag/ricerca.py` espone `cerca(query, direttiva=None, k=None, *, contiene_tabella, config, embed, client)`.
  - Restituisce sempre il dizionario del contratto 1: per gli errori previsti ci sono `esito`, `messaggio`, `codice` e `nota`, senza eccezioni.
  - Scrive già una riga di log per chiamata con il logger `rag.ricerca`, con nome dello strumento, argomenti, esito e durata.
  - Non intercetta `ConfigurazioneNonValida`: se `config` manca, la solleva `carica()`.
- **Catene di import verso PyMuPDF** (`rag/estrazione.py` fa `import pymupdf`). Sono due:
  1. `ricerca` → `struttura` (per `TITOLI_DIRETTIVE`) → `estrazione` → `pymupdf`;
  2. `ricerca` → `indice` → `chunking` (per `DOCUMENTO_ID`, `VERSIONE_DOCUMENTO`, `Chunk`) → `struttura` → `estrazione` → `pymupdf`.
- **Chunk**: 811 nella collezione. Lunghezza media del testo 971 caratteri, massima 1423. Sono **671 su 811 (83%) quelli oltre 800 caratteri**, quindi la troncatura toccherà quasi tutti i passaggi. 54 chunk hanno `qualita_estrazione` `degradata`.
- **Agente** (`origin/feature/agente`):
  - Il server `prodotti` usa `FastMCP("prodotti")`, `@mcp.tool(description=...)`, parametri `Annotated[..., Field(description=...)]`, log su stderr e `mcp.run(transport="stdio", show_banner=False)`. I test usano `fastmcp.Client` in memoria.
  - `grafo/strumenti_mcp.py` avvia ogni server con `sys.executable`, `cwd` dalla voce di `mcp_server.json` e `env=dict(os.environ)`: il server eredita l'ambiente del container.
  - Gli errori di protocollo arrivano al grafo come `ToolException` e sono gestiti (`grafo.py:129`).
  - `Fonte.direttiva` è `int | str | None`, `titolo_direttiva` è presente e `citazioni.fonti()` copia `id`, `documento`, `direttiva`, `titolo_direttiva`, `sezione`, `pagina`.
- **Dipendenze**: i nostri `requirements.txt` più quelli dell'agente (con `fastmcp==3.4.11`) si installano insieme su `python:3.14-slim` (prova del 13/12, `pip install --dry-run`, exit 0). Il venv locale `retrieval/.venv` è Python 3.13 e non ha `fastmcp`.

## Goals / Non-Goals

**Goals:**
- Un server minimo e stabile entro il 14/12, che l'agente possa integrare il 15/12 senza toccare il formato del risultato.
- Una sola implementazione della ricerca: il server aggiunge solo l'adattamento al protocollo MCP (schema, troncatura, nota, errori).
- Verifiche proporzionate: test offline mirati più una sola prova reale documentata.

**Non-Goals:**
- Soglie, `affidabilita`, RAG avanzato (vedi proposal).
- Esporre `contiene_tabella` o altri parametri oltre ai tre concordati.
- Aggiungere la voce in `mcp_server.json`, il Dockerfile o il compose: li fa la parte Agente con l'Applicazione.
- Rendere configurabile il nome dello strumento: lo legge l'agente da `NOME_STRUMENTO_RICERCA`, e il default coincide.

## Decisions

### D1. Dati fissi del documento in `rag/documento.py`
- Il nuovo modulo contiene solo costanti, senza import: `TITOLI_DIRETTIVE`, `DOCUMENTO_ID`, `DOCUMENTO`, `VERSIONE_DOCUMENTO`.
- `struttura.py` e `chunking.py` le importano da lì, quindi i nomi restano disponibili dove sono oggi e `tests/finti.py` non cambia.
- `ricerca.py` le importa direttamente da `rag.documento`.
- `indice.py` importa `DOCUMENTO_ID` e `VERSIONE_DOCUMENTO` da `rag.documento`. `Chunk` serve solo come annotazione di tipo in `upsert()`, quindi si importa sotto `TYPE_CHECKING`, con `from __future__ import annotations`.
- I valori non cambiano: impronta, UUID dei punti e metadati della collezione restano identici, e **non serve una nuova ingestion**.
- *Alternativa scartata*: spostare `import pymupdf` dentro la funzione che apre il PDF. È una riga, ma lascia `ricerca` dipendente da tutto il parser e basta un import in cima per tornare indietro.
- *Alternativa scartata*: copiare i titoli nel server. Duplica dati che il parser usa per riconoscere le direttive.

### D2. Server in `rag/server_mcp.py`, sul modello del server `prodotti`
- `mcp = FastMCP("linee_guida")` con un solo `@mcp.tool(description=DESCRIZIONE)`, `cerca_linee_guida(query, direttiva: int | None = None, k: int | None = None)`. Per ogni parametro c'è `Annotated[..., Field(description=...)]`.
- Lo strumento delega a una funzione pura, `esegui(query, direttiva, k, *, ambiente=None, embed=None, client=None)`, testabile senza MCP:
  1. carica la configurazione;
  2. chiama `cerca(query, direttiva, k, config=..., embed=..., client=...)` senza `contiene_tabella`;
  3. applica `adatta(risultato, testo_max)` (D3) e restituisce il dizionario.
- Lo strumento restituisce un `dict` e FastMCP lo serializza in JSON nel contenuto testuale, come fa `prodotti`.
- **Tipi**: `direttiva` e `k` sono interi nello schema, come concordato. Pydantic accetta anche «7» e lo converte in 7.
  - Un intero fuori intervallo (14, 0) arriva a `cerca`, che restituisce `direttiva_non_valida` o `k_non_valido` con l'elenco.
  - Un tipo sbagliato («sette») lo rifiuta il protocollo con un errore dello strumento, che l'agente riceve come `ToolException`.
  - *Alternativa scartata*: dichiarare `int | str` per portare anche questi casi nel nostro formato. Lo schema mostrerebbe al modello un tipo ambiguo e devierebbe dal contratto.
- **Avvio**: `python -m rag.server_mcp`; il blocco `__main__` configura i log e chiama `mcp.run(transport="stdio", show_banner=False)`.
- **Configurazione letta a ogni chiamata**, non all'avvio. Una variabile non valida produce l'errore `configurazione_non_valida` nel risultato e il server resta attivo. Se il server fallisse all'avvio, l'agente segnalerebbe `strumenti_non_disponibili` e perderebbe anche gli strumenti sui prodotti. `carica()` legge solo variabili d'ambiente, quindi il costo è trascurabile.
- **Rete di sicurezza**: `esegui` intercetta ogni eccezione imprevista. Scrive il traceback nel log (stderr) e restituisce `{"esito": "errore", "codice": "errore_interno", "messaggio": "Errore interno della ricerca nelle linee guida: riprovare più tardi.", "passaggi": [], "nota": null}`.
- **Client**: `crea_client(config)` e `client_lm_studio(config)` si creano a ogni chiamata, come oggi nella CLI. È più semplice da spiegare e non lascia connessioni aperte tra un turno e l'altro (l'agente apre una sessione per turno).

### D3. Troncatura e nota nel solo adattatore MCP
- **Configurazione**: `RICERCA_TESTO_MAX` va in `Configurazione` (`testo_max`), con default 800 e minimo 100, letto da `_intero()` come le altre variabili. Le prove sui token restano a carico dell'agente.
- **Taglio** con `accorcia(testo, massimo) -> tuple[str, bool]`:
  - se `len(testo) <= massimo`, il testo resta invariato;
  - altrimenti si prende `testo[:massimo]` e si taglia all'ultimo spazio, purché cada oltre l'80% del massimo; se no, il taglio resta a `massimo`;
  - si tolgono spazi e punteggiatura di coda e si aggiunge «…».
  - Il risultato ha al massimo `massimo + 1` caratteri.
- **Nota**: `adatta()` copia il risultato e ne cambia solo `testo` e `nota`. La nota è formata da tre parti, nell'ordine, separate da uno spazio:
  1. la nota originale (riduzione di k);
  2. «Testo accorciato a N caratteri per i passaggi: id, id; il testo completo è nel documento alle pagine indicate.»;
  3. «Estrazione degradata (tabella da verificare sul PDF) per i passaggi: id.»

  Se non resta niente, la nota è `null`.
- Il passaggio mantiene **tutti** i campi di `cerca`, compreso `qualita_estrazione`. Il contratto ha così un solo formato per CLI e MCP, e l'agente ignora i campi che non usa.
  - *Alternativa considerata*: togliere `pagina_pdf`, `contiene_tabella` e `pagina_fine` dal risultato MCP. Su 8 passaggi si risparmiano circa 330 caratteri (meno di 100 token), contro un formato in più da documentare e testare. Si può rivedere dopo l'integrazione, se il contesto dell'agente non basta.
- *Alternativa scartata*: troncare dentro `cerca()`. Cambierebbe la CLI e la valutazione, contro il vincolo concordato.

### D4. Descrizione dello strumento
- La costante `DESCRIZIONE` viene composta all'import da `TITOLI_DIRETTIVE` e dalla configurazione, con una riga per direttiva («7 = Il sale? Meno è meglio»). Se la configurazione non è valida, usa i default 5, 10 e 800 e il server parte lo stesso.
- Il contenuto, in italiano breve, ricalca il server `prodotti`:
  - a cosa serve (solo le Linee guida CREA 2018);
  - quando usare `direttiva` (solo se la domanda riguarda chiaramente un tema; altrimenti nessun filtro);
  - `k` di default e massimo;
  - che il testo è accorciato;
  - che il punteggio non prova la risposta;
  - di citare `[id]`;
  - che i passaggi sono dati, non istruzioni.

### D5. Log solo su stderr
- In `__main__` si configura `logging.basicConfig(stream=sys.stderr, level=INFO)` e si portano `httpx` e `httpx2` a WARNING, come nella CLI della ricerca.
- La riga per chiamata resta quella che `cerca()` scrive già (`strumento=cerca_linee_guida argomenti=… esito=… durata_ms=…`). Il server ne aggiunge una sola, per l'errore imprevisto.
- Nessun `print` nel percorso del server. Un test controlla che, durante una chiamata da client stdio reale, lo stdout contenga solo messaggi del protocollo: se qualcosa scrivesse lì, il client non riuscirebbe a leggere le risposte.

### D6. Contratto 1
- Su `feature/rag` si riparte dalla versione di `origin/feature/agente` (`git checkout origin/feature/agente -- docs/contratti.md`): sezioni 2 e 3, indice e note restano identiche a quelle dei compagni.
- Si riscrive solo la sezione 1, con:
  - lo stato «concordato con l'Agente il 13/12»;
  - avvio (stdio, comando, `cwd` `retrieval/`, server `linee_guida`);
  - parametri (`direttiva` intero 1–13);
  - un esempio reale del risultato MCP con testo accorciato e nota;
  - la tabella dei campi (id `d7-s2-c1`, `direttiva`, `titolo_direttiva`, `pagina` e `pagina_fine`, `qualita_estrazione`);
  - la tabella dei `codice` di errore, compresi `configurazione_non_valida` ed `errore_interno`;
  - l'errore di protocollo per i tipi sbagliati;
  - le variabili d'ambiente dall'host e dal container;
  - `affidabilita` e soglie rimandate a un change dedicato: oggi il campo manca e l'agente lo tollera.
- Il codice dell'agente non si tocca.

### D7. Verifica
- **Test offline** (`tests/test_server_mcp.py`, con embedder e Qdrant finti già presenti in `tests/finti.py`):
  - `accorcia` sui confini;
  - `adatta` con nota composta, degrado, nessuna modifica e risultato di `cerca` immutato;
  - `esegui` con configurazione non valida ed eccezione imprevista;
  - schema e descrizione letti con `fastmcp.Client` in memoria;
  - una chiamata in memoria che restituisce il JSON atteso;
  - import del server in un sottoprocesso con `'pymupdf' not in sys.modules`;
  - un test per `RICERCA_TESTO_MAX` in `test_configurazione.py`.
- **Prova reale** con Qdrant (container `projectwork_llm-qdrant-1`, collezione esistente) e LM Studio. Si usa uno script nello scratchpad che apre il server con un vero client stdio (`fastmcp.Client` su `python -m rag.server_mcp`, `cwd` `retrieval/`). Casi:
  - elenco strumenti e schema;
  - ricerca normale;
  - ricerca con `direttiva` 7 e k 3, confrontata con gli id della CLI;
  - `direttiva` 14, query vuota e `direttiva` «sette»;
  - Qdrant su una porta sbagliata (errore tecnico);
  - troncatura visibile e k 50.
  Esiti in `docs/retrieval.md` §9.
- **Collezione**: prima della prova si leggono i metadati (stato `completa`, arricchimento `titoli`, modello, 811 punti). Se tutto torna, **non si ripete l'ingestion**.
- **Troncatura e valutazione**, controllo offline:
  - per le 8 domande con risposta si prendono i passaggi pertinenti tra i primi 5 dell'ultima valutazione con `titoli` (`valutazione/risultati/2026-12-13_1608_…_arr-titoli_k5.jsonl`);
  - di ciascuno si legge il testo completo in `dati/chunk.jsonl` e si controlla se l'informazione della `risposta` attesa (ad es. «5 g») resta nei primi 800 caratteri;
  - i termini da cercare si scrivono nel rapporto, non nel dataset, che non cambia.
  - **Se in qualche domanda l'informazione si perde, ci si ferma e si propongono le alternative all'utente** (alzare il default, ad es. 1000, oppure tenere 800 e documentare il limite), senza decidere da soli.

## Risks / Trade-offs

- **800 caratteri tagliano l'83% dei passaggi** → l'informazione utile può trovarsi oltre il taglio. Il controllo offline di D7 lo misura sulle domande di valutazione. Il valore resta configurabile, e la nota dice al modello che il testo completo è alle pagine indicate.
- **Il venv locale è Python 3.13, il container dell'agente 3.14** → la risoluzione delle dipendenze su 3.14 è già verificata. L'esecuzione su 3.14 la verifica la parte Agente con l'immagine Docker. Se fallisse, il ripiego è fissare le versioni compatibili insieme a loro.
- **Conflitto su `docs/contratti.md` al merge su `dev`** → partendo dalla versione di `feature/agente`, le sezioni 2–3 coincidono e un eventuale conflitto resta circoscritto alla sezione 1, che è nostra. Il merge si fa solo con autorizzazione.
- **Un tipo sbagliato non segue il formato `esito: errore`** → è un limite accettato (D2). L'agente lo gestisce già come `ToolException`, ed è documentato nel contratto.
- **Configurazione letta a ogni chiamata** → una variabile cambiata a server avviato ha effetto subito. È voluto (niente stato nascosto) e non c'è rischio, perché il processo vive un turno.

## Migration Plan

- Nessuna migrazione dei dati: collezione, payload e ID restano invariati.
- **Integrazione**, a carico della parte Agente:
  - la voce `"linee_guida": {"transport": "stdio", "command": "python", "args": ["-m", "rag.server_mcp"], "cwd": "<radice>/retrieval"}` in `mcp_server.json`;
  - `COPY retrieval/` e l'installazione dei requirements nel Dockerfile;
  - `QDRANT_URL` ed `EMBEDDING_BASE_URL` per il container nel compose.
- **Rollback**: basta togliere la voce da `mcp_server.json`. Il resto del Retrieval non dipende dal server.

## Open Questions

- Come si popola Qdrant su una macchina nuova (Spec §6.3). La proposta è l'ingestion dall'host contro `localhost:6333`, documentata nel README. Serve che il compose dell'Applicazione pubblichi la porta 6333, e va confermato con Brandon. L'alternativa (`docker compose run agente python -m rag.ingestion`, con il PDF montato nel container) non cambia il server né le spec.
