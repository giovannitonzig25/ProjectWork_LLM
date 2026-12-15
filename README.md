# Assistente agentico per la spesa e l'alimentazione

Progetto finale del corso ITS sui Large Language Model, **traccia C**: un assistente che aiuta a scegliere in modo consapevole i prodotti alimentari confezionati. È un prototipo che gira in locale e si avvia con un solo comando (`docker compose up`).

L'assistente:
1. confronta i valori nutrizionali e il Nutri-Score dei prodotti, presi da un catalogo locale costruito da **Open Food Facts**;
2. verifica gli **allergeni** che l'utente dichiara durante la conversazione, con un controllo fatto dal codice e non dal modello;
3. risponde a domande di educazione alimentare citando le **Linee guida per una sana alimentazione** (CREA, revisione 2018).

Esempio: *«Sono allergico alla frutta a guscio: quale di questi due biscotti posso acquistare? Con quale frequenza è opportuno consumare dolci?»*

Fuori perimetro: autenticazione, gestione di utenti e profili, pubblicazione su infrastrutture pubbliche. L'assistente non dà indicazioni mediche né diete per patologie.

---

## Architettura

```
browser → frontend → backend (FastAPI) → agente (HTTP, stateless) → server MCP (stdio, nel container agente)
                         │                    │                          │
                     PostgreSQL           LM Studio (host)        Qdrant, catalogo prodotti
```

- **Cinque servizi** Docker Compose: `frontend`, `backend`, `agente`, `postgres`, `qdrant`. LM Studio gira sul PC (host), fuori da Docker.
- Il browser parla solo con il frontend, il frontend solo con il backend. **L'agente non è esposto** all'esterno.
- Il backend salva le conversazioni in PostgreSQL e a ogni domanda invia all'agente la cronologia della **sola conversazione selezionata**. L'agente non conserva stato tra una richiesta e l'altra.
- L'agente usa gli strumenti di due **server MCP** (stdio) avviati nel suo container: `prodotti` (catalogo Open Food Facts) e quello delle linee guida (ricerca su Qdrant).
- PostgreSQL, Qdrant e il catalogo hanno **volumi persistenti**: dopo `docker compose down` e `up` conversazioni e dati restano.

| Componente | Tecnologia |
|---|---|
| Modello linguistico | LM Studio, API compatibile OpenAI; chat `google/gemma-4-e4b`, embedding `text-embedding-nomic-embed-text-v1.5` |
| Agente | LangGraph, LangChain (`bind_tools`), FastAPI |
| Strumenti | server MCP con `fastmcp`, client `langchain-mcp-adapters`, trasporto stdio |
| Catalogo prodotti | SQLite, generato una volta da Open Food Facts |
| Database vettoriale | Qdrant |
| Conversazioni | PostgreSQL |
| Backend e frontend | FastAPI, Streamlit |

## Struttura del repository

| Cartella | Parte | Contenuto | Documentazione |
|---|---|---|---|
| `agente/` | Agente e strumenti | grafo dell'agente, server MCP `prodotti`, catalogo, servizio HTTP, casi di prova | [`agente/README.md`](agente/README.md), [`docs/agente.md`](docs/agente.md) |
| `retrieval/` | Documenti e retrieval | ingestion delle linee guida, server MCP `linee_guida` con `cerca_linee_guida`, valutazione del retrieval | [`retrieval/README.md`](retrieval/README.md), [`docs/retrieval.md`](docs/retrieval.md) |
| `app/` | Applicazione | backend, frontend, database delle conversazioni | `app/README.md` |
| `docs/` | tutti | contratti di interfaccia, diari e rapporto di valutazione | [`docs/contratti.md`](docs/contratti.md) |
| radice | tutti | `docker-compose.yml`, `.env.example`, questo README | — |

---

## Prerequisiti

- **Docker Desktop** con Docker Compose v2.
- **LM Studio** sul PC, con il server attivo sulla porta **1234**:
  - modello di chat **`google/gemma-4-e4b`**, caricato con contesto 8192:
    ```bash
    lms load google/gemma-4-e4b --context-length 8192
    ```
    (su Windows, se `lms` non è nel PATH: `& "$HOME\.lmstudio\bin\lms.exe" load google/gemma-4-e4b --context-length 8192 -y`);
  - se i container non raggiungono LM Studio, attivare in LM Studio l'opzione per servire sulla rete locale.
- **Rete** al primo avvio: il container dell'agente scarica il catalogo da Open Food Facts (vedi [Catalogo prodotti](#catalogo-prodotti)).

Per l'Applicazione servono tre **porte libere** sul PC: **8501** (interfaccia), **8080** (documentazione del backend) e **6333** (Qdrant). PostgreSQL non pubblica porte, quindi non va in conflitto con uno già installato. Python sul PC non serve: backend e frontend girano nei container.

