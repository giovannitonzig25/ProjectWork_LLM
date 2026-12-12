# Tasks

## 1. Preparazione e verifica delle librerie

- [x] 1.1 Creare lo scheletro di `retrieval/`:
  - `rag/__init__.py`, `tests/__init__.py`;
  - `requirements.txt` con PyMuPDF, `qdrant-client`, `openai`, `pytest`, versioni fissate all'installazione;
  - `.gitignore` con `dati/`;
  - `README.md` con prerequisiti e creazione del virtualenv.

  Copiare il PDF in `retrieval/dati/linee-guida-crea-2018.pdf`.
  Verifica: `pip install -r requirements.txt` riesce; `git status` non mostra file di `dati/`.
- [x] 1.2 Verifica delle librerie sul PDF reale e sui client, senza scrivere ancora codice di produzione:
  - con PyMuPDF (`get_text("dict")`): flag del grassetto e dimensione dei titoli di sezione (direttive 4, 7 e 10), testo dei glifi `ϰ`, `͘` e `\x9f`, coordinate verticali delle Tabelle 7.1 e 9.1;
  - con `qdrant-client`: metadati di collezione, `create_payload_index` e `query_points` con filtro, in `:memory:` e contro `qdrant/qdrant:v1.20.3`.

  Verifica: esiti scritti nella sezione «Ispezione del PDF e delle librerie» di `docs/retrieval.md`, con la scelta tra grassetto ed espressioni regolari (D4) e tra metadati di collezione e payload (D10).
- [x] 1.3 Scrivere `rag/configurazione.py`: dataclass con le variabili di D13 e i default; un valore numerico non valido dà un messaggio che nomina la variabile. Aggiungere la sezione Retrieval a `.env.example`.
  Verifica: `pytest tests/test_configurazione.py` passa (default, valori dall'ambiente, numero non valido).

## 2. Estrazione, pulizia e struttura (senza servizi)

- [x] 2.1 Scrivere `rag/estrazione.py`: dal PDF alle righe (pagina fisica, testo, grassetto, dimensione, bbox); PDF mancante o illeggibile → errore con il percorso.
  Verifica: test su un PDF di due pagine generato con PyMuPDF nel test stesso (pagina e grassetto corretti) e sul percorso inesistente.
- [x] 2.2 Scrivere la pulizia in `rag/struttura.py`:
  - rimozione del numero di pagina e calcolo della pagina stampata;
  - pagine vuote e separatrici;
  - tabella dei glifi;
  - parole spezzate, anche a cavallo di pagina;
  - mappa offset → pagina.

  Verifica: test su righe costruite a mano: «fun-» / «21» / «zione» dà «funzione»; `\x9f` diventa punto elenco; la pagina separatrice «Più è meglio» viene scartata.
- [x] 2.3 Riconoscere le 13 direttive (D3): titoli noti, normalizzazione, fail-fast con l'elenco di quelle trovate.
  Verifica: test sintetici per `ϰ. BEVI OGNI GIORNO…` (direttiva 4), per «2. LE ETA' DELLA CRESCITA» che resta nella 10 e per una direttiva mancante che ferma l'analisi.
- [x] 2.4 Riconoscere le sezioni (D4), con `sezione` e `numero_sezione`.
  Verifica:
  - test sintetico con un titolo in linea col testo;
  - test sul PDF reale, saltato se il PDF manca: 13 direttive alle pagine fisiche 22, 40, 52, 62, 76, 92, 102, 112, 126, 146, 184, 204 e 224, e sezioni della direttiva 7 come nella spec.
- [x] 2.5 Applicare le esclusioni: pagine fisiche 1–19 e aree di `config/esclusioni.json` (`escludi` toglie, `degradata` marca), con un elenco delle esclusioni per il riepilogo.
  Verifica: test sintetico di una pagina con un'area esclusa e un paragrafo leggibile (il paragrafo resta, l'area no).
