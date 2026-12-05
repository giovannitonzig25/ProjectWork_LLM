# Applicazione — `app/`

Stato attuale:
- backend FastAPI delle conversazioni, salvate in PostgreSQL, con inoltro delle domande all'agente (change OpenSpec `backend-chat`).
- Prossime tappe: frontend (`app/frontend/`), Dockerfile e `docker-compose.yml`.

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

## Prerequisiti
- Python 3.13 o successivo. Tutti i comandi si lanciano **dalla cartella `app/backend/`**.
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

Per provare con l'agente vero, avviarlo dalla cartella `agente/` (`uvicorn api.app:app --port 8001`, vedi `agente/README.md`). Senza agente gli invii producono un messaggio `errore` con codice `agente_non_raggiungibile`.

## Test
```bash
python -m pytest
```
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
- **Timeout lungo lungo tutta la catena**: proxy del frontend e browser devono attendere più di 620 s (es. `proxy_read_timeout` di nginx almeno 630 s). Si configura con il frontend e il compose.
- Due invii contemporanei nella stessa chat non sono bloccati dal backend: li impedisce il frontend, che blocca l'invio durante l'attesa (Spec §5.1).
