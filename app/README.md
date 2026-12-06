# Applicazione — `app/`

Stato attuale:
- backend FastAPI delle conversazioni, salvate in PostgreSQL, con inoltro delle domande all'agente (change OpenSpec `backend-chat`);
- frontend Streamlit, l'interfaccia web della chat (change `frontend-chat`);
- Dockerfile di backend e frontend e `docker-compose.yml` nella radice: l'intero sistema parte con `docker compose up` (change `docker-compose`).

Formati: `docs/contratti.md`, contratto 2 (backend → agente). Il contratto verso il frontend è il documento OpenAPI del backend (`/docs`, `/openapi.json`).

## Struttura
| Percorso | Contenuto |
|---|---|
| `backend/api.py` | `crea_app(...)`: endpoint FastAPI, codici HTTP, log degli invii |
| `backend/schemi.py` | modelli di richieste e risposte (documentazione OpenAPI) |
| `backend/db.py` | schema PostgreSQL (`conversazioni`, `messaggi`) e classe `Archivio` con le query |
| `backend/agente.py` | `ClienteAgente` (`POST /chat`, timeout, errori → messaggi) e cronologia per l'agente |
| `backend/configurazione.py` | lettura delle variabili d'ambiente |
| `backend/tests/` | test senza servizi (`finti.py`: archivio e agente finti) e test facoltativi su PostgreSQL reale |
| `frontend/app.py` | la pagina Streamlit: barra laterale, messaggi, campo di testo, attesa |
| `frontend/backend.py` | `ClienteBackend`: le cinque chiamate al backend, errori → `ErroreBackend` con messaggio in italiano |
| `frontend/configurazione.py` | lettura delle variabili d'ambiente |
| `frontend/tests/` | test senza browser e senza backend (`finti.py`: backend finto; pagina con `AppTest`) |
| `frontend/.streamlit/config.toml` | configurazione di Streamlit: tema (colori, font, angoli), niente email al primo avvio, niente statistiche d'uso |
| `frontend/stile.css` | stile che il tema non copre: bolle della chat, avatar, numeri, pulsanti |
| `backend/Dockerfile`, `frontend/Dockerfile` | immagini dei due servizi (contesto di build: la loro cartella; esclusioni in `.dockerignore`) |
| `../docker-compose.yml` | i cinque servizi del sistema: frontend, backend, agente, postgres, qdrant |

## API
| Operazione | Endpoint | Risposta |
|---|---|---|
| Creare una conversazione | `POST /conversazioni` | 201, conversazione vuota con titolo "Nuova conversazione" |
| Elencare le conversazioni | `GET /conversazioni` | 200, dalla più recente (`id`, `titolo`, `aggiornata_il`) |
| Leggere una conversazione | `GET /conversazioni/{id}` | 200 con i messaggi in ordine; 404 se non esiste |
| Inviare un messaggio | `POST /conversazioni/{id}/messaggi` con `{"contenuto": "..."}` | 201 con `domanda` e `risposta`; 404 chat inesistente; 422 testo vuoto |
| Eliminare una conversazione | `DELETE /conversazioni/{id}` | 204; 404 se non esiste |

- Ogni messaggio ha `ruolo` (`utente`, `assistente`, `errore`), `contenuto`, `fonti`, `strumenti`, `codice_errore`, `creato_il`.
- **Un invio può durare fino a circa 10 minuti**: è il tempo di un turno dell'agente (in genere 100–310 s). La richiesta resta aperta per tutto il turno.
- **Se l'agente fallisce, l'invio risponde comunque 201**: la `risposta` ha ruolo `errore`, un `contenuto` in italiano da mostrare nella chat e un `codice_errore`. I codici sono quelli dell'agente (`modello_non_raggiungibile`, `strumenti_non_disponibili`, `tempo_scaduto`, ...) più `agente_non_raggiungibile` (servizio spento) e `risposta_agente_non_valida` (risposta fuori dal contratto 2). I messaggi `errore` restano nella chat ma **non** vengono inviati all'agente nella cronologia.
- **Database spento**: tutte le operazioni rispondono 503 con `{"detail": "Il database non è raggiungibile: riprovare tra poco."}`. Il backend parte anche senza database e crea le tabelle appena il database risponde.
- Il titolo diventa l'inizio del primo messaggio dell'utente (al massimo 50 caratteri, poi "…").

