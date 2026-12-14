# Proposal

## Why

La Spec §1.1 (punto 8) chiede che l'intero sistema, cioè interfaccia, agente, server MCP, database vettoriale e database delle conversazioni, si avvii con `docker compose up`. La Spec §6.3 chiede che questo funzioni su una macchina senza configurazioni preesistenti, seguendo il README. Backend e frontend sono pronti (change `backend-chat`, `frontend-chat`), e l'agente ha già il suo Dockerfile e un blocco compose proposto (`feature/agente`). Manca il file che li unisce, che è dell'Applicazione (CLAUDE.md, Lez. 6 step 9).

## What Changes

- **Dockerfile del backend** (`app/backend/Dockerfile`) e **del frontend** (`app/frontend/Dockerfile`), ciascuno con il suo `.dockerignore`.
- **`docker-compose.yml`** nella radice, con i cinque servizi del CLAUDE.md:
  - `frontend` (porta pubblicata 8501), `backend` (porta pubblicata 8080 per consultare `/docs`), `agente` (blocco proposto da Alberto, nessuna porta pubblicata);
  - `postgres` (immagine ufficiale, volume, controllo di prontezza, nessuna porta pubblicata) e `qdrant` (immagine ufficiale, volume, porta 6333), pronto per il Retrieval.
- **Indirizzi interni fissati nel compose** (host `postgres`, `agente`, `backend`), così lo stesso `.env` funziona sia in locale sia in Docker.
- Il **backend parte solo quando PostgreSQL è pronto**. L'agente raggiunge LM Studio sull'host con `host.docker.internal`.
- **`.env.example`**: credenziali di PostgreSQL con valori che funzionano subito.
- **README**: avvio con `docker compose up`, prerequisiti, porte, primo avvio (catalogo), arresto e persistenza.

## Capabilities

### New Capabilities
- `avvio-sistema`: avvio dell'intero sistema con Docker Compose. Comprende i servizi e le loro immagini, la rete (cosa è raggiungibile dal browser e cosa no), i volumi persistenti, la configurazione da `.env`, l'ordine di avvio e il comportamento quando il modello o un servizio mancano.

### Modified Capabilities
(nessuna)

## Impact

- **File nuovi**: `docker-compose.yml`, `app/backend/Dockerfile`, `app/backend/.dockerignore`, `app/frontend/Dockerfile`, `app/frontend/.dockerignore`.
- **File modificati**: `.env.example` (sezione dell'Applicazione), `app/README.md`.
- **Altre parti**: nessuna modifica al codice. Il servizio `agente` usa `agente/Dockerfile` di `feature/agente`, quindi il compose completo si prova su un branch temporaneo locale che unisce `feature/app` e `feature/agente` (decisione A2). Il Retrieval aggiungerà il suo server MCP all'immagine dell'agente e userà il servizio `qdrant`.
- **Fuori perimetro**: casi di prova con il modello reale e README principale (tappa 4), streaming, pubblicazione su infrastrutture pubbliche (Spec §1.1).
