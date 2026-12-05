# Design

## Context

- Motivazione e perimetro: vedi `proposal.md`. Requisiti: `specs/conversazioni/spec.md` e `specs/invio-messaggi/spec.md`.
- Il servizio dell'agente esiste già su `feature/agente`: `POST /chat` e `GET /health` su `http://agente:8000`, solo nella rete interna di compose. Formati, codici HTTP e tempi sono nel contratto 2 (`docs/contratti.md`).
- **Un turno dell'agente dura in genere 100–310 s**, al massimo 10 minuti (`TURNO_TIMEOUT` = 600 s). Il contratto chiede al backend un timeout di almeno 620 s.
- Lo stile della parte Agente è il riferimento, perché tutti devono saper spiegare tutto alla lavagna. Usa SQL scritto a mano (`agente/catalogo/db.py`), una factory `crea_app(...)` con dipendenze sostituibili nei test (`agente/api/app.py`), finti in `tests/finti.py`, `httpx.MockTransport` e `TestClient`.
- Non esistono ancora né `app/` né `docker-compose.yml`.

## Goals / Non-Goals

**Goals:**
- Un backend piccolo e leggibile, con un modulo per responsabilità.
- Test dell'API senza PostgreSQL, senza agente e senza rete.
- Nessuna connessione al database tenuta aperta durante l'attesa dell'agente.

**Non-Goals:**
- Pool di connessioni, migrazioni dello schema, autenticazione.
- Gestione di due invii contemporanei nella stessa conversazione: lo impedisce il frontend (Spec §5.1).
- Dockerfile e servizio compose del backend (tappa 3), CORS e proxy (dipendono dal frontend, tappa 2).

## Decisions

### D1. Struttura: `app/backend/` con un modulo per responsabilità
```
app/backend/
  api.py        crea_app(archivio=..., agente=...): endpoint FastAPI, codici HTTP, log
  schemi.py     modelli Pydantic delle richieste e risposte (documentazione OpenAPI)
  db.py         SCHEMA SQL + classe Archivio: le query su PostgreSQL
  agente.py     ClienteAgente: POST /chat, timeout, conversione degli errori in messaggi
  configurazione.py  lettura delle variabili d'ambiente
  tests/        finti.py (ArchivioFinto), test_api.py, test_agente.py, test_db.py (PostgreSQL reale)
  requirements.txt
```
`api.py` non contiene SQL e non conosce httpx. `crea_app` riceve l'archivio e il client dell'agente, così i test li sostituiscono con i finti, come in `agente/api/app.py`.
*Alternativa scartata*: un unico file. Più corto all'inizio, ma DB, agente ed endpoint si mescolano e non si testano separatamente.

### D2. Invio sincrono in tre passi brevi (decisione A5)
```
POST /conversazioni/{id}/messaggi
  1. transazione breve: verifica la chat, salva la domanda, imposta il titolo se è la prima
  2. legge la cronologia (utente + assistente), chiama l'agente   <- nessuna connessione DB aperta
  3. transazione breve: salva la risposta o l'errore, aggiorna aggiornata_il
  -> 201 {domanda, risposta}
```
La connessione al database si apre e si chiude in ogni passo: l'attesa di minuti avviene senza connessioni aperte.
*Alternativa scartata*: invio asincrono con polling, cioè uno stato "in elaborazione", un task in background e richieste ripetute del frontend. Funziona anche se si ricarica la pagina, ma ha più parti in movimento e la Spec non lo chiede.

### D3. Accesso al database: SQL diretto con psycopg 3, sincrono, una connessione per operazione (decisione A9)
Ogni metodo di `Archivio` apre una connessione `psycopg.connect`, esegue una o due query con parametri (`%s`, mai testo concatenato) e chiude. Le righe tornano come dizionari (`dict_row`). Le colonne `jsonb` si scrivono con `psycopg.types.json.Jsonb`.

