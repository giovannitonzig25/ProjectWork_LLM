# Design

## Context

Motivazione e perimetro sono in `proposal.md`; i requisiti in `specs/`. Qui interessa lo stato del codice da cui si parte:

- `grafo/turno.py` espone `esegui_turno(cronologia, *, modello=None, modello_router=None, strumenti=None)`. Valida la cronologia, crea i modelli da configurazione e, se `strumenti` non è passato, apre le sessioni MCP **a ogni turno** con `strumenti_mcp(config)`. Nessuna eccezione esce: gli errori diventano `errore` del contratto 2.
- `grafo/strumenti_mcp.py`: `strumenti_mcp(config)` è un context manager asincrono che apre una sessione stdio per server (`MultiServerMCPClient.session` + `load_mcp_tools`) e toglie l'involucro `ExceptionGroup` di anyio. Va mantenuto: senza, "modello non raggiungibile" diventerebbe un errore interno generico.
- L'avvio di un server MCP costa circa 6 s (import di fastmcp). Un turno con Gemma 4 E4B dura 100–310 s (D17).
- Lo script `catalogo/acquisizione.py` è già idempotente. Se il catalogo è completo esce con 0 senza richieste. Altrimenti scarica rispettando i limiti, riprende dalle categorie mancanti ed esce con 1 (acquisizione interrotta o catalogo incompleto) o con 2 (manca `OFF_USER_AGENT`).
- Nel venv ci sono già `uvicorn`, `starlette`, `pydantic` e `httpx` (dipendenze di `fastmcp`); `fastapi` va aggiunto (0.165.0, compatibile con le versioni presenti: nessun altro pacchetto cambia). Python locale: 3.14.7. Versioni pinnate per compatibilità: fastmcp 3.4.11 e langchain-mcp-adapters 0.3.2 (`mcp<2`), da non toccare.
- Il `docker-compose.yml` è dell'Applicazione e ancora non esiste. Il server MCP del Retrieval vivrà in `retrieval/` e dovrà girare nello stesso container.

## Goals / Non-Goals

**Goals:**
- Un servizio HTTP sottile sopra `esegui_turno`: la logica del turno resta nel grafo, l'API fa solo trasporto, codici HTTP, sessioni e stato.
- Test dell'API senza LM Studio, senza rete e senza Docker, con il grafo simulato (`tests/finti.py`).
- Un'immagine che parte da un clone pulito con `docker compose up`.

**Non-Goals:**
- Streaming della risposta (Spec §5.3, estensione facoltativa).
- Coda o limitazione delle richieste concorrenti (vedi Decisione 8).
- Scrivere il `docker-compose.yml`: si propone il blocco del servizio, lo inserisce l'Applicazione.
- Riconnettere sessioni MCP che si interrompono a metà vita del servizio. Si gestisce solo il caso "non partite all'avvio".

## Decisions

### 1. Struttura: pacchetto `agente/api/` con una factory dell'applicazione
- `api/app.py`: `crea_app(...)` costruisce l'app FastAPI. Le dipendenze si possono iniettare (funzione del turno, gestore delle sessioni, controllo del modello), così i test passano i finti. `app = crea_app()` è l'oggetto avviato da uvicorn (`uvicorn api.app:app`).
- `api/sessioni.py`: gestore delle sessioni MCP (Decisione 3).
- `api/stato.py`: controlli di `/health` (Decisione 6).
- `api/schemi.py`: modelli pydantic di richiesta e risposta, usati per la documentazione OpenAPI.
- `api/avvio.py`: punto d'ingresso del container (Decisione 9).

*Alternativa scartata*: un solo file `api.py`. Più semplice all'inizio, ma mescola sessioni, stato e rotte e rende i test più faticosi.

### 2. `esegui_turno` resta il contratto interno; l'API gli passa gli strumenti già caricati
L'API chiama `esegui_turno(messaggi, strumenti=gestore.strumenti)`. Il parametro `strumenti` esiste già (oggi serve ai test), quindi la firma non cambia (regola "contratti interni" in `docs/agente.md`). La prova da riga di comando (`grafo.prova`) continua ad aprire le sessioni a ogni turno.

### 3. Sessioni MCP aperte in un task dedicato, non direttamente nel lifespan
Un context manager di anyio (le sessioni MCP lo sono) deve essere chiuso **nello stesso task** in cui è stato aperto: altrimenti si ottiene l'errore "Attempted to exit cancel scope in a different task". Per i requisiti però le sessioni si riaprono anche **durante una richiesta**, se all'avvio sono fallite, e si chiudono allo spegnimento, che gira in un altro task. Quindi:
- il gestore avvia un **task di fondo** che entra in `strumenti_mcp(config)`, pubblica gli strumenti, segnala "pronto" e resta in attesa di un evento di arresto. Allo spegnimento il lifespan imposta l'evento e attende la fine del task, che esce dal context manager nel proprio task;
- `apri()` avvia il task e attende "pronto" oppure l'errore, che il task riporta già senza `ExceptionGroup`. In caso di errore il gestore resta "chiuso" e salva il messaggio, che `/health` mostra;
- `strumenti_pronti()` restituisce gli strumenti; se il gestore è chiuso tenta un'apertura e solleva `StrumentiNonDisponibili` se fallisce. Un `asyncio.Lock` evita due aperture contemporanee.