## Frontend
- **Barra laterale**: pulsante "Nuova conversazione", elenco dalla più recente con la conversazione aperta evidenziata, icona del cestino per eliminarne una.
- **Conversazione**: messaggi dell'agente in bolle verde salvia a sinistra, dell'utente in bolle blu ardesia a destra; risposte in Markdown (l'HTML non viene eseguito); fonti sotto la risposta; riquadro espandibile "Strumenti usati"; messaggi di errore in arancione.
- **Invio** con il tasto Invio. Se nessuna conversazione è aperta, il primo messaggio ne crea una.
- **Attesa**: fino alla risposta (anche minuti) la domanda resta visibile con uno spinner e **tutti i comandi sono disattivati**.
- **Backend o database spenti**: avviso arancione con il messaggio in italiano; la pagina resta utilizzabile.
- **Stile**: colori, font (Plus Jakarta Sans; numeri in DM Sans con cifre allineate) e angoli nel tema di `.streamlit/config.toml`; bolle, avatar e pulsanti in `stile.css`, caricato da `app.py` con `st.html` (solo CSS). Le modifiche al tema richiedono il riavvio di `streamlit run`.
- Streamlit riesegue `app.py` dall'inizio a ogni clic: lo stato (conversazione aperta, domanda in attesa) sta in `st.session_state`. La chiamata lunga al backend la fa il server Streamlit, non il browser, quindi non ci sono timeout del browser.

## Avvio con Docker Compose (intero sistema)
Prerequisiti:
- **Docker Desktop** (Docker Compose v2).
- **LM Studio** sul PC, con il server avviato (porta 1234) e il modello `google/gemma-4-e4b` caricato con contesto 8192 (`lms load google/gemma-4-e4b --context-length 8192`, vedi `agente/README.md`).
- Porte libere sul PC: 8501, 8080, 6333.

Dalla radice del repository:
```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

| Indirizzo | Cosa |
|---|---|
| <http://localhost:8501> | l'interfaccia della chat |
| <http://localhost:8080/docs> | la documentazione OpenAPI del backend |
| <http://localhost:6333/dashboard> | Qdrant (database vettoriale della parte Retrieval) |

| Servizio | Immagine | Porta sul PC | Note |
|---|---|---|---|
| `frontend` | `app/frontend/Dockerfile` | 8501 | parla solo con il backend (`http://backend:8000`) |
| `backend` | `app/backend/Dockerfile` | 8080 | parte quando PostgreSQL è pronto; raggiunge l'agente come `http://agente:8000` |
| `agente` | `agente/Dockerfile` | nessuna | raggiunge LM Studio con `host.docker.internal`; catalogo sul volume `catalogo_agente` |
| `postgres` | `postgres:17` | nessuna | conversazioni sul volume `chat_postgres`; credenziali `POSTGRES_*` del `.env` |
| `qdrant` | `qdrant/qdrant:v1.20.3` | 6333 | collezioni sul volume `qdrant_dati` |

- Gli indirizzi tra i servizi sono fissati nel compose e prevalgono sul `.env`: lo stesso `.env` serve anche per l'avvio in locale.
- **Primo avvio**: l'agente scarica il catalogo da Open Food Facts (alcuni minuti). Se Open Food Facts risponde spesso "503", lo script si ferma e il servizio parte comunque con il catalogo incompleto; `docker compose restart agente` riprende dalle categorie mancanti. Per evitarlo si può copiare nel volume un catalogo già pronto (vedi `agente/README.md`). Finché il catalogo non è completo, le risposte sui prodotti possono mancare.
- **Senza LM Studio o senza modello** il sistema parte comunque: le domande ricevono un messaggio d'errore nella chat e l'interfaccia resta utilizzabile. Se l'agente non raggiunge LM Studio, attivare in LM Studio l'opzione per servire sulla rete locale.
- **Stato e log**: `docker compose ps`, `docker compose logs -f backend` (o `agente`, `frontend`).
- **Arresto**: `docker compose down`. Conversazioni, catalogo e collezioni restano nei volumi e ricompaiono al prossimo `docker compose up`. `docker compose down -v` cancella anche i volumi, cioè tutti i dati.

## Prerequisiti (sviluppo in locale, senza Docker per backend e frontend)
- Python 3.13 o successivo (immagini Docker con 3.14). Ogni parte ha il suo ambiente: i comandi si lanciano **dalla cartella `app/backend/`** o **`app/frontend/`**.
- Docker, per avviare PostgreSQL in locale.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Configurazione
Variabili d'ambiente, descritte in `.env.example` nella root:

| Variabile | Default | Uso |
|---|---|---|
| `DATABASE_URL` | nessuno, **obbligatoria** | connessione a PostgreSQL, es. `postgresql://chat:chat@localhost:5432/chat` |
| `AGENTE_URL` | `http://agente:8000` | indirizzo del servizio dell'agente |
| `AGENTE_TIMEOUT` | `620` | secondi di attesa per `POST /chat` (il contratto 2 chiede almeno 620) |
| `BACKEND_URL` | `http://backend:8000` | (frontend) indirizzo del backend |
| `BACKEND_TIMEOUT` | `640` | (frontend) secondi di attesa per le chiamate al backend, più dei 620 s del backend verso l'agente |

## Avvio locale
1. PostgreSQL in Docker (dati su un volume, quindi restano dopo il riavvio del container). Se sul PC c'è già un PostgreSQL sulla porta 5432, usare un'altra porta, es. `-p 5433:5432`, e adattare `DATABASE_URL`:
   ```bash
   docker run -d --name chat-postgres -e POSTGRES_USER=chat -e POSTGRES_PASSWORD=chat \
       -e POSTGRES_DB=chat -p 5432:5432 -v chat-postgres-dati:/var/lib/postgresql/data postgres:17
   ```
2. Backend (`crea_app` è una factory, da qui l'opzione `--factory`):
   ```bash
   # Linux/macOS
   export DATABASE_URL=postgresql://chat:chat@localhost:5432/chat
   export AGENTE_URL=http://localhost:8001
   # Windows PowerShell
   $env:DATABASE_URL="postgresql://chat:chat@localhost:5432/chat"
   $env:AGENTE_URL="http://localhost:8001"

   uvicorn api:crea_app --factory --port 8080
   ```
3. Documentazione e prove dal browser: <http://localhost:8080/docs>.
4. Frontend, in un altro terminale dalla cartella `app/frontend/` (con il suo ambiente virtuale):
   ```bash
   # Linux/macOS
   export BACKEND_URL=http://localhost:8080
   # Windows PowerShell
   $env:BACKEND_URL="http://localhost:8080"

   streamlit run app.py
   ```
   La pagina si apre su <http://localhost:8501>.

Per provare con l'agente vero, avviarlo dalla cartella `agente/` (`uvicorn api.app:app --port 8001`, vedi `agente/README.md`). Senza agente gli invii producono un messaggio `errore` con codice `agente_non_raggiungibile`.

## Test
```bash
python -m pytest
```
Frontend (dalla cartella `app/frontend/`): girano **senza browser, senza backend e senza rete**, con un backend finto e lo strumento di test di Streamlit (`AppTest`).

Backend (dalla cartella `app/backend/`):
- Girano **senza PostgreSQL, senza agente e senza rete**: archivio finto in memoria, agente simulato con `httpx.MockTransport`, `TestClient` di FastAPI.
- `tests/test_db.py` esegue gli stessi test sia sull'archivio finto sia su un **PostgreSQL reale**, solo se è impostata `TEST_DATABASE_URL`. Così si verifica che il finto si comporti come il vero archivio. **Ogni test cancella le tabelle**: usare un database usa e getta, es.
  ```bash
  docker run -d --name chat-postgres-prova -e POSTGRES_USER=chat -e POSTGRES_PASSWORD=chat \
      -e POSTGRES_DB=chat -p 5433:5432 postgres:17
  # Linux/macOS
  TEST_DATABASE_URL=postgresql://chat:chat@localhost:5433/chat python -m pytest
  # Windows PowerShell
  $env:TEST_DATABASE_URL="postgresql://chat:chat@localhost:5433/chat"; python -m pytest
  ```

## Limiti noti
- **Pagina ricaricata durante l'attesa**: la richiesta di invio continua sul server e la risposta viene salvata, ma la pagina non la riceve. Riaprendo la chat, la risposta compare a turno concluso.
- **Timeout**: il frontend aspetta il backend fino a 640 s, il backend aspetta l'agente fino a 620 s, l'agente interrompe il turno a 600 s. Ogni anello aspetta più di quello dopo, così l'errore arriva sempre dall'anello giusto.
- Due invii contemporanei nella stessa chat non sono bloccati dal backend: li impedisce il frontend, che blocca l'invio durante l'attesa (Spec §5.1). Due schede del browser aperte sulla stessa chat restano però indipendenti.