- [x] 2.6 Compilare `config/esclusioni.json` guardando ogni pagina con «Tabella» e registrare le decisioni (tabella, pagina, decisione, motivo) in `docs/retrieval.md`, sezione «Tabelle e limiti dell'estrazione». Documentare anche l'esclusione delle pagine iniziali.
  Verifica: test sul PDF reale per una pagina esclusa (testo tabellare assente, paragrafo leggibile presente).

## 3. Chunking, metadati e analisi

- [ ] 3.1 Scrivere `rag/chunking.py`, strategie `sezione` e `finestra` (D7).
  Verifica: test con sezione breve (un chunk); sezione di 3000 caratteri (chunk ≤ 1200 che finiscono su un confine di frase, overlap ≤ 200 fatto di frasi intere); frase più lunga del massimo che resta intera; nessun chunk tra due direttive.
- [ ] 3.2 Completare i metadati:
  - ID citabile e UUIDv5 (D8);
  - pagine stampate e fisiche, iniziali e finali;
  - `posizione`;
  - `contiene_tabella` e `qualita_estrazione` (caratteri raddoppiati compresi);
  - `impronta` (D9).

  Verifica: test su un chunk a cavallo di pagina (102–103 stampate, 103–104 fisiche); ID conforme a `^d\d+-s\d+-c\d+$`; UUID uguali in due esecuzioni; impronta che cambia con la dimensione dei chunk.
- [ ] 3.3 Scrivere `python -m rag.ingestion --solo-analisi`: scrive `dati/chunk.jsonl` e stampa il riepilogo (pagine escluse, direttive, sezioni e chunk per direttiva, esclusioni, caratteri non comuni rimasti). Aggiornare il README con il comando.
  Verifica: eseguirlo sul PDF reale (13 direttive) e confrontare con il PDF 5 chunk scelti a caso (pagina, direttiva, sezione, inizio del testo). Esito in `docs/retrieval.md`.

## 4. Embedding e indicizzazione in Qdrant

- [ ] 4.1 Scrivere `rag/embedding.py` (D10): lotti, prefissi, controllo della dimensione, errore di connessione con URL e modello. Aggiungere `EmbedderFinto` a `tests/finti.py`.
  Verifica: test con client finto: 450 testi a lotti di 32 producono 15 chiamate; prefisso applicato al testo inviato e non al payload; dimensione incoerente → errore.
- [ ] 4.2 Scrivere `rag/indice.py` (D9–D11):
  - collezione coseno con metadati e indice su `direttiva`;
  - upsert;
  - pulizia per `impronta`;
  - blocco al cambio di modello;
  - `--ricrea`.

  Verifica: test con `QdrantClient(":memory:")`:
  - due ingestion danno lo stesso numero di punti e gli stessi ID;
  - dopo il cambio di dimensione dei chunk restano solo i nuovi punti;
  - un modello diverso è rifiutato e la collezione resta invariata;
  - con `--ricrea` la collezione viene ricreata.
- [ ] 4.3 Completare `python -m rag.ingestion` (analisi → embedding → indice) con messaggi chiari per LM Studio o Qdrant non raggiungibili e senza modifiche alla collezione in caso di errore di embedding. Aggiornare il README.
  Verifica: test del comando con embedder finto e Qdrant in memoria; test con embedder che fallisce (messaggio con URL e modello, codice di uscita diverso da zero).
- [ ] 4.4 Prova reale: avviare Qdrant (D11) e LM Studio con il modello di embedding, poi:
  - eseguire due ingestion e registrare il numero di punti dopo ciascuna;
  - controllare dalla dashboard o dalle API dimensione 768, distanza coseno, metadati e indice su `direttiva`;
  - riavviare il container e ricontrollare il conteggio.

  Verifica: evidenze (comandi, conteggi, data) in `docs/retrieval.md`.

## 5. Ricerca e contratto