**Backend tutto sincrono**: endpoint `def`, psycopg e `httpx.Client` sincroni. FastAPI esegue le funzioni `def` in un gruppo di thread, quindi un'attesa di minuti per l'agente occupa un solo thread e le altre richieste (elenco, lettura) restano servite. È la forma più semplice da leggere e spiegare, e funziona uguale su ogni sistema.
*Alternativa scartata*: endpoint `async` con `psycopg.AsyncConnection`. Su Windows psycopg asincrono non funziona con il ciclo di eventi predefinito (`ProactorEventLoop`), verificato il 05/12. Avrebbe richiesto una correzione per test e avvio locali, senza vantaggi per un prototipo con pochi utenti. In Docker funzionerebbero entrambi.
*Alternative scartate*: SQLAlchemy, una libreria in più da spiegare e con differenze se testata su SQLite (jsonb, date); un pool di connessioni (`psycopg_pool`), non necessario con un solo utente alla volta.

### D4. Schema (decisione A6)
```sql
CREATE TABLE IF NOT EXISTS conversazioni (
    id            serial PRIMARY KEY,
    titolo        text        NOT NULL DEFAULT 'Nuova conversazione',
    creata_il     timestamptz NOT NULL DEFAULT now(),
    aggiornata_il timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS messaggi (
    id               serial PRIMARY KEY,
    conversazione_id integer     NOT NULL REFERENCES conversazioni(id) ON DELETE CASCADE,
    ruolo            text        NOT NULL CHECK (ruolo IN ('utente', 'assistente', 'errore')),
    contenuto        text        NOT NULL,
    fonti            jsonb       NOT NULL DEFAULT '[]',
    strumenti        jsonb       NOT NULL DEFAULT '[]',
    codice_errore    text,
    creato_il        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS messaggi_per_conversazione ON messaggi (conversazione_id, id);
```
I messaggi si ordinano per `id`, che cresce con l'inserimento. È più affidabile di `creato_il`, che potrebbe coincidere per due messaggi. Fonti e strumenti sono in `jsonb` perché si salvano come arrivano e si rimostrano soltanto.
Lo `SCHEMA` sta in `db.py` e si esegue all'avvio. Se il database non risponde, il backend parte comunque e riprova a creare lo schema alla richiesta successiva, come fa l'agente con le sessioni MCP.
*Alternativa scartata*: tabelle separate per fonti e strumenti, con più join e più codice per dati che non si interrogano mai.

### D5. Errori: messaggi della conversazione con codice (decisione A7)
`ClienteAgente.invia(cronologia)` restituisce sempre un esito, mai un'eccezione verso `api.py`:
| Situazione | Messaggio salvato |
|---|---|
| HTTP qualsiasi, corpo del contratto con `errore` nullo | `assistente`, con `risposta`, `fonti`, `strumenti` |
| HTTP qualsiasi, corpo del contratto con `errore` | `errore`, `contenuto` = `errore.messaggio`, `codice_errore` = `errore.codice` |
| connessione rifiutata, nome host sconosciuto | `errore`, `agente_non_raggiungibile` |
| nessuna risposta entro `AGENTE_TIMEOUT` | `errore`, `tempo_scaduto` |
| corpo non JSON o senza i campi del contratto | `errore`, `risposta_agente_non_valida` |

Il corpo dell'agente si legge sempre, qualunque sia il codice HTTP, perché il contratto garantisce lo stesso formato anche in caso di errore. L'invio risponde 201 anche con un errore: il backend ha fatto il suo lavoro, ha salvato domanda e risposta, e il frontend mostra il messaggio `errore` nella chat.
I codici HTTP di errore del backend riguardano solo il backend: 404 per una chat inesistente, 422 per una domanda vuota, 503 per il database non raggiungibile, sempre con un `detail` in italiano.
*Alternativa scartata*: rispondere 502/503 al frontend quando l'agente fallisce. Il frontend dovrebbe gestire due percorsi, e l'errore non resterebbe nella conversazione.

