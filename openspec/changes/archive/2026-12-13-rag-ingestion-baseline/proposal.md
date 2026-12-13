# Proposal

## Why

La traccia C chiede di rispondere ai quesiti di educazione alimentare citando le linee guida ufficiali (Spec §4.1, §4.2). Per farlo serve una ricerca nei documenti come strumento dell'agente (Spec §1.1 punto 4). La parte Retrieval non ha ancora codice. L'agente è già pronto a usare `cerca_linee_guida`, ma i casi di prova che lo richiedono risultano «non eseguiti» (`agente/README.md` su `feature/agente`). Questo change costruisce la base su cui poggeranno il server MCP e le soglie: l'indice delle *Linee guida per una sana alimentazione* (CREA, revisione 2018) in Qdrant, più una ricerca semantica verificabile senza l'agente, seguendo la Lez. 7. La consegna è fissata al 16/12/2026, quindi il perimetro resta volutamente stretto.

## What Changes

- **Ingestion del PDF CREA** con un comando dedicato, eseguito a mano e non dall'agente:
  - lettura da un percorso configurabile;
  - pulizia di numeri di pagina, pagine vuote o separatrici, glifi anomali e parole spezzate a fine riga;
  - riconoscimento delle **13 direttive** e delle loro sezioni;
  - esclusione motivata di Presentazione, Preface e Introduzione;
  - tabelle tenute se leggibili e segnalate; quelle compromesse sono escluse solo nella parte tabellare.
- **Chunking gerarchico** direttiva → sezione → chunk:
  - confini su paragrafi e frasi; le sezioni lunghe si dividono con overlap;
  - un chunk non attraversa mai due direttive;
  - strategia, dimensione (1200) e overlap (200) letti dalla configurazione.
- **Metadati per chunk**:
  - ID citabile `d<direttiva>-s<sezione>-c<chunk>` (es. `d7-s3-c2`);
  - documento e versione, direttiva (numero e titolo), sezione;
  - pagina stampata e pagina fisica del PDF, sia iniziale sia finale per i chunk su più pagine;
  - posizione, testo originale, `contiene_tabella`, `qualita_estrazione`.
- **Embedding con LM Studio** (API compatibile OpenAI, `text-embedding-nomic-embed-text-v1.5`):
  - calcolati a lotti, con la dimensione verificata;
  - modello registrato nella collezione; il cambio di modello è bloccato salvo ricostruzione esplicita.
- **Indicizzazione in Qdrant**:
  - collezione `linee_guida_crea`, distanza coseno, un punto per chunk;
  - ID UUIDv5 deterministici e upsert;
  - rimozione dei punti obsoleti quando cambiano corpus o chunking;
  - indice sul payload `direttiva`.
- **Ricerca base** `cerca(query, direttiva=None, k=5)`, compatibile con il futuro strumento MCP `cerca_linee_guida`:
  - validazione degli argomenti e `k` con un massimo dalla configurazione (10);
  - filtro per direttiva applicato durante la ricerca;
  - risultato strutturato ed errori espliciti;
  - nessun LLM generativo. Si usa da una CLI.
- **Valutazione iniziale riproducibile**: almeno 8 domande con fonte attesa, identificata leggendo il PDF, e 2 senza risposta nel corpus; tabella dei risultati salvata nella repository.
- **Documentazione**:
  - `docs/retrieval.md` con le scelte, i limiti del parsing e le evidenze;
  - contratto 1 in `docs/contratti.md` (formato del risultato e degli ID);
  - `retrieval/README.md`;
  - sezione Retrieval in `.env.example`.

## Capabilities

### New Capabilities
- `ingestion-linee-guida`: trasformazione del PDF CREA in una collezione Qdrant interrogabile. Comprende riconoscimento della struttura, pulizia ed esclusioni, chunking, metadati e ID stabili, embedding, idempotenza e gestione dei punti obsoleti e del cambio di modello.
- `ricerca-linee-guida`: ricerca semantica sulla collezione, indipendente dall'agente. Comprende il contratto di ingresso e uscita compatibile con `cerca_linee_guida`, il filtro per direttiva, il limite su `k`, gli errori espliciti, la CLI e la valutazione con fonte attesa.

### Modified Capabilities
(nessuna: `openspec/specs/` è ancora vuota)

## Impact

- **Codice nuovo**, tutto nella cartella del proprietario: `retrieval/` (pacchetto Python, test, configurazione delle esclusioni, domande e risultati della valutazione, `README.md`, `requirements.txt`, `.gitignore` locale per PDF e dati generati).
- **Documenti**:
  - `docs/retrieval.md`, nuovo;
  - `docs/contratti.md` (contratto 1): file condiviso, la modifica si concorda col gruppo con una PR dedicata su `dev`, come chiede il CLAUDE.md;
  - `.env.example`: si aggiunge solo la sezione Retrieval.
- **Dipendenze nuove**, solo in `retrieval/requirements.txt`: PyMuPDF, `qdrant-client`, `openai`, `pytest`. PyMuPDF è una libreria nuova per lo stack del gruppo; `qdrant-client` e il client OpenAI sono già previsti dalla Lez. 7.
- **Servizi**: si usa il servizio `qdrant` già presente nel `docker-compose.yml` di `feature/app` (immagine `qdrant/qdrant:v1.20.3`, volume `qdrant_dati`, porta 6333). **Nessuna modifica** a `docker-compose.yml` né al codice di `agente/` e `app/`.
- **Altre parti**: l'agente riceverà in futuro passaggi con `id` nel formato `d7-s3-c2`. La compatibilità con l'estrazione delle citazioni (`agente/grafo/citazioni.py`) è già stata verificata.
- **Fuori perimetro**, ognuno con un change successivo:
  - server MCP ed esposizione come strumento;
  - integrazione con l'agente e blocco compose del server;
  - soglie di confidenza;
  - query rewriting, decomposizione, RRF, reranking;
  - trascrizione manuale o estrazione avanzata delle tabelle;
  - Dossier scientifico.
