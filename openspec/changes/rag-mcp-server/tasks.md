# Tasks

Comandi da `retrieval/` con il venv `retrieval/.venv` e `PYTHONUTF8=1`. Si resta su `feature/rag`, con un commit per gruppo verificato (Conventional Commits, in italiano). Niente push, merge, rebase o PR.

## 1. Dati del documento separati dal parsing (D1)

- [x] 1.1 Creare `rag/documento.py` con `TITOLI_DIRETTIVE`, `DOCUMENTO_ID`, `DOCUMENTO`, `VERSIONE_DOCUMENTO`, senza import. Togliere le definizioni da `struttura.py` e `chunking.py` e importarle dal nuovo modulo. Verifica: `pytest` passa con gli stessi 78 test.
- [x] 1.2 Far importare `ricerca.py` da `rag.documento`; in `indice.py` prendere le costanti da `rag.documento` e `Chunk` solo sotto `TYPE_CHECKING`. Verifica: `python -I -c "import sys; sys.path.insert(0,'.'); import rag.ricerca; assert 'pymupdf' not in sys.modules"` termina senza errori.
- [x] 1.3 Verificare che i valori non cambino. `python -m rag.ingestion --solo-analisi` deve dare ancora 811 chunk, e gli `id` di `dati/chunk.jsonl` e l'impronta devono essere uguali a prima (confronto con una copia salvata nello scratchpad). Commit `refactor(retrieval): dati fissi del documento in un modulo senza dipendenze`.

## 2. Configurazione e troncatura (D3)

- [x] 2.1 Aggiungere `testo_max` a `Configurazione`, letto da `RICERCA_TESTO_MAX` (default 800, minimo 100). Test in `tests/test_configurazione.py` per il default, un valore valido, `abc` e un valore sotto il minimo; verifica con `pytest tests/test_configurazione.py`.
- [x] 2.2 Scrivere in `rag/server_mcp.py` le funzioni `accorcia(testo, massimo)` e `adatta(risultato, testo_max)`. Test in `tests/test_server_mcp.py`:
  - testo entro il limite invariato;
  - taglio a confine di parola, con «…» e al massimo `massimo + 1` caratteri;
  - parola più lunga del 20% finale tagliata al massimo;
  - nota che unisce riduzione di k, passaggi accorciati e passaggi degradati;
  - nota `null` se non c'è nulla da segnalare;
  - risultato originale non modificato;
  - `nessun_risultato` ed errori senza cambiamenti.

  Verifica con `pytest tests/test_server_mcp.py`.
- [x] 2.3 Aggiungere `RICERCA_TESTO_MAX=800` alla sezione Retrieval di `.env.example`, con il commento «solo per lo strumento MCP; la CLI mostra il testo intero». Verifica: `git diff .env.example` tocca solo la sezione Retrieval.

## 3. Server MCP (D2, D4, D5)

- [x] 3.1 Aggiungere `fastmcp==3.4.11` a `retrieval/requirements.txt` e installarlo nel venv. Verifica: `pip check` è pulito e `python -c "import fastmcp; print(fastmcp.__version__)"` stampa 3.4.11.
- [x] 3.2 Completare `rag/server_mcp.py`:
  - `esegui()`, con la configurazione a ogni chiamata, gli errori `configurazione_non_valida` ed `errore_interno` e il traceback solo nel log;
  - `DESCRIZIONE` con le 13 direttive, i parametri e i limiti;
  - `FastMCP("linee_guida")` con lo strumento `cerca_linee_guida(query, direttiva: int | None, k: int | None)` e la descrizione di ogni parametro;
  - il blocco `__main__` con i log su stderr e `mcp.run(transport="stdio", show_banner=False)`.

  Verifica con i test di 3.3.
- [x] 3.3 Test offline in `tests/test_server_mcp.py`, con `EmbedderFinto` e `QdrantClient(":memory:")`:
  - schema e descrizione letti con `fastmcp.Client` in memoria: un solo strumento, `query` obbligatoria e di tipo stringa, `direttiva` e `k` interi facoltativi, i 13 titoli nella descrizione;
  - una chiamata in memoria che restituisce JSON con `direttiva` intera, `titolo_direttiva`, testo accorciato e nota;
  - `direttiva` 14 con `codice` `direttiva_non_valida`;
  - `direttiva` «sette» rifiutata dal protocollo;
  - configurazione non valida ed eccezione imprevista restituite come `esito` `errore`, senza traceback nel messaggio;
  - import di `rag.server_mcp` in un sottoprocesso senza `pymupdf` in `sys.modules`.

  Verifica: tutta la suite `pytest` passa.
