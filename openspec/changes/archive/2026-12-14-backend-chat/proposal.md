# Proposal

## Why

L'interfaccia web deve mostrare conversazioni separate, che restano disponibili dopo il riavvio. Deve anche inoltrare ogni domanda all'agente con la cronologia della sola conversazione selezionata (Spec §5.2). Il frontend non deve conoscere l'agente: serve un backend che sia l'unico punto di contatto, salvi chat e messaggi in PostgreSQL e chiami l'agente (Lez. 6 step 7). Si fa adesso perché il servizio HTTP dell'agente è già pronto (`feature/agente`, contratto 2). Inoltre il documento OpenAPI del backend è il contratto da cui partirà il frontend (Lez. 6 step 8).

## What Changes

- Nuovo **backend FastAPI** in `app/backend/`, con le operazioni della Lez. 6 step 7:
  - creare una conversazione (vuota, titolo provvisorio);
  - elencare le conversazioni, dalla più recente, con titolo e data dell'ultimo messaggio;
  - leggere una conversazione con tutti i messaggi in ordine cronologico, comprese fonti e strumenti di ogni risposta;
  - inviare un messaggio: salva la domanda, chiama l'agente, salva e restituisce la risposta;
  - eliminare una conversazione con i suoi messaggi.
- **Persistenza in PostgreSQL** con due tabelle, `conversazioni` e `messaggi`. Lo schema si crea all'avvio se manca.
- **Invio sincrono**: la richiesta di invio resta aperta per tutto il turno dell'agente, che può durare fino a 10 minuti. Il backend usa verso l'agente un timeout di almeno 620 s (contratto 2).
- **Errori dentro la conversazione**: se l'agente risponde con un errore, o non è raggiungibile, il backend salva un messaggio con ruolo `errore` e lo restituisce. L'errore resta visibile riaprendo la chat e non viene mai inviato all'agente nella cronologia.
- **Titolo automatico**: i primi caratteri del primo messaggio dell'utente, senza usare il modello.
- **Documentazione OpenAPI** generata (`/docs`, `/openapi.json`).
- **Test senza servizi**: database finto in memoria, agente simulato con `httpx.MockTransport`, `TestClient` di FastAPI. Pochi test di `db.py` su un PostgreSQL reale, separati e facoltativi.
- **Conferma del contratto 2** da parte dell'Applicazione: il formato proposto dall'Agente va bene così com'è.

## Capabilities

### New Capabilities
- `conversazioni`: gestione delle conversazioni da parte del backend. Comprende creazione, elenco ordinato, lettura con i messaggi, eliminazione, titolo automatico e persistenza in PostgreSQL dopo il riavvio.
- `invio-messaggi`: invio di una domanda all'agente da parte del backend. Comprende il salvataggio di domanda e risposta, la cronologia inviata all'agente, il timeout, la gestione degli errori dell'agente come messaggi della conversazione e il salvataggio di fonti e strumenti.

### Modified Capabilities
(nessuna)

## Impact

- **Codice nuovo**: `app/backend/` (applicazione FastAPI, accesso al DB, client dell'agente, test), `app/backend/requirements.txt`.
- **Configurazione**: nuove variabili in `.env.example` (indirizzo del database, URL dell'agente, timeout verso l'agente).
- **Dipendenze**: `fastapi`, `uvicorn`, `httpx`, `pytest` alle stesse versioni della parte Agente, più `psycopg` per PostgreSQL. Tutte nello stack del corso.
- **Contratti**: si conferma il contratto 2 (Applicazione → Agente). Il documento OpenAPI del backend diventa il contratto verso il frontend.
- **Altre parti**: nessuna modifica al codice dell'Agente o del Retrieval.
- **Fuori perimetro** (tappe successive): frontend, Dockerfile del backend e `docker-compose.yml`, streaming della risposta, rinomina delle conversazioni (Spec §5.3), autenticazione (Spec §1.1).