### D6. Titolo dal primo messaggio (decisione A8)
Funzione pura `titolo_da(testo)`: riduce spazi e a capo, tronca a 50 caratteri e aggiunge "…". Si applica nel passo 1 di D2, solo se la conversazione non ha ancora messaggi `utente`.

### D7. Configurazione da variabili d'ambiente
| Variabile | Predefinito | Uso |
|---|---|---|
| `DATABASE_URL` | nessuno, obbligatoria | es. `postgresql://utente:password@postgres:5432/chat` |
| `AGENTE_URL` | `http://agente:8000` | indirizzo del servizio dell'agente |
| `AGENTE_TIMEOUT` | `620` | secondi di attesa della risposta di `POST /chat` |

Si aggiungono a `.env.example` con un commento. Se `DATABASE_URL` manca, all'avvio compare un messaggio chiaro nel log.

### D8. Test senza servizi (decisione A9)
- `tests/finti.py`: `ArchivioFinto` con gli stessi metodi di `Archivio`, sopra liste Python. Lo usano i test dell'API.
- Client dell'agente con `httpx.MockTransport`: risposta riuscita, errore 503 del contratto, corpo illeggibile, `httpx.ConnectError`, `httpx.ReadTimeout`. Così si verificano anche la cronologia inviata (solo `utente`/`assistente`) e l'esclusione degli errori.
- `TestClient` di FastAPI per gli endpoint.
- `tests/test_db.py` usa un PostgreSQL reale (`docker run postgres`) ed è **saltato** se manca `TEST_DATABASE_URL`. Verifica schema idempotente, cascata, ordine, `jsonb` e persistenza. È documentato nel README della parte.

### D9. Log
Una riga per ogni invio, con l'id della conversazione, l'esito (`ok` o il codice di errore) e la durata in ms. Il contenuto dei messaggi non compare nel log, come nell'agente.

### D10. Dipendenze e versioni (decisione A10)
Python 3.14 nell'immagine Docker (tappa 3), come l'agente; in locale funziona anche Python 3.13, perché il codice non usa funzioni specifiche della 3.14. Stesse versioni della parte Agente: `fastapi==0.165.0`, `uvicorn==0.55.0`, `httpx==0.29.0`, `pytest==9.2.0`. In più `psycopg[binary]`, con la versione esatta fissata in `requirements.txt` al momento dell'installazione (l'ultima 3.x compatibile con Python 3.14).

### D11. Contratto 2 confermato
Il backend usa il contratto 2 così com'è. Si avvisa Alberto, che può passarlo da "proposta" a "concordato" in `docs/contratti.md` con la sua procedura (merge su `dev`).

## Risks / Trade-offs

- [Richiesta di invio aperta per minuti] → Il timeout del backend verso l'agente è di 620 s. Il proxy del frontend e il browser vanno configurati di conseguenza alle tappe 2 e 3: per esempio `proxy_read_timeout` almeno 630 s se si usa nginx. Lo si annota nel README.
- [L'utente ricarica la pagina durante l'attesa] → La richiesta continua sul server e la risposta viene salvata. Riaprendo la chat, la risposta compare quando il turno finisce. Limite noto, da citare in presentazione.
- [Due invii contemporanei nella stessa chat] → Il frontend blocca l'invio durante l'attesa. Il backend non mette lock: i messaggi verrebbero salvati, al più con cronologie che non si vedono a vicenda.
- [Database spento all'avvio] → Il backend parte comunque, risponde 503 e riprova a creare lo schema alla richiesta successiva. In compose il backend partirà dopo che PostgreSQL è pronto (tappa 3).
- [Test con un database finto] → Le query reali si verificano in `test_db.py` su PostgreSQL. Il finto copre solo il comportamento dell'API.

## Migration Plan

Non serve: il backend è nuovo. Lo schema si crea da solo al primo avvio. Per azzerare i dati basta eliminare il volume di PostgreSQL.
