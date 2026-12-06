# Design

## Context

- Motivazione e perimetro: vedi `proposal.md`. Requisiti: `specs/avvio-sistema/spec.md`.
- **Agente**: `agente/Dockerfile` (contesto di build = radice, `agente/Dockerfile.dockerignore`, `python:3.14-slim`, porta 8000, volume `/dati` per il catalogo, `CMD python -m api.avvio`). Al primo avvio scarica il catalogo da Open Food Facts, in alcuni minuti; nel frattempo non risponde. Alberto ha proposto il blocco compose in `agente/README.md`. Il codice è su `feature/agente`, non ancora su `dev`.
- **Backend**: `uvicorn api:crea_app --factory`. Crea le tabelle all'avvio e, se il DB non risponde, riprova alla prima richiesta.
- **Frontend**: `streamlit run app.py`; `.streamlit/config.toml` contiene già `headless = true` e il tema.
- Nessuna porta 5432 sull'host: sul PC di sviluppo c'è già un PostgreSQL installato su quella porta.
- Versioni verificate il 06/12: Docker Compose v5.6.1, `qdrant/qdrant:v1.20.3`, `postgres:17`.

## Goals / Non-Goals

**Goals:**
- Un file compose leggibile, che si spieghi servizio per servizio alla lavagna.
- Immagini piccole e prevedibili: dipendenze installate prima del codice (cache), niente ambienti virtuali o segreti nelle immagini.
- Funzionare su una macchina nuova con il solo `cp .env.example .env`.

**Non-Goals:**
- Ingestion delle linee guida (Retrieval) e server MCP del Retrieval nell'immagine dell'agente: li aggiunge il Retrieval.
- Profili diversi per sviluppo e produzione, reverse proxy, HTTPS.

## Decisions

### D1. Un Dockerfile per parte, costruito dalla sua cartella (decisione A22)
`app/backend/Dockerfile` e `app/frontend/Dockerfile` hanno come contesto la loro cartella (`build: ./app/backend`). Struttura comune:
```dockerfile
FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt     # strato in cache finché requirements.txt non cambia
COPY . .
EXPOSE <porta>
CMD [...]
```
- Backend: `CMD ["uvicorn", "api:crea_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]`.
- Frontend: `CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]`.
- `.dockerignore` in ogni cartella: `.venv`, `__pycache__`, `*.pyc`, `.pytest_cache`, `tests/`, `.env*`.

*Alternativa scartata*: contesto alla radice come l'agente. Serve ad Alberto per includere in futuro `retrieval/`; a noi no, e complicherebbe le esclusioni.

### D2. Servizi del compose
```
frontend  build ./app/frontend   porta 8501:8501   BACKEND_URL=http://backend:8000       dipende da backend
backend   build ./app/backend    porta 8080:8000   DATABASE_URL=...@postgres:5432/...     dipende da postgres (pronto) e agente
                                                   AGENTE_URL=http://agente:8000
agente    build . (agente/Dockerfile)  nessuna porta   blocco di Alberto: env_file, LLM_BASE_URL, extra_hosts, volume catalogo
postgres  postgres:17             nessuna porta    POSTGRES_* da .env, healthcheck pg_isready, volume
qdrant    qdrant/qdrant:v1.20.3   porta 6333:6333  volume
```
- Le porte pubblicate sono quelle che servono a una persona: la pagina, la documentazione del backend e Qdrant, che il Retrieval userà dall'host per ingestion e ispezione (CLAUDE.md: "Qdrant, servizio compose sulla porta 6333 con volume").
- `depends_on` del frontend e dell'agente è solo un ordine di avvio: frontend e backend gestiscono già un servizio spento (avviso, messaggio `errore`).

### D3. Indirizzi interni nel compose, credenziali nel `.env` (decisione A22)
Tutti i servizi leggono `env_file: .env`. Gli indirizzi tra i servizi stanno in `environment:` e prevalgono sul `.env`:
```yaml
DATABASE_URL: postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}
AGENTE_URL: http://agente:8000
BACKEND_URL: http://backend:8000
LLM_BASE_URL: http://host.docker.internal:1234/v1     # blocco dell'agente
CATALOGO_DB_PATH: /dati/catalogo.db                   # aggiunta al blocco dell'agente (vedi sotto)
```
**`CATALOGO_DB_PATH` (scoperto nella prova del 06/12).** Il `.env` contiene il percorso per l'avvio in locale (`data/catalogo.db`), che prevale sull'`ENV` del Dockerfile dell'agente (`/dati/catalogo.db`). Il catalogo finiva così nel disco del container e spariva a ogni `docker compose down`. Fissarlo nel compose lo mette sul volume `catalogo_agente`. Va segnalato alla parte Agente, perché il blocco proposto in `agente/README.md` non lo contiene.
`${POSTGRES_...}` viene sostituito da Docker Compose con i valori del `.env`. In `.env.example` si aggiungono `POSTGRES_USER=chat`, `POSTGRES_PASSWORD=chat` e `POSTGRES_DB=chat`, che vanno bene per un prototipo locale e vanno cambiati se il sistema esce dal PC.
*Alternativa scartata*: un `.env` diverso per Docker. Sarebbero due file da tenere allineati.

### D4. PostgreSQL pronto prima del backend
```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
  interval: 5s
  timeout: 3s
  retries: 10
```
Il backend usa `depends_on: postgres: condition: service_healthy`. `$$` evita che Compose sostituisca la variabile, che viene così letta dentro il container.

### D5. Volumi con nome
`chat_postgres` (`/var/lib/postgresql/data`), `qdrant_dati` (`/qdrant/storage`) e `catalogo_agente` (`/dati`, nome di Alberto). Sopravvivono a `docker compose down`; li cancella solo `docker compose down -v`, e il README lo dice.

### D6. Come si prova senza toccare `dev` (decisione A2)
`feature/app-compose` non contiene `agente/`. Per le prove complete:
1. su `feature/app-compose`: `docker compose config` e `docker compose build frontend backend`;
2. su un branch locale temporaneo (`prova-compose`) che unisce `feature/app-compose` e `origin/feature/agente`, mai pubblicato: `docker compose up --build`, il giro dal browser (Playwright), il riavvio con `down`/`up`, e la prova senza LM Studio. Il conflitto noto su `.env.example` si risolve solo lì, tenendo entrambe le sezioni.

## Risks / Trade-offs

- [Primo avvio lento per il catalogo, e IP dell'aula condiviso] → Il README lo spiega e rimanda ad `agente/README.md` per copiare un catalogo già pronto nel volume. Nel frattempo l'interfaccia mostra "agente non raggiungibile".
- [LM Studio in ascolto solo su `localhost`] → Su Docker Desktop `host.docker.internal` raggiunge l'host. Se non bastasse, il README indica di attivare in LM Studio l'opzione per servire sulla rete locale. Si verifica nella prova.
- [Il compose completo si prova solo sul branch temporaneo] → È la conseguenza della scelta di unire su `dev` a parte finita. All'unione finale il compose va solo riprovato.
- [Credenziali semplici nel `.env.example`] → Accettabile per un prototipo locale senza porte del database pubblicate. Il README invita a cambiarle.
