# Proposal

## Why

Il grafo dell'agente oggi si usa solo da riga di comando (`python -m grafo.prova`). Il backend dell'Applicazione deve chiamarlo via HTTP: è l'architettura del progetto, con l'agente come servizio stateless (Lez. 6 step 6). L'intero sistema deve anche partire con `docker compose up` su una macchina senza configurazioni preesistenti (Spec §1.1, §6.3). Serve quindi un servizio HTTP dell'agente con il suo container, che al primo avvio si procuri il catalogo dei prodotti. Si fa adesso perché è l'ultimo pezzo della parte Agente che blocca l'integrazione con l'Applicazione.

## What Changes

- Nuovo servizio **FastAPI** dell'agente in `agente/api/`:
  - `POST /chat`: riceve la cronologia nel formato del contratto 2 e restituisce risposta, fonti, strumenti ed errore usando `esegui_turno`;
  - `GET /health`: dice se agente, server MCP, modello e catalogo sono disponibili, senza chiamare il modello;
  - documentazione OpenAPI generata (`/docs`, `/openapi.json`).
- **Sessioni MCP aperte all'avvio del servizio** (lifespan) e condivise tra le richieste, invece di aprirle a ogni turno. Fanno risparmiare circa 6 s per turno. Se all'avvio un server non parte, il servizio parte comunque e riprova alla richiesta successiva.
- **Limite di tempo per il turno** (`TURNO_TIMEOUT`, 600 s, decisione D19). Se scade, il turno restituisce un errore esplicito con il nuovo codice `tempo_scaduto`, invece di restare appeso. `LLM_TIMEOUT` passa da 120 a 300 s.
- **Codici HTTP** coerenti con il codice di errore del contratto 2, con il corpo sempre nel formato del contratto (anche per una richiesta malformata).
- **Dockerfile dell'agente** (contesto di build: la radice del repository) con `LLM_BASE_URL` predefinito verso `host.docker.internal`.
- **Catalogo al primo avvio** (decisione D18): all'avvio il container lancia lo script di acquisizione. Lo script scarica i prodotti solo se il catalogo manca o è incompleto, e lo salva su un volume Docker. Se l'acquisizione fallisce, il servizio parte comunque e `/health` lo segnala.
- **Contratto 2** in `docs/contratti.md`: endpoint, codici HTTP, nuovo codice `tempo_scaduto`, tempi (una richiesta può durare fino a 10 minuti, il backend usa un timeout di almeno 620 s, l'interfaccia mostra l'attesa) e formato di `/health`.
- Blocco del servizio `agente` per `docker-compose.yml`, proposto all'Applicazione in `agente/README.md`. Il file compose resta di proprietà dell'Applicazione.

## Capabilities

### New Capabilities
- `servizio-agente`: API HTTP dell'agente. Comprende `POST /chat`, `GET /health`, il ciclo di vita delle sessioni MCP, i codici HTTP, la documentazione OpenAPI e il log delle richieste.
- `container-agente`: esecuzione dell'agente in Docker. Comprende l'immagine, la configurazione da ambiente, l'indirizzo di LM Studio dal container, il catalogo generato al primo avvio e conservato su un volume.

### Modified Capabilities
- `ciclo-agente`: il requisito "Errori di servizio comprensibili" acquista il limite di tempo del turno e il codice `tempo_scaduto`. Il requisito "Configurazione del modello fuori dal codice" acquista `TURNO_TIMEOUT`.

## Impact

- **Codice nuovo**: `agente/api/` (applicazione FastAPI, gestione delle sessioni MCP, controllo di stato), `agente/Dockerfile`, script di avvio del container, test dell'API in `agente/tests/`.
- **Codice modificato**: `agente/grafo/turno.py` (timeout del turno, nuovo codice di errore), `agente/grafo/configurazione.py` (`TURNO_TIMEOUT`, default di `LLM_TIMEOUT`), `.env.example`.
- **Dipendenze**: `fastapi` e `uvicorn`, previste dallo stack del corso, da fissare in `agente/requirements.txt`.
- **Contratti**: contratto 2 aggiornato (endpoint, codici HTTP, `tempo_scaduto`, tempi). Va segnalato all'Applicazione, perché il suo backend deve usare un timeout di almeno 620 s.
- **Altre parti**: il servizio compose `agente` e il volume del catalogo li inserisce l'Applicazione nel `docker-compose.yml`. Il server MCP del Retrieval si aggiungerà all'immagine quando esiste, ed è per questo che il contesto di build è la radice del repository.
- **Fuori perimetro**: lo streaming della risposta (estensione facoltativa, Spec §5.3), l'autenticazione e l'esposizione dell'agente fuori dalla rete compose.