- [x] 3.4 Commit `feat(retrieval): server MCP cerca_linee_guida con testo accorciato`.

## 4. Troncatura sulle domande di valutazione (D7)

- [x] 4.1 Controllo offline, con uno script nello scratchpad, senza servizi né nuove ricerche:
  - per le 8 domande con risposta si prendono i passaggi pertinenti tra i primi 5 di `valutazione/risultati/2026-12-13_1608_…_arr-titoli_k5.jsonl`;
  - se ne legge il testo in `dati/chunk.jsonl`, lo si accorcia con `accorcia(…, 800)` e si verifica se resta il dato della `risposta` attesa (termini scelti a mano e riportati nel rapporto).

  Verifica: tabella domanda / passaggio / posizione del dato / esito, in `docs/retrieval.md` §9.
- [x] 4.2 **Se** in qualche domanda il dato si perde: fermarsi e presentare all'utente le alternative (alzare il default, ad es. 1000, oppure tenere 800 e documentare il limite) con una raccomandazione. Si prosegue solo dopo la sua scelta. Se il dato non si perde, scriverlo nel rapporto e proseguire.

## 5. Prova reale con un client stdio

- [x] 5.1 Avviare Qdrant (container `projectwork_llm-qdrant-1`) e chiedere all'utente di avviare LM Studio con `text-embedding-nomic-embed-text-v1.5`. Leggere i metadati della collezione: stato `completa`, arricchimento `titoli`, modello, 811 punti. Verifica: se tutto coincide, si annota «ingestion non ripetuta»; altrimenti ci si ferma e si chiede all'utente.
- [x] 5.2 Con uno script nello scratchpad che usa `fastmcp.Client` su `python -m rag.server_mcp` (stdio, `cwd` `retrieval/`) eseguire:
  - elenco strumenti e schema;
  - «Quante porzioni di frutta e verdura al giorno?» senza filtri;
  - «Quanto sale al giorno?» con direttiva 7 e k 3, con gli id confrontati con `python -m rag.ricerca … --json`;
  - `direttiva` 14, query «   » e `direttiva` «sette»;
  - `k` 50 (nota con la riduzione e la troncatura);
  - `QDRANT_URL=http://localhost:6399` (`qdrant_non_raggiungibile`, poi una seconda chiamata che riceve risposta);
  - `RICERCA_TESTO_MAX=abc` (`configurazione_non_valida`).

  Verifica: per ogni caso, esito atteso secondo la spec e stdout senza righe estranee al protocollo. Esiti e un risultato JSON d'esempio in `docs/retrieval.md` §9.

## 6. Contratto e documentazione

- [ ] 6.1 `git checkout origin/feature/agente -- docs/contratti.md`, poi riscrivere **solo** la sezione 1 secondo D6, con l'esempio reale preso da 5.2. Verifica: `git diff origin/feature/agente -- docs/contratti.md` mostra modifiche solo nella sezione 1.
- [ ] 6.2 In `retrieval/README.md` aggiungere:
  - avvio del server (`python -m rag.server_mcp`);
  - una tabella degli endpoint dall'host (`localhost:6333`, `localhost:1234/v1`) e dal container dell'agente (`qdrant:6333`, `host.docker.internal:1234/v1`);
  - la procedura per una macchina nuova, cioè Qdrant del compose più ingestion dall'host, segnalando che va confermata con l'Applicazione;
  - la riga di `rag/server_mcp.py` e `rag/documento.py` nella tabella Struttura.

  Verifica: i comandi del README coincidono con quelli usati in 5.2.
- [ ] 6.3 `docs/retrieval.md` §9: decisioni, esiti dei test, controllo della troncatura, prova reale e limiti (tipo sbagliato rifiutato dal protocollo, 83% dei passaggi accorciati, esecuzione su Python 3.14 da verificare nel container dell'agente).
- [ ] 6.4 `CLAUDE.md`, solo la sezione Retrieval (Stato, Decisioni prese, Ancora da decidere): server MCP fatto, troncatura fatta, `titolo_direttiva` concordato. Verifica: `git diff CLAUDE.md` non tocca altre sezioni. Commit `docs(retrieval): contratto 1 del server MCP, avvio e prova reale`.

## Workflow follow-up

- Riepilogo all'utente con lo stato OpenSpec e Git, e la bozza del messaggio ad Alberto e Brandon: voce per `mcp_server.json`, variabili del compose, porta 6333 per l'ingestion dall'host, richiesta al gruppo per PyMuPDF e fpdf2.
- Archiviazione del change solo dopo l'approvazione dell'utente.