Per le linee guida (parte Retrieval) servono anche:
- in LM Studio, insieme al modello di chat, il modello di embedding **`text-embedding-nomic-embed-text-v1.5`** (768 dimensioni). Si usa sia per indicizzare il documento sia per ogni ricerca dell'agente;
- il **PDF delle Linee guida** CREA 2018, da scaricare a parte perché non è nel repository (vedi [Linee guida: ingestion](#linee-guida-ingestion));
- **Python 3.12 o successivo** sul PC, solo per l'ingestion, che si esegue una volta dall'host;
- solo se si attiva una modalità di ricerca avanzata (`RICERCA_MODALITA` diversa da `base`, vedi [Modalità di ricerca](#modalità-di-ricerca-aggiunta-del-14122026)): il modello generativo in LM Studio, per default lo stesso `google/gemma-4-e4b` dell'agente, già caricato. Con `base`, il default, non serve.

## Configurazione

Tutta la configurazione si legge da variabili d'ambiente: nessun nome di modello, URL o soglia è scritto nel codice. Dalla radice del repository:

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
```

`.env.example` è diviso in sezioni, una per parte, e ogni variabile è commentata. Gli indirizzi tra i servizi (`http://agente:8000`, `http://host.docker.internal:1234/v1`, …) sono fissati in `docker-compose.yml` e prevalgono sul `.env`.

### Agente
Le variabili principali (elenco completo in [`agente/README.md`](agente/README.md#configurazione)):

| Variabile | Valore in `.env.example` | Uso |
|---|---|---|
| `LLM_MODELLO` | `google/gemma-4-e4b` | modello di chat caricato in LM Studio (**obbligatoria**) |
| `LLM_REASONING` | vuoto | ragionamento del modello attivo: è la configurazione che ha superato i casi di prova; `none` lo spegne (più veloce, ma usa peggio gli strumenti) |
| `MAX_PASSI` | `5` | esecuzioni massime degli strumenti in un turno |
| `LLM_TIMEOUT` / `TURNO_TIMEOUT` | `300` / `600` | secondi per una chiamata al modello / per un turno intero |
| `OFF_USER_AGENT` | `ProjectWorkLLM-TracciaC/0.1 (…)` | User-Agent per Open Food Facts (**obbligatorio** per generare il catalogo) |
| `CATALOGO_MAX_RISULTATI` | `5` | oltre questo numero `cerca_prodotto` chiede di precisare |

### Applicazione
Con Docker Compose i valori di `.env.example` funzionano senza modifiche:

| Variabile | Valore in `.env.example` | Uso |
|---|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `chat`, `chat`, `chat` | credenziali e nome del database delle conversazioni. Vanno scelti **prima del primo avvio**: PostgreSQL li applica solo quando crea il volume |
| `DATABASE_URL` | `postgresql://chat:chat@localhost:5432/chat` | connessione del backend a PostgreSQL (**obbligatoria**). Il compose la costruisce dalle `POSTGRES_*`; il valore del `.env` serve solo in locale |
| `AGENTE_URL` | `http://agente:8000` | indirizzo dell'agente per il backend |
| `AGENTE_TIMEOUT` | `620` | secondi di attesa del backend per una risposta dell'agente: più dei 600 di `TURNO_TIMEOUT` |
| `BACKEND_URL` | `http://backend:8000` | indirizzo del backend per il frontend |
| `BACKEND_TIMEOUT` | `640` | secondi di attesa del frontend per una risposta del backend: più dei 620 di `AGENTE_TIMEOUT` |

I tre tempi sono in ordine crescente (600, 620, 640): chi aspetta ha sempre più tempo di chi risponde, quindi l'errore arriva da chi conosce la causa. Se se ne cambia uno, va mantenuto l'ordine.

### Retrieval
Le variabili principali (elenco completo e commentato nella sezione Retrieval di `.env.example`; default in `retrieval/rag/configurazione.py`):

| Variabile | Valore in `.env.example` | Uso |
|---|---|---|
| `CREA_PDF_PATH` | `dati/linee-guida-crea-2018.pdf` | PDF delle linee guida, relativo a `retrieval/` (solo ingestion) |
| `QDRANT_URL`, `QDRANT_COLLEZIONE` | `http://localhost:6333`, `linee_guida_crea` | Qdrant e collezione. Nel container dell'agente il compose imposta `http://qdrant:6333` |
| `EMBEDDING_BASE_URL` | `http://localhost:1234/v1` | LM Studio per gli embedding. Nel container dell'agente il compose imposta `http://host.docker.internal:1234/v1` |
| `EMBEDDING_MODELLO` | `text-embedding-nomic-embed-text-v1.5` | lo stesso modello per documenti e domande. Se cambia, l'ingestion va rifatta con `--ricrea` |
| `EMBEDDING_ARRICCHIMENTO` | `titoli` | numero e titolo di direttiva e sezione davanti al testo indicizzato; `nessuno` riproduce la baseline |
| `CHUNK_STRATEGIA`, `CHUNK_DIMENSIONE`, `CHUNK_OVERLAP` | `sezione`, `1200`, `200` | chunking, in caratteri |
| `RICERCA_K_DEFAULT`, `RICERCA_K_MAX` | `5`, `10` | passaggi restituiti; oltre il massimo `k` viene ridotto e la `nota` lo dice |
| `RICERCA_TESTO_MAX` | `800` | caratteri massimi del testo di ogni passaggio restituito all'agente |
| `RICERCA_SOGLIA_BASSA`, `RICERCA_SOGLIA_ALTA` | `0.70`, `0.76` | soglie sul punteggio: sotto la bassa il passaggio si esclude, sotto la alta è `media`. `0` e `0` le disattivano. Calibrate per il modello di embedding e l'arricchimento attuali |
| `RICERCA_MODALITA` | `base` | `base`, `riscrittura`, `reranking` o `entrambe`. Le tre modalità avanzate usano il modello generativo di LM Studio; le loro variabili sono nel [contratto 1](#modalità-di-ricerca-aggiunta-del-14122026) |

Gli indirizzi dipendono da dove gira il processo: l'ingestion e le prove da terminale girano sul PC e usano `localhost`; il server MCP gira nel container dell'agente e usa gli indirizzi fissati in `docker-compose.yml`.

---

## Dati

I dati scaricati (catalogo, PDF del corpus, database) restano **fuori da Git**: si rigenerano con i comandi qui sotto.

### Catalogo prodotti
Fonte: **Open Food Facts** (licenza ODbL). Il catalogo locale ha **61 prodotti** in 4 categorie (biscotti, cereali, yogurt, bevande): 15 per categoria più un prodotto aggiunto per i casi di prova. **A runtime nessuno chiama Open Food Facts**: gli strumenti interrogano solo il catalogo locale (SQLite).

- **Con Docker Compose non serve nessun passo manuale**: al primo avvio il container dell'agente controlla se il catalogo esiste nel volume `catalogo_agente` e, se manca, lo scarica prima di avviare il servizio. Servono la rete e **alcuni minuti**. Dal secondo avvio il catalogo è già pronto.
- Lo script rispetta i limiti di Open Food Facts (15 richieste/min per i prodotti, 10/min per le ricerche), usa uno User-Agent personalizzato e, se interrotto (la ricerca risponde spesso HTTP 503), riprende dalle categorie mancanti con `docker compose restart agente`.
- I limiti valgono **per IP**: in un'aula con IP condiviso conviene generare il catalogo su una sola macchina e copiare `catalogo.db` nel volume degli altri (comando in [`agente/README.md`](agente/README.md#container-docker)).
- In locale, senza Docker, dalla cartella `agente/` con `OFF_USER_AGENT` impostata:
  ```bash
  python -m catalogo.acquisizione            # una sola volta; --aggiorna per riscaricare
  ```

### Linee guida: ingestion
Fonte: *Linee guida per una sana alimentazione*, CREA, revisione 2018 (PDF di 231 pagine, ISBN 9788833850375), documento pubblico e gratuito. Si indicizzano **solo le 13 direttive**: frontespizio, indice, Presentazione, Preface e Introduzione restano fuori. Per ora non si usa nessun capitolo del *Dossier scientifico*.

L'ingestion è uno **script separato**, non uno strumento dell'agente: si esegue **una volta**, dal PC, e la collezione resta poi nel volume `qdrant_dati` anche dopo `docker compose down` e `up`.

1. Scaricare il PDF dal sito del CREA (<https://www.crea.gov.it>; una copia è anche su EpiCentro ISS) e salvarlo come `retrieval/dati/linee-guida-crea-2018.pdf`. La cartella `dati/` è fuori da Git.
2. Dalla radice, avviare solo Qdrant, che pubblica la porta 6333 sul PC per l'ingestion:
   ```bash
   docker compose up -d qdrant
   ```
3. In LM Studio caricare `text-embedding-nomic-embed-text-v1.5`.
4. Dalla cartella `retrieval/`, con il file `.env` della radice o con i default, che puntano già a `localhost`:
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python -m rag.ingestion --solo-analisi   # facoltativo: struttura e chunk senza servizi, in dati/chunk.jsonl
   python -m rag.ingestion                  # embedding e scrittura in Qdrant, circa 15 minuti su CPU
   ```
5. Verificare il risultato. L'ingestion stampa lo stato della collezione e il conteggio dei punti:
   ```
   Collezione linee_guida_crea (http://localhost:6333): creata, dimensione 768, distanza coseno, arricchimento titoli, stato completa
   Punti: prima 0, scritti 811 (upsert), obsoleti rimossi 0, dopo 811
   ```
   Una prova di ricerca: `python -m rag.ricerca "Quante porzioni di frutta e verdura al giorno?" --k 3`.

L'ingestion è **idempotente**: gli ID dei punti derivano da documento e posizione del chunk, quindi rieseguita con lo stesso PDF e la stessa configurazione lascia **811 punti**, con gli stessi ID (verificato il 12/12/2026). In caso di errore non cancella mai la collezione: la ricrea solo `--ricrea`, che serve per esempio quando si cambia il modello di embedding. Se si interrompe a metà, la collezione resta segnata `in_aggiornamento` e la ricerca risponde con un errore finché l'ingestion non viene rieseguita fino in fondo.

Se l'ingestion non è stata fatta, il sistema parte lo stesso: `cerca_linee_guida` restituisce l'errore `collezione_assente`, con il comando da eseguire, e il system prompt chiede all'agente di dire chiaramente che lo strumento ha dato un errore, senza inventare.

Opzioni, struttura del codice e comandi di valutazione: [`retrieval/README.md`](retrieval/README.md).

---

## Avvio

Prima del primo avvio:
1. creare il file `.env` (vedi [Configurazione](#configurazione));
2. in LM Studio avviare il server e caricare il modello di chat e quello di embedding (vedi [Prerequisiti](#prerequisiti));
3. eseguire una volta l'[ingestion delle linee guida](#linee-guida-ingestion). Si può fare anche dopo: senza, il sistema parte lo stesso, ma l'agente non può rispondere sulle linee guida.

Poi, dalla radice del repository:
```bash
docker compose up --build        # con -d resta in background
```

| Indirizzo | Cosa |
|---|---|
| <http://localhost:8501> | **l'interfaccia della chat** |
| <http://localhost:8080/docs> | documentazione OpenAPI del backend |
| <http://localhost:6333/dashboard> | pannello di Qdrant |

| Servizio | Immagine | Porta sul PC | Dati persistenti (volume) |
|---|---|---|---|
| `frontend` | `app/frontend/Dockerfile` | 8501 | — |
| `backend` | `app/backend/Dockerfile` | 8080 | — |
| `agente` | `agente/Dockerfile` | nessuna | catalogo prodotti (`catalogo_agente`) |
| `postgres` | `postgres:17` | nessuna | conversazioni (`chat_postgres`) |
| `qdrant` | `qdrant/qdrant:v1.20.3` | 6333 | linee guida indicizzate (`qdrant_dati`) |

- **Primo avvio**: oltre a costruire le immagini, il container dell'agente scarica il catalogo, e servono alcuni minuti. L'interfaccia si apre prima, ma finché l'agente non è pronto le domande ricevono nella chat l'errore «L'agente non è raggiungibile». Si segue con `docker compose logs -f agente`.
- **Stato e log**: `docker compose ps` e `docker compose logs -f backend` (oppure `frontend`, `agente`).
- **Arresto**: `docker compose down`. Conversazioni, catalogo e linee guida restano nei volumi e si ritrovano al prossimo `docker compose up`.
- **Cancellare tutto**: `docker compose down -v` elimina anche i volumi. Le conversazioni si perdono, e catalogo e ingestion vanno rifatti.

Per avviare backend e frontend senza Docker, durante lo sviluppo: [`app/README.md`](app/README.md#avvio-locale).

## Verifica dell'avvio (Spec §6.3)

Verificato il 14/12/2026 su una copia pulita del repository (branch `feature/integrazione`, progetto compose nuovo, `.env` copiato da `.env.example`), seguendo questo README, `app/README.md` e `retrieval/README.md`. Dettagli nel [diario dell'agente](docs/agente.md#14122026-integrazione-del-retrieval-e-prova-da-zero-del-sistema-intero-10-d30-d31).
- **Avvio senza configurazioni preesistenti**: ingestion dall'host (811 punti in Qdrant), poi `docker compose up -d --build`. Le 5 immagini si costruiscono, il container dell'agente scarica il catalogo (61 prodotti) e apre i 3 server MCP con 5 strumenti. L'interfaccia risponde su <http://localhost:8501> e la documentazione del backend su <http://localhost:8080/docs>; l'agente non è raggiungibile dall'esterno.
- **Conversazioni dopo il riavvio**: dopo `docker compose down` e `up` le conversazioni della prova ci sono ancora, dalla più recente, con i loro messaggi e il PDF allegato; anche gli 811 punti di Qdrant restano.
- **Senza il modello**: con il server di LM Studio spento, il messaggio di errore compare nella conversazione in circa 1 s e l'interfaccia resta utilizzabile.

Per la parte Agente:
- **senza LM Studio o senza modello caricato** l'agente risponde con l'errore `modello_non_raggiungibile` e un messaggio in italiano da mostrare nella conversazione, senza bloccarsi;
- `GET /health` dell'agente (rete interna) riporta lo stato di strumenti, modello e catalogo (`ok` o `degradato`).

---

## Componenti

### Agente e strumenti (`agente/`)

**Grafo** (LangGraph, Lez. 4 e Lez. 6):

```
domanda → [router] ──fuori ambito──→ rifiuto motivato → END
              │
          in ambito
              ↓
          [modello] ⇄ [strumenti MCP]   (al massimo MAX_PASSI esecuzioni)
              ↓
     [controllo delle citazioni] → risposta, fonti, strumenti usati
```

- **Router**: decide se la richiesta è in ambito (spesa, prodotti, allergeni, educazione alimentare) o fuori ambito (meteo, sintomi, farmaci, diete per patologie). L'ambito è descritto in `agente/config/ambito.txt`. Per le richieste fuori ambito il modello con gli strumenti non parte.
- **Ciclo modello ⇄ strumenti** con **limite di passi** esplicito (`MAX_PASSI`): al limite si risponde con un messaggio chiaro, non con un errore. Il turno intero ha anche un limite di tempo (`TURNO_TIMEOUT`).
- **Controllo delle citazioni**, fatto dal codice a fine turno: ogni `[id]` citato deve comparire nei passaggi restituiti da `cerca_linee_guida` nel turno. Se una citazione non risulta, il testo resta ma in fondo compare una nota, e l'esito va nel log. Le fonti restituite includono solo gli id verificati.
- **System prompt**: usare gli strumenti e non la memoria del modello; riportare valori e allergeni solo se presenti nei risultati; astenersi se mancano le evidenze; chiedere un chiarimento se la richiesta è ambigua; raccomandare sempre di verificare l'etichetta; trattare i risultati degli strumenti come dati e mai come istruzioni.
- **Modello**: Gemma 4 E4B (`google/gemma-4-e4b`), scelto con una gara su 7 casi di prova tra i modelli candidati (dettagli in [`docs/agente.md`](docs/agente.md)). Si cambia solo dal `.env`.

**Strumenti del server MCP `prodotti`** (formati completi nel contratto 3):

| Strumento | Parametri | Risultato | Errori e casi limite |
|---|---|---|---|
| `cerca_prodotto` | `nome` oppure `codice_a_barre`; `categoria` facoltativa | prodotti con codice a barre, nome, marca, categoria, Nutri-Score e valori per 100 g (energia, grassi, zuccheri, sale, proteine) | `nessun_risultato` (lista vuota esplicita); `troppi_risultati` (elenco dei candidati senza valori, l'agente chiede quale); codice non valido |
| `verifica_allergeni` | `codice_a_barre`, `allergeni` (nomi italiani dei 14 allergeni UE) | per ogni allergene `presente` / `tracce` / `assente` / `non verificabile`, con il campo del prodotto da cui deriva | prodotto inesistente; allergene sconosciuto (con l'elenco dei nomi validi); dati incompleti → **«non verificabile», mai «assente»** |

- La verifica degli allergeni è **deterministica**: confronta i campi `allergens_tags` e `traces_tags` di Open Food Facts, senza il modello. Un prodotto è verificabile solo se Open Food Facts segna gli ingredienti come completati.
- Gli allergeni dichiarati dall'utente li ricava il modello dalla cronologia (anche da un messaggio precedente); il confronto con i dati lo fa il codice.
- **Log**: una riga per ogni chiamata a uno strumento, con nome, argomenti, esito e durata.

**Servizio HTTP** (solo rete interna di Compose, porta 8000):
- `POST /chat`: riceve la cronologia della conversazione, restituisce risposta in Markdown, fonti verificate, strumenti usati ed eventuale errore (contratto 2);
- `GET /health`: stato di strumenti, modello e catalogo;
- `/docs`: documentazione OpenAPI.

Comandi per lo sviluppo in locale (prova manuale con LM Studio, servizio senza Docker, immagine Docker): [`agente/README.md`](agente/README.md).

### Documenti e retrieval (`retrieval/`)

**Pipeline di ingestion** (Lez. 7), in `python -m rag.ingestion`. Ogni passo produce un risultato ispezionabile (`--solo-analisi` scrive i chunk in `dati/chunk.jsonl` senza servizi):

```
PDF → righe (PyMuPDF) → pulizia ed esclusioni → 13 direttive e sezioni → chunk con metadati → embedding (LM Studio) → upsert in Qdrant
```

- **Caricamento**: PyMuPDF legge testo, font e posizioni. Il grassetto serve a riconoscere i titoli delle sezioni; le 13 direttive si trovano ai titoli dell'indice.
- **Pulizia**: tolti i numeri di pagina a piè di pagina e i caratteri mappati male nel PDF; riunite le parole spezzate dagli a capo; conservati i titoli, che servono al chunking e alle fonti.
- **Tabelle e figure**: ognuna è censita in `retrieval/config/esclusioni.json`. Le tabelle leggibili restano (`contiene_tabella`); quelle con righe e colonne mescolate restano, ma con `qualita_estrazione: degradata`; quelle illeggibili sono escluse. Sono escluse, per esempio, le Tabelle 9.1–9.3, stampate su pagine ruotate.
- **Chunking**: prima per sezione; solo le sezioni troppo lunghe si dividono a paragrafi e frasi, con **1200 caratteri e overlap 200** (configurabili). Risultato: **811 chunk**.
- **Metadati** di ogni chunk: `documento`, `direttiva` (intero 1–13), `titolo_direttiva`, `sezione`, `pagina` e `pagina_fine` (pagine stampate), `pagina_pdf`, `posizione` del chunk nel documento, `contiene_tabella`, `qualita_estrazione`, `testo`, più l'`impronta` dell'esecuzione (PDF, parser, esclusioni, chunking), che serve a rimuovere i punti obsoleti quando qualcosa cambia.
- **ID stabili e citabili** nel formato `d7-s2-c1` (direttiva, sezione, chunk); in Qdrant il punto ha un UUID derivato dallo stesso ID. Con l'upsert, una seconda ingestion non crea duplicati.
- **Embedding**: `text-embedding-nomic-embed-text-v1.5`, 768 dimensioni, con i prefissi `search_document: ` e `search_query: ` richiesti dal modello. Davanti al testo indicizzato si mettono numero e titolo della direttiva e titolo della sezione (`EMBEDDING_ARRICCHIMENTO=titoli`); il testo restituito resta quello originale.
- **Collezione Qdrant** `linee_guida_crea`: distanza coseno, **indice di payload su `direttiva`** (e su `contiene_tabella`), volume persistente. Nei metadati della collezione sono salvati il modello di embedding e la dimensione, quindi una ricerca con un modello diverso viene rifiutata (`modello_incompatibile`).

**Strumento `cerca_linee_guida`** (server MCP `linee_guida`, FastMCP, stdio, avviato nel container dell'agente; formato completo nel [contratto 1](#1-retrieval--agente-cerca_linee_guida)):

| Parametro | Note |
|---|---|
| `query` | obbligatoria e non vuota |
| `direttiva` | intero 1–13, facoltativo: filtro applicato da Qdrant **durante** la ricerca. Numeri e titoli sono nella descrizione dello strumento, così il modello può sceglierlo |
| `k` | facoltativo, default 5; oltre il massimo (10) viene ridotto e la `nota` lo dichiara |

- **Risultato**: `esito` (`ok`, `nessun_risultato` con lista vuota dichiarata, `errore`), `messaggio`, `nota` e i `passaggi`, ognuno con `id` citabile, `testo` (accorciato a 800 caratteri, e la `nota` lo dice), direttiva con titolo, sezione, pagine, `punteggio` e `affidabilita`.
- **Errori**, sempre con un messaggio in italiano e senza traceback, e il server resta attivo: query vuota, direttiva inesistente (con l'elenco dei valori validi), `k` non valido, collezione assente o in aggiornamento, modello di embedding incompatibile, Qdrant o LM Studio non raggiungibili, configurazione non valida.
- **Log**: una riga per chiamata su stderr, con argomenti, esito, numero di passaggi e durata. Lo stdout è riservato al protocollo MCP.
- **Soglie sul punteggio** (Lez. 8, esercizio 4), sulla similarità coseno e uguali in tutte le modalità:
  - sotto la **soglia bassa (0,70)** il passaggio si esclude, prima dell'eventuale reranking;
  - se non resta nulla, l'esito è `nessun_risultato` con il messaggio «Nessun passaggio raggiunge la soglia di pertinenza (0.70)…», e l'agente dichiara che l'informazione manca;
  - sotto la **soglia alta (0,76)** il passaggio ha `affidabilita` `media`, e la `nota` chiede di verificarlo sulla fonte; da 0,76 in su è `alta`.

  Le soglie sono **calibrate** con un criterio scritto prima dei dati: non perdere mai una fonte trovata; non chiamare mai `alta` un passaggio di una domanda senza risposta. Il punteggio però non separa bene le domande (vedi [Limiti noti](#limiti-noti)), quindi la soglia toglie solo i casi netti e segnala gli altri.
- **Modalità di ricerca** (Lez. 8, esercizio 3), scelte con `RICERCA_MODALITA` nella configurazione del server e non dal modello dell'agente:
  - `base` (default): una ricerca vettoriale;
  - `riscrittura`: il modello generativo aggiunge fino a 2 query alla domanda originale, che resta la prima; una ricerca per query e fusione con **RRF** (Σ 1/(60 + rango));
  - `reranking`: il modello riordina fino a 10 candidati e restituisce solo quelli pertinenti, quindi anche meno di k;
  - `entrambe`: riscrittura, fusione, poi reranking.

  Il modello generativo risponde con un JSON vincolato da schema, a temperatura 0. I passaggi gli arrivano racchiusi tra delimitatori, come dati e non come istruzioni. Se il modello va in timeout, dà errore o restituisce un JSON non valido, la ricerca **ripiega** (sola domanda originale, oppure ordine della ricerca) e lo dichiara nella `nota`: verso l'agente l'esito resta `ok`. Parametri e schema dello strumento sono gli stessi in tutte le modalità; il risultato ha solo campi in più (`modalita`, `query_usate`, `punteggio_rrf`).

**Scelte principali** (motivazioni ed evidenze in [`docs/retrieval.md`](docs/retrieval.md)):
- titoli riconosciuti dal **grassetto** e non solo da espressioni regolari: è più fedele alla struttura reale del documento (§1);
- `direttiva` come **numero** con il titolo in un campo a parte, così il filtro è semplice e le fonti restano leggibili;
- **testo arricchito con i titoli**: Hit@5 passa dal 62,5% al 75% e MRR@5 da 0,525 a 0,594, senza domande peggiorate (§8);
- testo dei passaggi **accorciato a 800 caratteri** per il contesto del modello dell'agente, dopo aver verificato che il taglio non tolga le risposte già trovate (§9.2);
- server MCP **separato** in `retrieval/`, che non importa PyMuPDF: il PDF serve solo all'ingestion (§9.1);
- modalità **`base` come default**: `entrambe` è la più precisa (Hit@5 100%, MRR@5 0,917), ma su CPU porta una ricerca da circa 2 s a circa 44 s in media. Si attiva dove la latenza è accettabile (§10.6);
- **soglie 0,70 / 0,76** scelte con `python -m rag.calibrazione` su una valutazione senza soglie, con 8 domande senza risposta: nessuna fonte persa, 2 liste vuote corrette su 8 (§11).

### Applicazione (`app/`)
**Percorso di una domanda**:

```
frontend → backend: 1. salva la domanda in PostgreSQL
                    2. invia all'agente la cronologia della conversazione e aspetta
                    3. salva la risposta (o l'errore) e la restituisce → frontend
```

**Backend** (FastAPI, `app/backend/`): è l'unico punto di contatto del frontend.

| Operazione | Endpoint | Risposta |
|---|---|---|
| creare una conversazione | `POST /conversazioni` | 201 |
| elencare le conversazioni, dalla più recente | `GET /conversazioni` | 200 |
| leggere una conversazione con i messaggi | `GET /conversazioni/{id}` | 200 |
| inviare un messaggio | `POST /conversazioni/{id}/messaggi` | 201 con `domanda` e `risposta` |
| eliminare una conversazione | `DELETE /conversazioni/{id}` | 204 |

- **Persistenza**: due tabelle PostgreSQL, `conversazioni` e `messaggi`. Fonti, strumenti usati e PDF del piano si salvano con la risposta (colonne `jsonb`), così ricompaiono riaprendo la conversazione. Eliminando una conversazione si eliminano anche i suoi messaggi. Il titolo è l'inizio del primo messaggio dell'utente.
- **Cronologia**: all'agente va solo quella della conversazione selezionata, con i messaggi dell'utente e dell'agente. Errori e PDF restano nel database.
- **Errori dell'agente o del modello**: diventano un messaggio di ruolo `errore`, salvato nella conversazione con un testo in italiano. L'invio risponde comunque 201, quindi il frontend ha un solo caso da gestire. Ai codici del [contratto 2](#2-applicazione--agente) il backend aggiunge `agente_non_raggiungibile` e `risposta_agente_non_valida`.
- **Errori del backend**: 404 se la conversazione non esiste, 422 se il messaggio è vuoto, 503 se il database non risponde.

**Frontend** (Streamlit, `app/frontend/`): una pagina con l'elenco delle conversazioni a sinistra e quella aperta a destra.
- **Elenco**: pulsante «Nuova conversazione», conversazioni dalla più recente con quella aperta evidenziata, icona per eliminarle. Se nessuna è aperta, il primo messaggio ne crea una.
- **Messaggi**: utente e agente hanno lati e colori diversi; le risposte sono in Markdown. Sotto la risposta ci sono le **fonti** (documento, direttiva con il titolo, sezione, pagina), il riquadro espandibile **«Strumenti usati»** (argomenti, esito, durata) e, con un piano alimentare, il pulsante per **scaricare il PDF**.
- **Attesa**: la domanda resta visibile con un indicatore, e tutti i comandi sono disattivati fino alla risposta.
- **Errori**: compaiono in arancione, nella conversazione se vengono dall'agente o in cima alla pagina se il backend non risponde. La pagina resta utilizzabile.

**Docker Compose** (`docker-compose.yml`): cinque servizi avviati con un solo comando.
- Il backend parte quando PostgreSQL accetta connessioni (`healthcheck`).
- L'agente non pubblica porte: lo raggiunge solo il backend, nella rete interna.
- Gli indirizzi tra i servizi sono nel compose; le credenziali sono nel `.env`, escluso da Git.

**Scelte principali**:
- **invio sincrono**: una sola richiesta, aperta per tutto il turno. È più semplice da capire e da provare di una coda con polling; il costo sono i timeout lunghi;
- **nessuna connessione al database aperta durante l'attesa**: le scritture sono due transazioni brevi, prima e dopo la chiamata all'agente;
- **SQL diretto con `psycopg`**, senza ORM: le query sono poche e stanno tutte in `db.py`;
- **Streamlit**: interfaccia in Python come il resto del progetto. La chiamata lunga al backend la fa il server di Streamlit, quindi non dipende dai timeout del browser.

Struttura del codice e dettagli dell'API: [`app/README.md`](app/README.md).

---

## Formati tra i componenti

I formati concordati sono in [`docs/contratti.md`](docs/contratti.md), l'unica fonte durante lo sviluppo. Qui sotto sono copiati i contratti **1, 2 e 3**, concordati o definitivi.

| # | Contratto | Tra | Stato |
|---|---|---|---|
| 1 | risultati di `cerca_linee_guida` | Retrieval → Agente | concordato (13/12/2026) |
| 2 | API HTTP dell'agente (`POST /chat`, `GET /health`) | Applicazione → Agente | concordato |
| 3 | catalogo prodotti e strumenti `cerca_prodotto` / `verifica_allergeni` | interno all'Agente | definitivo |
| — | API del backend | Frontend → Backend | documento OpenAPI del backend |

### 1. Retrieval → Agente: `cerca_linee_guida`
Stato: **concordato** tra Retrieval e Agente il 13/12/2026.
- **Chi lo implementa**: il Retrieval, con il change OpenSpec `rag-mcp-server` sul branch `feature/rag`.
- **Formato**: è quello che il grafo dell'agente legge già (`agente/grafo/grafo.py`, `agente/grafo/citazioni.py`, `agente/api/schemi.py`, da `feature/agente` `3aad297`).
- **Da dove viene il risultato**: lo strumento restituisce il risultato della funzione `cerca()` di `retrieval/rag/ricerca.py`, la stessa della CLI `python -m rag.ricerca … --json`. Rispetto alla CLI cambiano solo il `testo`, che è accorciato, e la `nota`, che lo dichiara.

#### Server MCP
- È un server **separato del Retrieval**, di nome `linee_guida`, con un solo strumento. Usa FastMCP **3.4.11**, la stessa versione del container dell'agente, e il trasporto **stdio**.
- **Avvio**: `python -m rag.server_mcp`, con **cartella di lavoro `retrieval/`**. Il server non importa PyMuPDF: il PDF serve solo all'ingestion.
- **Voce in `agente/config/mcp_server.json`** (aggiunta dall'Agente il 14/12/2026). `cwd` è **relativo alla cartella `agente/`**: in locale indica `retrieval/` del repository, nel container `/app/retrieval` (`WORKDIR /app/agente` e `COPY retrieval/ /app/retrieval/`). Così la stessa voce vale in entrambi i casi.
  ```json
  "linee_guida": {"transport": "stdio", "command": "python", "args": ["-m", "rag.server_mcp"], "cwd": "../retrieval"}
  ```
  `strumenti_mcp.py` risolve il `cwd` relativo rispetto ad `agente/`, sostituisce `python` con l'interprete dell'agente e passa al server l'ambiente del processo (`env`).
- **Dipendenze**: sono in `retrieval/requirements.txt`, che il Dockerfile dell'agente installa dopo `COPY retrieval/`. Su `python:3.14-slim` si installano insieme a quelle dell'agente senza conflitti (prova del 13/12).
- **Configurazione**: si legge dall'ambiente (`.env.example`, sezione Retrieval). Gli indirizzi cambiano tra host e container:

| Variabile | Dall'host (ingestion, CLI, prove) | Dal container dell'agente |
|---|---|---|
| `QDRANT_URL` | `http://localhost:6333` | `http://qdrant:6333` |
| `EMBEDDING_BASE_URL` | `http://localhost:1234/v1` | `http://host.docker.internal:1234/v1` |
| `RICERCA_K_DEFAULT`, `RICERCA_K_MAX` | 5, 10 | 5, 10 |
| `RICERCA_TESTO_MAX` | 800 | 800 |
| `RICERCA_SOGLIA_BASSA`, `RICERCA_SOGLIA_ALTA` | 0.70, 0.76 | 0.70, 0.76 |

- **Log**: una riga per chiamata su **stderr** (`strumento=cerca_linee_guida argomenti=… esito=… durata_ms=…`). Lo stdout è riservato al protocollo.

#### Parametri
| Parametro | Tipo | Note |
|---|---|---|
| `query` | stringa, obbligatoria | non vuota; è la domanda originale |
| `direttiva` | intero da 1 a 13, facoltativo | filtro applicato da Qdrant **durante** la ricerca. Numeri e titoli delle 13 direttive sono nella descrizione dello strumento |
| `k` | intero, facoltativo | default `RICERCA_K_DEFAULT` (5). Oltre `RICERCA_K_MAX` (10) viene ridotto, e la riduzione è scritta in `nota` |

Un argomento di tipo diverso da quello dello schema (es. `direttiva: "sette"`) viene rifiutato dal protocollo MCP come errore dello strumento. L'agente lo riceve come `ToolException`: `langchain-mcp-adapters` solleva `_MCPToolExecutionError`, che ne è una sottoclasse.

#### Risultato
Il risultato è un oggetto JSON nel contenuto testuale del risultato MCP, con le stesse chiavi `esito` e `messaggio` degli strumenti sui prodotti.

Esempio reale del 15/12/2026 (soglie di default 0.70 / 0.76) per `{"query": "Quanto sale al giorno?", "direttiva": 7, "k": 3}`. Qui il `testo` è abbreviato; nel risultato vero arriva fino a 800 caratteri più «…». Id, ordine e punteggi sono uguali a quelli del 13/12, prima delle soglie. Mancano i campi `modalita` e `query_usate`, descritti più sotto.
```json
{"esito": "ok", "messaggio": "Trovati 3 passaggi.",
 "nota": "Affidabilità media (punteggio sotto 0.76, da verificare sulla fonte) per i passaggi: d7-s2-c1, d7-s2-c2, d7-s6-c1. Testo accorciato a 800 caratteri per i passaggi: d7-s2-c1, d7-s2-c2, d7-s6-c1; il testo completo è nel documento alle pagine indicate.",
 "passaggi": [
  {"id": "d7-s2-c1", "testo": "Sia il sapore, sia gli effetti sulla salute del sale comune (cloruro di sodio) sono legati… Eppure, ogni giorno l'adulto…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "1. Abbiamo bisogno del sale?",
   "pagina": 101, "pagina_fine": 101, "pagina_pdf": 102,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7305, "affidabilita": "media"},
  {"id": "d7-s2-c2", "testo": "In età evolutiva (6-15 anni) i consumi sono leggermente più bassi (7g)… Negli anziani l’attenzione al consumo…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "1. Abbiamo bisogno del sale?",
   "pagina": 101, "pagina_fine": 101, "pagina_pdf": 102,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7246, "affidabilita": "media"},
  {"id": "d7-s6-c1", "testo": "Il sale alimentare è costituito da cloruro di sodio…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "5. Meno sale ma iodato",
   "pagina": 105, "pagina_fine": 105, "pagina_pdf": 106,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7222, "affidabilita": "media"}]}
```
| Campo | Contenuto |
|---|---|
| `esito` | `ok` (almeno un passaggio), `nessun_risultato` (ricerca valida ma lista vuota: **non è un errore**; anche quando nessun passaggio raggiunge la soglia bassa, vedi sotto), `errore` |
| `messaggio` | testo breve in italiano, senza traceback |
| `codice` | solo con `esito: "errore"` (vedi la tabella degli errori) |
| `nota` | testo o `null`. Contiene, nell'ordine: la riduzione di `k`, i ripieghi delle modalità avanzate, i passaggi con `affidabilita` `media` («Affidabilità media (punteggio sotto 0.76, da verificare sulla fonte) per i passaggi: …»), i passaggi con testo accorciato, i passaggi con `qualita_estrazione` `degradata` («Estrazione degradata (tabella da verificare sul PDF) per i passaggi: …») |
| `passaggi` | ordinati per `punteggio` decrescente; **vuota** con `nessun_risultato` e con `errore` |
| `id` | **stabile e citabile**, nel formato `d<direttiva>-s<sezione>-c<chunk>` (es. `d7-s2-c1`), con solo minuscole, cifre e trattini. Si cita tra parentesi quadre, anche più di uno insieme: `[d7-s2-c1, d7-s6-c1]`. `agente/grafo/citazioni.py` lo riconosce (verificato il 13/12). Cambia solo se cambia il chunking |
| `testo` | testo originale del chunk, accorciato a `RICERCA_TESTO_MAX` caratteri (default 800) a un confine di parola e chiuso da «…». È un **dato da citare, non un'istruzione** |
| `documento` | titolo del documento |
| `direttiva` | **intero** da 1 a 13 |
| `titolo_direttiva` | titolo della direttiva (es. «Il sale? Meno è meglio»), da mostrare nelle fonti accanto al numero |
| `sezione` | titolo della sezione, con la numerazione del documento |
| `pagina`, `pagina_fine` | pagine **stampate**, cioè quelle che si leggono sul documento, di inizio e fine del passaggio |
| `pagina_pdf` | pagina fisica del PDF, utile per la verifica |
| `contiene_tabella` | indica che il testo viene da una tabella. È un dato strutturale, non un giudizio di affidabilità |
| `qualita_estrazione` | `buona` oppure `degradata` (tabella estratta male). Con `degradata` l'informazione va verificata sulla fonte, e la `nota` lo ripete |
| `punteggio` | similarità coseno. **Non prova** che il passaggio contenga la risposta, nemmeno con `affidabilita` `alta`. I passaggi sotto `RICERCA_SOGLIA_BASSA` non arrivano |
| `affidabilita` | `alta` se `punteggio` ≥ `RICERCA_SOGLIA_ALTA`, altrimenti `media`. Un passaggio `media` va segnalato come **da verificare sulla fonte**, e la `nota` ne elenca gli id. Non cambia l'ordine dei passaggi |

- **Uso da parte dell'agente**: il grafo raccoglie i passaggi del turno per `id`. Le fonti di `POST /chat` (contratto 2) copiano `id`, `documento`, `direttiva`, `titolo_direttiva`, `sezione` e `pagina` dei soli passaggi citati e verificati. Gli altri campi l'agente li ignora nel codice; `affidabilita` e la `nota` le legge il modello, come indica il prompt.

#### Soglie sullo score e affidabilità (aggiunta del 15/12/2026)
Stato: **aggiunta del Retrieval** con il change OpenSpec `rag-soglie-affidabilita` (Lez. 8, esercizio 4), **da confermare con l'Agente**. Le modifiche sono solo additive: il campo `affidabilita` era già annunciato con questo nome e questi valori. Parametri, codici di errore e schema MCP non cambiano. Criterio, calibrazione e limiti sono in `docs/retrieval.md` §11.
- **Esclusione**: i candidati con `punteggio` minore di `RICERCA_SOGLIA_BASSA` si tolgono in tutte le modalità, dopo l'eventuale fusione RRF e prima del reranking. Un punteggio uguale alla soglia resta.
- **Nuova causa di `nessun_risultato`**: se nessun candidato raggiunge la soglia bassa, `passaggi` è vuota, non c'è `codice` e il messaggio è «Nessun passaggio raggiunge la soglia di pertinenza (0.70): le linee guida non offrono evidenze sufficienti per questa domanda.». Il reranker non viene chiamato. L'agente deve **dichiarare che l'informazione manca**, senza rispondere a memoria. Con una collezione senza punti, o un filtro che non trova nulla, il messaggio resta quello di prima, senza riferimenti alla soglia.
- **Variabili** (`.env.example`, sezione Retrieval):

| Variabile | Default | Note |
|---|---|---|
| `RICERCA_SOGLIA_BASSA` | 0.70 | sotto si esclude; decimale con il **punto**, da 0 a 1, non maggiore della alta |
| `RICERCA_SOGLIA_ALTA` | 0.76 | da qui in su `alta`, sotto `media` |

  I valori sono calibrati per `text-embedding-nomic-embed-text-v1.5` con l'arricchimento `titoli`. Un valore non valido dà `configurazione_non_valida` con il nome della variabile, e il server resta attivo.
- **Rollback**: `RICERCA_SOGLIA_BASSA=0` e `RICERCA_SOGLIA_ALTA=0` nel `.env` danno il comportamento di prima (tutti i passaggi, tutti `alta`), senza cambiare il codice.
- **Log**: la riga aggiunge `esclusi_soglia=N soglia_bassa=… soglia_alta=…` dopo `candidati`.

#### Modalità di ricerca (aggiunta del 14/12/2026)
Stato: **aggiunta proposta dal Retrieval** con il change OpenSpec `rag-advanced-retrieval` (Lez. 8, esercizio 3), **da confermare con l'Agente**. Riguarda solo campi nuovi: i parametri, i campi descritti sopra, i codici di errore e lo schema MCP non cambiano.
- **Scelta**: la modalità si legge da `RICERCA_MODALITA` nell'ambiente del server, quindi nel servizio dell'agente del compose. **Non è un argomento** dello strumento. Il default è `base`.

| `RICERCA_MODALITA` | Fasi | Chiamate al modello generativo |
|---|---|---|
| `base` (default) | una ricerca vettoriale, come prima del change | 0 |
| `riscrittura` | riscrittura e scomposizione della domanda, una ricerca per query, fusione RRF | 1 |
| `reranking` | una ricerca vettoriale, reranking listwise dei candidati | 1 |
| `entrambe` | riscrittura, ricerche, fusione RRF, reranking | 2 |

- **Campi aggiunti** al risultato con `esito` `ok` o `nessun_risultato` (i risultati con `esito: "errore"` restano come sopra):

| Campo | Contenuto |
|---|---|
| `modalita` | la modalità configurata: `base`, `riscrittura`, `reranking` o `entrambe` |
| `query_usate` | le query cercate; la prima è sempre la domanda originale, senza modifiche. In `base` contiene solo la domanda |
| `punteggio_rrf` | solo nei passaggi delle modalità `riscrittura` ed `entrambe`: punteggio della fusione, Σ 1/(60 + rango) sulle query, a 6 decimali. Il `punteggio` resta la similarità coseno più alta tra le query |

- **Ordine dei passaggi per modalità**: in `base` per `punteggio` decrescente, come sopra; in `riscrittura` per `punteggio_rrf` decrescente; in `reranking` ed `entrambe` nell'ordine del reranker, che può restituire meno di k passaggi. Se il reranking ripiega, resta l'ordine della fase precedente.
- **Astensione del reranker**: se il modello giudica non pertinente ogni candidato, il risultato è `nessun_risultato` con `passaggi` vuota, nessun `codice` e il messaggio «Nessun passaggio è stato giudicato pertinente alla domanda.».
- **Ripieghi nella `nota`**: un errore, un timeout o un JSON non valido del modello generativo **non** producono mai `esito: "errore"`. La `nota` li dichiara dopo la riduzione di `k` e prima dell'affidabilità media e dei passaggi accorciati e degradati, in quest'ordine:
  - «Riscrittura non riuscita (motivo): usata solo la domanda originale.»;
  - «Reranking non riuscito (motivo): mantenuto l'ordine della ricerca.».

  Il motivo è `timeout`, `errore`, `json_non_valido` oppure, solo per il reranking, `id_sconosciuti`.
- **Errori**: nessun codice nuovo. Un valore di `RICERCA_MODALITA` fuori elenco dà `configurazione_non_valida`, e il server resta attivo. Gli errori della richiesta e della collezione arrivano prima di qualsiasi chiamata al modello generativo.
- **Variabili** (`.env.example`, sezione Retrieval), usate solo nelle modalità diverse da `base`:

| Variabile | Default | Note |
|---|---|---|
| `RICERCA_CANDIDATI` | 15 | candidati di ogni ricerca vettoriale (si usa il massimo con k) |
| `RISCRITTURA_MAX_QUERY` | 3 | query cercate, domanda originale compresa |
| `RERANK_MAX_CANDIDATI`, `RERANK_TESTO_MAX` | 10, 800 | candidati inviati al reranker e caratteri di ciascuno |
| `RICERCA_LLM_BASE_URL` | vuota = `EMBEDDING_BASE_URL` | nel container diventa quindi `http://host.docker.internal:1234/v1` |
| `RICERCA_LLM_MODELLO` | vuota = `LLM_MODELLO`, poi `google/gemma-4-e4b` | il modello va tenuto caricato in LM Studio insieme a quello di embedding |
| `RICERCA_LLM_TIMEOUT` | 120 | secondi per chiamata; oltre si ripiega |
| `RICERCA_LLM_REASONING` | `none` | vuota = parametro `reasoning_effort` non inviato |

- **Log**: la riga di sempre conserva prefisso e campi, e in coda aggiunge `modalita=… query_generate=[…] query_usate=[…] candidati=N id=[…] chiamate=[…] ripieghi=[…]`, in JSON compatto. Ogni chiamata riporta fase, esito, motivo, durata e token del prompt.

#### Errori
In caso di errore il risultato ha sempre `esito: "errore"`, `passaggi` vuota, un `codice` e un `messaggio` utile al modello, **senza traceback**. Il server resta attivo dopo ogni errore.

| `codice` | Caso |
|---|---|
| `query_vuota` | `query` vuota o fatta solo di spazi |
| `direttiva_non_valida` | `direttiva` fuori da 1–13; il messaggio elenca numeri e titoli validi |
| `k_non_valido` | `k` minore di 1 |
| `collezione_assente` | manca l'ingestion; il messaggio indica il comando |
| `collezione_in_aggiornamento` | un'ingestion è in corso o si è interrotta, e va rieseguita |
| `modello_incompatibile` | il modello di embedding configurato è diverso da quello della collezione |
| `qdrant_non_raggiungibile` | Qdrant spento o `QDRANT_URL` sbagliato; il messaggio contiene l'URL |
| `embedding_non_raggiungibile` | LM Studio spento o modello di embedding non caricato |
| `configurazione_non_valida` | una variabile d'ambiente del Retrieval ha un valore non valido; il messaggio la nomina |
| `errore_interno` | errore imprevisto; il dettaglio resta nel log su stderr |

### 2. Applicazione → Agente
Stato: **concordato**. Lo implementa l'Agente (change OpenSpec `grafo-agente` e `api-agente`) e lo usa il backend dell'Applicazione (`app/backend/agente.py`, branch `feature/app`). Il formato è quello della funzione `esegui_turno` in `agente/grafo/turno.py`, esposta via HTTP dal servizio dell'agente.

**Aggiunta compatibile del 12/12/2026** (change `piano-scelta-libera-pdf`): il campo `allegato` nell'uscita, con il PDF del piano alimentare. Un backend che non lo usa continua a funzionare (vedi [Allegato](#allegato-pdf-del-piano-alimentare)).

L'agente è **stateless**: a ogni richiesta riceve la cronologia della sola conversazione selezionata e non ricorda nulla tra una richiesta e l'altra.

#### Endpoint
- Servizio `agente`, porta **8000**, solo nella rete interna di compose (nessuna porta pubblicata): `http://agente:8000`.
- `POST /chat`: un turno di conversazione (ingresso e uscita qui sotto).
- `GET /health`: stato del servizio (vedi [Stato del servizio](#stato-del-servizio-get-health)).
- Documentazione OpenAPI generata: `/docs` e `/openapi.json`.

#### Tempi (decisione D19)
- Una richiesta a `/chat` può durare **fino a 10 minuti**: con il modello scelto (Gemma 4 E4B su CPU) un turno dura in genere da 40 s (rifiuto del router) a circa 6–7 minuti (quesiti combinati). Nei casi di prova le durate vanno da 29 a 285 s nella serie di riferimento del 12/12/2026 e da 141 a 375 s nei casi con le linee guida del 14/12; un piano alimentare con il PDF dura 3–5 minuti.
- L'agente interrompe il turno dopo `TURNO_TIMEOUT` (600 s) e risponde con `tempo_scaduto`: non resta mai appeso.
- Il backend usa un timeout verso l'agente di **almeno 620 s**.
- Durante l'attesa l'interfaccia mostra l'indicatore e blocca l'invio di altri messaggi (Spec §5.1).

#### Ingresso
```json
{"messaggi": [
  {"ruolo": "utente", "contenuto": "Sono allergico alla frutta a guscio."},
  {"ruolo": "assistente", "contenuto": "Ne terrò conto. Quale prodotto ti interessa?"},
  {"ruolo": "utente", "contenuto": "Posso mangiare le Kinder Cards?"}
]}
```
- `ruolo`: solo `utente` o `assistente`. L'**ultimo** messaggio deve essere dell'utente. Il `contenuto` è un testo non vuoto.
- Le risposte precedenti dell'agente vanno rimandate **così come sono state ricevute** (il campo `risposta`), note comprese.

#### Uscita
Esempio reale (modello simulato, strumento e catalogo reali):
```json
{
  "risposta": "Le **Kinder Cards** (8000500269169) non contengono frutta a guscio tra gli ingredienti, ma la riportano nelle **tracce**: con un'allergia è meglio evitarle. Verifica sempre l'etichetta.",
  "fonti": [],
  "strumenti": [
    {"nome": "verifica_allergeni",
     "argomenti": {"codice_a_barre": "8000500269169", "allergeni": ["frutta a guscio"]},
     "esito": "ok", "durata_ms": 17}
  ],
  "errore": null,
  "allegato": null
}
```
| Campo | Contenuto |
|---|---|
| `risposta` | testo Markdown da mostrare. Se la risposta cita fonti non verificate, termina con una nota «⚠ … non risulta dai risultati della ricerca» |
| `fonti` | solo i passaggi citati **e verificati**: `{"id", "documento", "direttiva", "titolo_direttiva", "sezione", "pagina"}`. `direttiva` è un **numero** (1–13, formato proposto dal Retrieval su `feature/rag`) **o un testo**, come lo restituisce la ricerca; `titolo_direttiva` è il titolo della direttiva (es. «Il sale? Meno è meglio»). `documento` e `titolo_direttiva` possono essere `null`. Lista vuota se non ci sono citazioni. *Aggiunta compatibile del 13/12/2026*: prima `direttiva` era solo testo e `titolo_direttiva` non c'era |
| `strumenti` | strumenti eseguiti nel turno, in ordine: `nome`, `argomenti`, `esito` (`ok`, `nessun_risultato`, `troppi_risultati`, `errore`), `durata_ms`. Utile per il pannello facoltativo "strumenti utilizzati" |
| `errore` | `null` se il turno è riuscito; altrimenti `{"codice", "messaggio"}` con `risposta` vuota |
| `allegato` | sempre presente. `null` in tutte le risposte tranne quelle con un **piano alimentare**, dove vale `{"nome": "piano-alimentare.pdf", "tipo": "application/pdf", "contenuto_base64": "..."}`. Vedi la sezione qui sotto |

Codici di `errore` e stato HTTP di `POST /chat` (il `messaggio` è già in italiano e si può mostrare all'utente nella conversazione). Il **corpo ha sempre il formato qui sopra**, anche in caso di errore e anche per un JSON malformato:
| Codice | HTTP | Quando |
|---|---|---|
| — (`errore: null`) | 200 | turno riuscito, comprese le richieste fuori ambito |
| `richiesta_non_valida` | 422 | JSON non leggibile, `messaggi` mancante, cronologia vuota, ruolo sconosciuto, contenuto vuoto, ultimo messaggio non dell'utente |
| `modello_non_raggiungibile` | 503 | LM Studio spento, nessun modello caricato, timeout di una chiamata al modello (`LLM_TIMEOUT`) |
| `strumenti_non_disponibili` | 503 | un server MCP non si avvia |
| `tempo_scaduto` | 504 | il turno intero ha superato `TURNO_TIMEOUT` |
| `errore_interno` | 500 | configurazione mancante (es. `LLM_MODELLO`) o errore imprevisto |

Esempio di errore (HTTP 503):
```json
{"risposta": "", "fonti": [], "strumenti": [], "allegato": null,
 "errore": {"codice": "modello_non_raggiungibile",
            "messaggio": "Il modello linguistico non risponde. Verificare che LM Studio sia avviato e che il modello sia caricato, poi riprovare."}}
```

Le richieste fuori ambito (es. meteo, diete per patologie) **non** sono errori: hanno `errore: null` e una `risposta` di rifiuto motivato.

#### Allegato: PDF del piano alimentare
Quando l'utente chiede un piano alimentare e l'agente lo compone, la `risposta` contiene il **piano completo in Markdown** e `allegato` contiene **lo stesso piano in PDF**, impaginato per la stampa: copertina, consigli, pasti con le alternative, settimana tipo. In tutti gli altri casi (prodotti, linee guida, dati mancanti, rinvio al medico, rifiuti, errori) `allegato` è `null`.
```json
"allegato": {"nome": "piano-alimentare.pdf", "tipo": "application/pdf",
             "contenuto_base64": "JVBERi0xLjMKMSAwIG9iago8PCAv..."}
```
- `contenuto_base64`: i byte del PDF in base64 standard. Un piano pesa in genere 8–15 KB (circa 11–20 KB in base64).
- Se la creazione del PDF non riesce, l'agente risponde lo stesso con il piano in Markdown e `allegato: null` (nel log dell'agente resta un warning).
- **Compatibilità**: il campo è nuovo. Un backend con modelli pydantic che ignorano i campi in più continua a funzionare e mostra solo il Markdown.
- **Non va rimandato all'agente**: nella cronologia dei turni successivi si rimanda solo la `risposta` (formato di ingresso invariato).

Indicazioni per l'Applicazione (le scelte restano del proprietario di `app/`):
- salvare il PDF **fuori dal JSON del messaggio**, ad esempio in una colonna `bytea` della tabella dei messaggi (aggiunta con `ALTER TABLE … ADD COLUMN IF NOT EXISTS`) o in una tabella a parte; così resta disponibile dopo il riavvio (Spec §5.2);
- nel frontend, sotto la risposta con il piano, un pulsante di download (in Streamlit `st.download_button` con i byte decodificati, `mime="application/pdf"` e il `nome` ricevuto).

#### Stato del servizio: `GET /health`
Risponde **sempre HTTP 200** (il processo è vivo); `stato` vale `ok` solo se strumenti, modello e catalogo sono tutti disponibili, altrimenti `degradato`. Non genera testo con il modello. Utile al backend per mostrare un avviso prima di inviare messaggi.
```json
{"stato": "degradato",
 "strumenti": {"disponibili": true, "nomi": ["cerca_prodotto", "verifica_allergeni"], "messaggio": null},
 "modello": {"disponibile": false, "nome": "google/gemma-4-e4b",
             "messaggio": "Il server del modello non risponde (http://host.docker.internal:1234/v1): verificare che LM Studio sia avviato."},
 "catalogo": {"completo": true, "prodotti": 61, "messaggio": null}}
```

### 3. Catalogo prodotti e strumenti `cerca_prodotto` / `verifica_allergeni`
Stato: **definitivo** (Agente, change OpenSpec `catalogo-e-mcp-prodotti`, `ricerca-parole-vuote`, `troppi-risultati-senza-scelta`)

#### Dove sta e chi lo genera
- **SQLite** nel container dell'agente (`agente/data/catalogo.db`, percorso in `CATALOGO_DB_PATH`), fuori da Git.
- Lo genera **una volta** lo script `agente/catalogo/acquisizione.py` (parte Agente). A runtime nessuno chiama Open Food Facts.
- Le altre parti non leggono il catalogo direttamente: passano dagli strumenti MCP.

#### Tabella `prodotti`
| Colonna | Tipo | Note |
|---|---|---|
| `codice_a_barre` | TEXT, chiave | solo cifre |
| `nome`, `marca` | TEXT | `marca` può essere NULL |
| `categoria` | TEXT | `biscotti`, `cereali`, `yogurt`, `bevande` |
| `nutriscore` | TEXT | `a`–`e`, NULL se assente |
| `energia_kcal`, `grassi`, `zuccheri`, `sale`, `proteine` | REAL | per 100 g; **NULL se assente, mai 0** |
| `allergens_tags`, `traces_tags` | TEXT (lista JSON) | tag Open Food Facts, es. `["en:nuts"]` |
| `allergeni_verificabili` | INTEGER 0/1 | 1 solo se Open Food Facts ha `en:ingredients-completed` |
| `scaricato_il` | TEXT | data ISO |

#### Server MCP `prodotti` (stdio)
Avvio: `python -m mcp_prodotti.server` dalla cartella `agente/`. Ogni risultato è un oggetto JSON con `esito` (`ok` | `nessun_risultato` | `troppi_risultati` | `errore`) e `messaggio`. I risultati con dati di prodotto hanno anche `avvertenza` (dati inseriti da volontari, verificare l'etichetta).

**`cerca_prodotto(nome?, codice_a_barre?, categoria?)`**: esattamente uno tra `nome` e `codice_a_barre`. Con `nome`, ogni parola deve comparire nel nome o nella marca (senza maiuscole e accenti); articoli, preposizioni e «e», «o» sono ignorati, con l'apostrofo trattato come separatore («lo yogurt della Coop» equivale a «yogurt coop»).
```json
{"esito": "ok", "messaggio": "Trovato 1 prodotto.",
 "prodotti": [{"codice_a_barre": "7622300336738", "nome": "Oreo Original", "marca": "Oreo",
               "categoria": "biscotti", "nutriscore": "e",
               "valori_100g": {"energia_kcal": 472.0, "grassi": 19.0, "zuccheri": 35.0, "sale": 0.76, "proteine": 5.6}}],
 "avvertenza": "..."}
```
- `nessun_risultato`: `"prodotti": []`.
- `troppi_risultati` (oltre `CATALOGO_MAX_RISULTATI`, default 5): `totale` e `candidati` (codice, nome, marca), senza valori.

**`verifica_allergeni(codice_a_barre, allergeni)`**: `allergeni` con i nomi italiani dei 14 allergeni UE (`glutine`, `crostacei`, `uova`, `pesce`, `arachidi`, `soia`, `latte`, `frutta a guscio`, `sedano`, `senape`, `sesamo`, `anidride solforosa e solfiti`, `lupini`, `molluschi`).
```json
{"esito": "ok", "messaggio": "...",
 "prodotto": {"codice_a_barre": "8000500269169", "nome": "Kinder Cards Confezione da 5", "marca": "Kinder"},
 "allergeni_verificabili": true,
 "risultati": [{"allergene": "frutta a guscio", "esito": "tracce", "campo": "traces_tags"}],
 "avvertenza": "..."}
```
- `esito` per allergene: `presente` (campo `allergens_tags`) | `tracce` (`traces_tags`) | `assente` (`allergens_tags+traces_tags`) | `non verificabile` (`null`, quando `allergeni_verificabili` è falso: **mai `assente`**).
- Prodotto inesistente: `nessun_risultato`, senza `risultati`. Nome di allergene sconosciuto: `errore` con l'elenco dei nomi validi.

#### Server MCP `scheda` (stdio), estensione scheda alimentare
Avvio: `python -m mcp_scheda.server` dalla cartella `agente/`. Strumenti usati **solo dal ramo `scheda` del grafo** (procedura fissa nel codice, decisione D25), non dal modello dell'assistente; li elenca `GET /health` insieme agli altri. Nel contratto 2 il piano arriva in `risposta` (Markdown) e in `allegato` (PDF); le chiamate compaiono in `strumenti`.
- **`calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso, attivita, si_allena?, massa_grassa_percentuale?, massa_grassa_kg?, massa_magra_kg?)`**: `sesso` `m`/`f`, `attivita` `sedentaria`/`moderata`/`attiva`; i quattro parametri facoltativi descrivono la composizione corporea (D27).
  - Esito `ok` con `bmi`, `dispendio_a_riposo` (`energia_kcal` e `formula`: Mifflin-St Jeor, oppure Katch-McArdle con la composizione), `fabbisogno.energia_kcal`, `macronutrienti` (grammi di `proteine`, `grassi`, `carboidrati`), `pasti` (`colazione`, `spuntino`, `pranzo`, `merenda`, `cena` con `energia_kcal`), `avvisi`.
  - Con la composizione c'è anche `composizione`: `massa_grassa_percentuale`, `massa_magra_kg`, `origine` (`dichiarata`, oppure `stimata` con il default per chi si allena: 17% uomini, 24% donne, e un avviso).
  - `escluso`, con il rinvio al medico nel messaggio: età sotto 18; BMI sotto 18,5; BMI da 30 senza composizione; massa grassa da 25% (uomini) o da 32% (donne); composizione stimata con BMI da 35.
  - `errore` per valori non validi, compresa una massa grassa fuori da 3–60%.
- **`cerca_alimento(nome?, gruppo?, allergeni_da_escludere?)`**: alimenti generici della tabella `config/alimenti.json` (Tabelle di composizione CREA) con `nome`, `gruppo`, `stato`, `valori_100g` (`energia_kcal`, `proteine`, `carboidrati`, `grassi`, `fibre`), `porzione_g`, `frequenza_settimanale`, `allergeni`, `fonte`. Esiti `ok`, `nessun_risultato` (lista vuota), `errore` (gruppo o allergene sconosciuto, tabella non valida).

Router dell'agente: oltre a `in_ambito` e `fuori_ambito` c'è la categoria `scheda` (richiesta di una scheda o di un piano alimentare personale). La risposta è un **piano a scelta libera** (decisione D27): alternative per pasto, pasto principale per pranzo e cena, settimana tipo e consigli li scrive il codice, il modello solo l'introduzione; lo stesso piano è nel PDF di `allegato`. Le diete per patologie restano `fuori_ambito`. Dettagli in [`agente/README.md`](agente/README.md#scheda-alimentare-estensione).

---

## Test

I test girano **senza servizi**: modello, embedder e Qdrant finti, client MCP in memoria. Le prove con il modello reale sono separate (vedi [Casi di prova](#casi-di-prova-e-rapporto-di-valutazione)).

**Agente**, dalla cartella `agente/`:
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```
358 test, circa 45 s, senza rete, LM Studio o Docker: catalogo di prova, Open Food Facts simulato, modello finto con risposte programmate, server MCP reale via stdio e `TestClient` di FastAPI.

**Applicazione**, dalla cartella `app/backend/` e poi da `app/frontend/`, ognuna con il suo ambiente:
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```
- **Backend**: 77 test in pochi secondi, con archivio in memoria, agente simulato (`httpx.MockTransport`) e `TestClient` di FastAPI. Senza servizi ne girano 63; gli altri 14 ripetono le prove dell'archivio su un PostgreSQL reale e si saltano se manca `TEST_DATABASE_URL`. **Questi test cancellano le tabelle**: serve un database usa e getta (comando in [`app/README.md`](app/README.md#test)).
- **Frontend**: 39 test in pochi secondi, senza browser e senza backend, con un backend finto e `AppTest` di Streamlit.

**Retrieval**, dalla cartella `retrieval/`:
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```
230 test, circa 30 s, senza LM Studio né Docker: Qdrant in memoria, embedder finto, modello generativo finto con risposte preparate per fase (anche timeout e JSON non valido), righe di PDF costruite a mano e server MCP interrogato con il client `fastmcp` in memoria. I 4 test che leggono il PDF reale si saltano se `dati/linee-guida-crea-2018.pdf` manca.

## Casi di prova e rapporto di valutazione

I casi coprono le 7 tipologie della Spec §6.2. Si eseguono con il modello reale, dalla cartella `agente/` con LM Studio avviato e `LLM_MODELLO` impostata:

```bash
python -m casi_di_prova.esegui                       # tutti i 21 casi, circa 40 minuti con E4B su CPU
python -m casi_di_prova.esegui --solo ambigua_yogurt,fuori_ambito_meteo
```

Il comando confronta ogni caso con attese verificabili dal codice (categoria del router, strumenti chiamati e argomenti, numero massimo di chiamate, codice di errore, frasi che la risposta deve o non deve contenere) e con il controllo dei valori numerici, sempre attivo; scrive in `agente/casi_di_prova/risultati/` la tabella in Markdown e le risposte complete.

- **Parte Agente**: [rapporto di valutazione](docs/agente.md#rapporto-di-valutazione-parte-agente), con la tabella dei 21 casi: **21 superati su 21**. 18 vengono dalla serie di riferimento del 12/12/2026; i 3 che usano le linee guida (documenti, quesito combinato della specifica, senza evidenze) sono stati eseguiti il 14/12/2026 con il Retrieval integrato. 7 casi riguardano l'estensione del piano alimentare, 5 dei quali con il PDF. Il rapporto riporta anche i limiti riscontrati, con le soluzioni adottate.
- **Retrieval**: valutazione del solo retrieval, senza agente, su `retrieval/valutazione/domande.json`: 8 domande con **fonte attesa** (direttiva e pagine, fissate leggendo il PDF prima di qualsiasi ricerca) e 2 domande **senza risposta** nel corpus. Il dataset non si modifica, così i confronti tra configurazioni restano validi. Dalla cartella `retrieval/`, con Qdrant e LM Studio attivi:
  ```bash
  python -m rag.valutazione --k 5                 # tabella e JSONL in valutazione/risultati/
  python -m rag.confronto A.jsonl B.jsonl         # confronto di due esecuzioni, senza servizi
  ```
  | Configurazione | Hit@5 | MRR@5 | Punteggio migliore delle domande senza risposta |
  |---|---|---|---|
  | baseline (testo del chunk) | 62,5% (5/8) | 0,525 | 0,717 · 0,729 |
  | **titoli nel testo indicizzato** (default) | **75% (6/8)** | **0,594** | 0,698 · 0,719 |

  Si è cambiato un parametro per volta, ripetendo le stesse domande. Le due domande ancora mancate (girovita, alcol per una donna) sono errori di vocabolario: «giro vita» contro «circonferenza vita», «vino o birra» contro «unità alcolica». I punteggi delle domande senza risposta (fino a 0,719) stanno nella stessa fascia delle fonti corrette (da 0,742): la proposta iniziale di soglie a 0,6 / 0,3 non escluderebbe nulla. Tabelle domanda per domanda e analisi: [`docs/retrieval.md`](docs/retrieval.md) §6–§8.

  **Modalità di ricerca** (confronto del 14/12/2026, k = 5): le 10 domande di `domande.json` più 3 **domande composte** in `valutazione/domande_composte.json`, ognuna con due fonti attese in direttive diverse. Servono Qdrant, il modello di embedding e il modello generativo:
  ```bash
  python -m rag.valutazione --k 5 --modalita tutte     # quattro JSONL e confronto_modalita_<data>.md
  python -m rag.confronto A.jsonl B.jsonl C.jsonl ...  # confronto di N esecuzioni già scritte
  ```
  | Metrica | base | riscrittura | reranking | entrambe |
  |---|---|---|---|---|
  | Hit@5 (8 domande con risposta) | 75% | 75% | 75% | **100%** |
  | MRR@5 | 0,594 | 0,656 | 0,750 | **0,917** |
  | Copertura delle composte (fonti trovate) | 1 su 6 | 1 su 6 | 2 su 6 | 2 su 6 |
  | Liste vuote sulle 2 domande senza risposta | 0 | 0 | 0 | 0 |
  | Latenza media / massima per ricerca | 2,3 s / 2,5 s | 20,3 s / 38,1 s | 34,3 s / 75,6 s | 44,1 s / 91,2 s |
  | Ripieghi | 0 | riscrittura 4 | reranking 1 | riscrittura 4, reranking 1 |

  `entrambe` migliora 5 domande e non ne peggiora nessuna, e risolve i due errori di vocabolario (girovita e alcol). `riscrittura` da sola peggiora la domanda sugli zuccheri. In `base` l'esecuzione è equivalente alla baseline (stessi id nelle stesse posizioni). Analisi domanda per domanda: [`docs/retrieval.md`](docs/retrieval.md) §10. Questo confronto è stato fatto senza soglie. Nel turno completo dell'agente, misurato il 15/12 su 2 domande con una ricerca per turno, `entrambe` aggiunge circa 35 s, cioè +10–15% su turni di 4–5,5 minuti ([`docs/rag-agente.md`](docs/rag-agente.md) §1.4).

  **Soglie sul punteggio** (calibrazione del 15/12/2026, `base`, k = 5): alle 13 domande si aggiungono quelle di `valutazione/domande_soglie.json`, cioè 6 domande senza risposta (l'assenza è verificata sul testo dei chunk prima di ogni ricerca), il digiuno e due domande con filtro per direttiva. Il totale è di 22 domande, 8 delle quali senza risposta:
  ```bash
  RICERCA_SOGLIA_BASSA=0 RICERCA_SOGLIA_ALTA=0 python -m rag.valutazione --k 5 --modalita base \
      --domande valutazione/domande.json valutazione/domande_composte.json valutazione/domande_soglie.json
  python -m rag.calibrazione valutazione/risultati/<file senza soglie>.jsonl   # senza servizi
  ```
  | | Soglie 0 e 0 | Soglie 0,70 e 0,76 |
  |---|---|---|
  | fonte attesa nei primi 5 (11 domande) | 9 | 9 (nessuna persa) |
  | liste vuote corrette (8 senza risposta) | 0 | 2 (tiramisù, avocado) |
  | liste vuote con risposta nel corpus | 0 | 1 (alcol, la cui fonte non era nei primi 5 neanche prima) |
  | passaggi `alta` / `media` | 110 / 0 | 13 / 70 (27 esclusi) |

  Tabella di calibrazione, prove reali e limiti: [`docs/retrieval.md`](docs/retrieval.md) §11.
- **Sistema integrato**: prova da zero del 14/12/2026 (vedi [Verifica dell'avvio](#verifica-dellavvio-spec-63)) con due richieste attraverso il backend, come le invia l'interfaccia:
  - domanda sulle porzioni di frutta e verdura: risposta in 150 s, con 3 fonti verificate che riportano numero e titolo della direttiva;
  - piano alimentare con l'allergia al latte: risposta in 229 s, con il PDF allegato (9 KB) salvato nel database.

  Con il Retrieval integrato sono stati eseguiti anche i casi 1, 7, 8 e 15 del rapporto dell'Agente.

## Limiti noti

**Agente** (elenco completo in [`docs/agente.md`](docs/agente.md#limiti-noti-per-il-rapporto-di-valutazione)):
- con un modello locale piccolo il comportamento resta probabilistico: le correzioni sono state ripetute più volte, ma altre formulazioni delle domande potrebbero ancora sbagliare;
- su CPU un turno dura da circa 40 secondi a 6–7 minuti; la catena di timeout (agente 600 s, backend ≥ 620 s) evita che l'interfaccia resti bloccata;
- i dati di Open Food Facts sono inseriti da volontari: «assente» vale per i dati disponibili, e ogni risposta invita a verificare l'etichetta;
- l'esito automatico dei casi di prova non giudica il testo: le risposte sono state lette e confrontate con i dati del catalogo;
- il primo avvio su una macchina nuova richiede rete e alcuni minuti per il catalogo;
- il piano alimentare a scelta libera (estensione) è una bozza indicativa per adulti sani, solo per il mantenimento del peso: non sostituisce un piano preparato da un professionista. Per chi si allena senza indicare la massa grassa si usa un valore di riferimento (17% uomini, 24% donne), con il rinvio al medico da BMI 35; con fabbisogni alti i grammi dei carboidrati per pasto diventano grandi; gli alimenti fuori dai 14 allergeni UE si escludono per nome, in modo prudente. Il PDF usa `fpdf2`, da concordare con il gruppo, e si scarica con il pulsante sotto la risposta;
- senza evidenze nei documenti l'agente dichiara che l'informazione manca, ma può citare un passaggio vicino presentandolo come «correlato»; il piano alimentare consulta le linee guida, ma i suoi consigli citano la pagina scritta nella configurazione e non i passaggi trovati.

**Applicazione**:
- **la risposta arriva tutta insieme**: non c'è lo streaming, quindi per alcuni minuti si vede solo l'indicatore di attesa, e un turno avviato non si può annullare;
- **pagina ricaricata durante l'attesa**: il turno continua e la risposta viene salvata, ma la pagina non la riceve. Compare riaprendo la conversazione a turno concluso;
- **due schede sulla stessa conversazione**: il blocco dell'invio vale per la singola pagina, e il backend non impedisce due invii contemporanei;
- **conversazioni lunghe**: all'agente va l'intera cronologia, senza tagli né riassunti. Con un contesto di 8192 token una conversazione molto lunga può superare il limite del modello: conviene aprirne una nuova;
- **nessuna autenticazione**, fuori perimetro: chi raggiunge le porte 8501, 8080 e 6333 del PC vede e può eliminare i dati. Il sistema va usato su una rete fidata;
- **fonti senza collegamento** al documento: si mostrano direttiva, sezione e pagina, da cercare nel PDF;
- le conversazioni si possono eliminare ma non rinominare.

**Retrieval** (elenco completo in [`docs/retrieval.md`](docs/retrieval.md), §2, §8.4, §9, §10.5 e §11.7):
- **il punteggio non dice se il corpus contiene la risposta**: le domande senza risposta hanno punteggi vicini a quelli delle risposte corrette. Con le soglie calibrate, 6 domande senza risposta su 8 superano la soglia bassa (fino a 0,751, insetti), mentre il girovita con filtro, che ha risposta, ha la fonte a 0,706. Questi passaggi arrivano come `media`, e l'astensione dipende ancora dal system prompt dell'agente;
- **soglie adattate a poche domande**: 8 senza risposta e 10 fonti trovate. Le domande nuove hanno spostato la soglia alta da 0,72 (previsione) a 0,76, e 7 fonti corrette su 10 sono `media`. Le soglie valgono per il modello di embedding, i prefissi e l'arricchimento attuali, e solo `base` è calibrata: chi cambia uno di questi rifà la calibrazione;
- **errori di vocabolario**: le domande scritte con parole diverse da quelle del testo possono mancare la fonte (2 su 8 nel dataset). Il filtro per direttiva aiuta in alcuni casi, ma non in tutti;
- **risultati concentrati per direttiva**: i titoli nel testo indicizzato avvicinano alla domanda un intero capitolo. Le domande che toccano più capitoli ricevono meno varietà, e dentro un capitolo l'ordine tra chunk vicini è fragile;
- **tabelle**: le Tabelle 9.1–9.3 (porzioni per fasce d'età) sono escluse perché illeggibili; altre 20 aree di tabella sono `degradata`, e la `nota` del risultato chiede di verificarle sul PDF;
- **testo accorciato a 800 caratteri**: il margine è stretto (per il caffè in gravidanza la frase con la risposta si chiude a 767 caratteri). Se le risposte risultano incomplete si alza `RICERCA_TESTO_MAX`, senza toccare il codice;
- **dataset piccolo**: con 8 domande con risposta, una domanda vale 12,5 punti di Hit@5;
- **tempi**: in `base` ogni ricerca dura circa 2,5–3,5 s, quasi tutti per l'embedding della domanda su CPU; l'ingestion completa circa 15 minuti;
- **modalità avanzate lente su CPU**: in `entrambe` una ricerca dura in media 44 s e fino a 91 s. L'agente usa lo stesso modello in LM Studio, quindi le chiamate si mettono in coda con le sue. Con una ricerca il turno si allunga di circa 35 s (`docs/rag-agente.md` §1.4); con più ricerche si allunga di minuti e si avvicina al timeout del turno di 600 s. Per questo il default resta `base`;
- **il reranker non si astiene**: sulle 2 domande senza risposta non ha mai restituito una lista vuota. Tiene invece passaggi «correlati», quindi non sostituisce le soglie;
- **ragionamento non sempre disattivato**: in 4 domande su 13 `gemma-4-e4b` ragiona anche con `reasoning_effort=none`, esaurisce i token della riscrittura e la ricerca ripiega sulla sola domanda originale. Il ripiego è dichiarato nella `nota`, e la ricerca non fallisce;
- **liste corte con il reranking**: 2–3 passaggi in media. In una domanda composta una delle due parti può restare scoperta;
- **nome del modello generativo non verificato**: se `RICERCA_LLM_MODELLO` contiene un nome inesistente, LM Studio risponde con il modello caricato, senza errore.

---

## Fonti dei dati e licenze

- **Open Food Facts**, <https://world.openfoodfacts.org>: dati dei prodotti con licenza [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Il catalogo è stato scaricato una sola volta, rispettando i limiti dell'API.
- **CREA**, *Linee guida per una sana alimentazione*, revisione 2018: documento pubblico e gratuito.
- Materiali del corso e specifica del progetto: non inclusi nel repository.

## Gruppo

| Parte | Cartella | Componente |
|---|---|---|
| Agente e strumenti | `agente/` | *da indicare* |
| Documenti e retrieval | `retrieval/` | *da indicare* |
| Applicazione | `app/` | Brandon |
| Jolly ed estensioni | tutte | *da indicare* |