- [ ] 5.1 Scrivere `cerca(query, direttiva, k)` in `rag/ricerca.py` (D12, D14): validazione, `nota` per `k` ridotto, controllo di modello e dimensione, filtro durante la ricerca, errori con `codice`, `nessun_risultato`, una riga di log per chiamata.
  Verifica: test con `:memory:` ed embedder finto:
  - query vuota senza chiamate all'embedder;
  - direttiva 14 con l'elenco dei titoli;
  - k = 50 ridotto a 10 con nota; k = 0 come errore;
  - ricerca filtrata con soli risultati della direttiva 7;
  - collezione assente, Qdrant non raggiungibile, embedding non raggiungibile, modello incompatibile, collezione vuota;
  - risultato serializzato in JSON con tutti i campi del contratto e ID citabili.
- [ ] 5.2 Scrivere la CLI `python -m rag.ricerca "domanda" [--direttiva N] [--k K] [--json]`. Aggiornare il README.
  Verifica: test della funzione `main(argv)` con oggetti finti (output leggibile e JSON); prova reale con «Quanto sale al giorno?», `--direttiva 7 --k 3`, e con Qdrant fermo (messaggio senza traceback), registrata in `docs/retrieval.md`.
- [ ] 5.3 Aggiornare il contratto 1 in `docs/contratti.md`, partendo dalla versione di `feature/agente` (server MCP separato in `retrieval/`):
  - parametri, risultato ed errori;
  - formato `d7-s3-c2`;
  - nota su `titolo_direttiva` per le fonti.

  Stato «proposta», da concordare. Verifica: l'esempio JSON del contratto coincide con l'output reale di `--json` del task 5.2.

## 6. Valutazione iniziale

- [ ] 6.1 Leggere il PDF e scrivere `valutazione/domande.json` **prima di qualsiasi ricerca**: almeno 8 domande con `direttiva_attesa`, `pagine_attese` e nota sulla risposta, più 2 domande senza risposta nel corpus, scritte senza copiare le parole del testo.
  Verifica: file con almeno 10 domande; per ognuna con risposta, il testo è stato ritrovato nel PDF alle pagine indicate.
- [ ] 6.2 Scrivere `python -m rag.valutazione --k 5`: pertinenza (direttiva uguale e pagine sovrapposte), tabella Markdown e JSONL in `valutazione/risultati/` con configurazione nel nome, riepilogo «trovata in X casi su N». Aggiornare il README.
  Verifica: test della pertinenza (sovrapposizione delle pagine, direttiva diversa) e della tabella con risultati finti.
- [ ] 6.3 Eseguire la valutazione reale due volte e controllare che posizioni e punteggi coincidano. Scrivere le osservazioni nella tabella. Riportare in `docs/retrieval.md` la tabella, il confronto tra i punteggi delle domande con e senza risposta e i limiti emersi.
  Verifica: tabella versionata in `valutazione/risultati/` e sezione «Valutazione iniziale» in `docs/retrieval.md`.

## 7. Verifica d'insieme

- [ ] 7.1 Con LM Studio e Qdrant spenti, eseguire `pytest` da `retrieval/`: tutti i test passano, quelli sul PDF reale passano o si saltano se il PDF manca. Eseguire `openspec validate rag-ingestion-baseline --strict`. Verificare con `git status` che PDF, `dati/` e `.env` non siano tracciati.
  Verifica: output dei tre comandi riportato nel riepilogo del change.

## Workflow follow-up

- PR della parte verso `dev`, con avviso al gruppo per le modifiche a `docs/contratti.md`, `.env.example` e l'aggiunta di PyMuPDF allo stack; allineare il nome del branch (`feature/rag` o `feature/retrieval`).
- Archiviare il change dopo il merge su `dev` (`/openspec-archive-change`).
- Change successivi: server MCP `cerca_linee_guida` e blocco compose dell'agente (`QDRANT_URL`, `EMBEDDING_BASE_URL`); soglie di confidenza calibrate con la valutazione; eventuale estrazione avanzata delle tabelle.