L'API traduce `StrumentiNonDisponibili` in `strumenti_non_disponibili` con lo stesso messaggio di `turno.py`, riusando la tabella `MESSAGGI_ERRORE`.

*Alternative scartate*: aprire le sessioni con `async with` nel lifespan (non permette di riaprirle da una richiesta); sessioni a ogni turno come oggi (circa 6 s in più per turno e un processo nuovo per server a ogni richiesta).

### 4. Limite di tempo del turno dentro `esegui_turno`
`esegui_turno` avvolge l'esecuzione del grafo in `asyncio.wait_for(..., timeout=config.turno_timeout)`. Se scade, intercetta `TimeoutError` e restituisce il nuovo codice `tempo_scaduto` («L'assistente ha impiegato troppo tempo a rispondere. Riprovare, magari con una domanda più semplice.»). Il limite vale così anche per `grafo.prova` e per la futura esecuzione dei casi di prova, non solo per l'API. Nuove variabili in `configurazione.py`: `TURNO_TIMEOUT` (default 600). `LLM_TIMEOUT` passa a default 300 (D19).

*Alternativa scartata*: il timeout solo nella rotta HTTP. L'errore sarebbe stato diverso fra CLI e servizio, e i casi di prova da riga di comando potrebbero restare appesi.

### 5. Codici HTTP e richieste malformate
- La rotta chiama il turno e sceglie lo stato HTTP da una tabella `codice errore → stato` (200 se `errore` è nullo, poi 422/503/504/500 come nella spec). Il corpo è sempre il dizionario restituito dal turno.
- **Validazione**: lo schema pydantic della richiesta (`messaggi: list[Messaggio]`, `ruolo: Literal["utente", "assistente"]`, `contenuto: str`) serve alla documentazione OpenAPI e rifiuta i corpi chiaramente sbagliati. Un gestore di `RequestValidationError` restituisce 422 con il corpo del contratto 2 (`richiesta_non_valida`), invece del formato predefinito di FastAPI. Le regole semantiche (contenuto non vuoto, ultimo messaggio dell'utente) restano **solo** in `converti_cronologia`, l'unica fonte di verità, così API e CLI non divergono.
- Il codice `richiesta_non_valida` si mappa a 422 anche quando arriva dal turno.

*Alternative scartate*: sempre HTTP 200 con l'errore nel corpo (il backend dovrebbe leggere il corpo anche per capire se il servizio sta bene, e nel log HTTP gli errori non si vedrebbero); errori HTTP con un corpo diverso dal contratto (il backend avrebbe due formati da gestire).

### 6. `/health` senza chiamate di generazione
- **Strumenti**: dallo stato del gestore (aperto, nomi degli strumenti, ultimo errore). Non riapre le sessioni: `/health` deve restare veloce.
- **Modello**: `GET {LLM_BASE_URL}/models` con `httpx` e un timeout breve (`HEALTH_TIMEOUT`, default 5 s). Disponibile se la risposta è 200 e l'elenco contiene `LLM_MODELLO`. È l'endpoint standard OpenAI che LM Studio espone, e non genera token.
- **Catalogo**: conteggi dal database SQLite in sola lettura (`catalogo.db.conteggi` e `catalogo_completo` già esistenti). Se il file non esiste, risultano 0 prodotti e il file non viene creato.
- Lo stato HTTP è sempre 200, con `stato` uguale a `ok` o `degradato`. Così un healthcheck Docker sull'endpoint dice se il **processo** è vivo, e un modello spento non segna il container come guasto.

Esempio di risposta:
```json
{"stato": "degradato",
 "strumenti": {"disponibili": true, "nomi": ["cerca_prodotto", "verifica_allergeni"], "messaggio": null},
 "modello": {"disponibile": false, "nome": "google/gemma-4-e4b", "messaggio": "Il server del modello non risponde: verificare che LM Studio sia avviato."},
 "catalogo": {"completo": true, "prodotti": 60, "messaggio": null}}
```

### 7. Log
`logging` su stderr, configurato all'avvio. Una riga per richiesta `/chat` con numero di messaggi, esito (codice di errore oppure `ok`) e `durata_ms`. Le righe per strumento, router e citazioni esistono già nel grafo. Il contenuto dei messaggi non va nel log.

### 8. Nessuna serializzazione delle richieste concorrenti
Le richieste arrivano in parallelo all'event loop e condividono le sessioni MCP. Una `ClientSession` MCP gestisce richieste concorrenti con id distinti. LM Studio mette in coda le generazioni. Nell'uso previsto l'interfaccia blocca l'invio durante l'attesa (Spec §5.1), quindi le richieste concorrenti sono rare.

*Alternativa scartata (per ora)*: un semaforo con un turno alla volta. Eviterebbe che due turni lenti si dividano la CPU e sforino il timeout, ma aggiunge un'attesa invisibile. Si rivaluta se i casi di prova mostrano il problema.

### 9. Container: avvio in Python, contesto di build alla radice, `.dockerignore` specifico
- **Punto d'ingresso `python -m api.avvio`**: esegue `catalogo.acquisizione.main([])` dentro un `try`. Se il codice di uscita non è 0 scrive un avviso chiaro nel log ("catalogo non creato o incompleto: il servizio parte comunque; vedi /health"). Poi avvia `uvicorn.run("api.app:app", host="0.0.0.0", port=8000)`. È scritto in Python invece che in uno script shell, così non ci sono problemi di fine riga CRLF per chi lavora su Windows ed è spiegabile con gli strumenti del corso.
- **Dockerfile** `agente/Dockerfile`, base `python:3.14-slim`, come la versione locale. Si installa `requirements.txt` prima di copiare il codice, per sfruttare la cache. `WORKDIR /app/agente`. Valori predefiniti con `ENV`: `LLM_BASE_URL=http://host.docker.internal:1234/v1`, `CATALOGO_DB_PATH=/dati/catalogo.db`, `PYTHONUNBUFFERED=1`. `EXPOSE 8000`, senza porte pubblicate.
- **Contesto di build = radice del repository** (`build: {context: ., dockerfile: agente/Dockerfile}`). Così, quando arriverà il server del Retrieval, basterà un `COPY retrieval/ ...` e una voce in `config/mcp_server.json`.
- **`agente/Dockerfile.dockerignore`** (file di esclusione specifico del Dockerfile, supportato da BuildKit, predefinito in Docker Compose v2) esclude `.git`, `.venv`, `__pycache__`, `agente/data/`, `.env`, `materiali/`, `docs/materiali/`. Resta nella nostra cartella senza toccare file comuni alla radice.
- **Volume** `catalogo_agente:/dati` e `extra_hosts: ["host.docker.internal:host-gateway"]`, necessario su Linux. Su Docker Desktop per Windows e macOS il nome si risolve già. Il blocco compose proposto va in `agente/README.md`.

*Alternative scartate*: contesto di build `agente/` (non potrebbe includere `retrieval/`); `.dockerignore` alla radice (file condiviso, da concordare); script di avvio in shell (rischio CRLF).

### 10. Contratto 2
Si aggiorna `docs/contratti.md` aggiungendo:
- `POST /chat` (porta 8000, rete interna) con lo stesso corpo;
- la tabella dei codici HTTP;
- il codice `tempo_scaduto`;
- i tempi (risposta fino a 10 minuti, timeout del backend di almeno 620 s, attesa visibile nell'interfaccia);
- il formato di `GET /health`.

Lo stato resta "proposta" finché l'Applicazione non lo conferma.

## Risks / Trade-offs

- [Se scade `TURNO_TIMEOUT`, LM Studio può continuare a generare la risposta abbandonata] → La richiesta HTTP verso il modello viene chiusa con l'annullamento del task. Se LM Studio continua comunque, il turno successivo è più lento. Si documenta tra i limiti noti.
- [`/v1/models` di LM Studio può elencare anche modelli scaricati ma non caricati (caricamento JIT)] → `/health` parla di "modello disponibile", non di "caricato". Il caso "nessun modello caricato" è comunque coperto dal turno, che restituisce `modello_non_raggiungibile` (HTTP 400 di LM Studio, già gestito).
- [Primo avvio lento: con i limiti di Open Food Facts, 60 prodotti richiedono diversi minuti, e il servizio non risponde finché lo script non finisce] → Si documenta nel README. Il backend gestisce già l'agente non raggiungibile come errore. Dal secondo avvio il catalogo è sul volume.
- [Primo avvio di più macchine dell'aula nello stesso momento, con l'IP condiviso] → Lo script rispetta i limiti e riprova sui 429/503. Nel README si consiglia di avviare una macchina alla volta, oppure di copiare `catalogo.db` nel volume.
- [Un server MCP che muore a servizio avviato non viene riaperto automaticamente] → I turni falliscono con `strumenti_non_disponibili` o `errore_interno`. Basta riavviare il container. È accettabile per un prototipo ed è un Non-Goal esplicito.
- [`Dockerfile.dockerignore` richiede BuildKit] → È il predefinito di Docker Compose v2 e Docker Desktop. Nel README si indica la versione minima.
- [Turni concorrenti si dividono la CPU] → Vedi Decisione 8. Si osserva nei casi di prova.

## Migration Plan

1. Si implementa su `feature/agente-api`, con test verdi e l'immagine costruita e provata in locale con `docker build` e `docker run`.
2. Merge in `feature/agente` e aggiornamento di `docs/agente.md`.
3. Si avvisa l'Applicazione del contratto 2 aggiornato e del blocco compose proposto.

Rollback: il servizio è un pacchetto nuovo. Il grafo cambia solo per il timeout del turno, disattivabile con un valore alto di `TURNO_TIMEOUT`.
