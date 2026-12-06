# Tasks

## 1. Immagini di backend e frontend

- [x] 1.1 Scrivere `app/backend/Dockerfile` e `app/backend/.dockerignore` (design D1), costruire l'immagine e verificare che il container parta e risponda su `/openapi.json` con un PostgreSQL di prova
- [x] 1.2 Scrivere `app/frontend/Dockerfile` e `app/frontend/.dockerignore` (design D1), costruire l'immagine e verificare che il container risponda su `/_stcore/health` e che nell'immagine non ci siano `.venv` né `tests/`

## 2. File compose e configurazione

- [x] 2.1 Aggiungere `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` a `.env.example` nella sezione dell'Applicazione (design D3) e verificare che i nomi coincidano con quelli usati nel compose
- [x] 2.2 Scrivere `docker-compose.yml` con i cinque servizi, gli indirizzi interni, il controllo di prontezza di PostgreSQL e i volumi (design D2–D5); verificare con `docker compose config` che sia valido e che agente e PostgreSQL non abbiano porte pubblicate
- [x] 2.3 Su `feature/app-compose`, verificare che `docker compose build frontend backend` riesca

## 3. Prova del sistema completo (branch temporaneo `prova-compose`, design D6)

- [x] 3.1 Creare il branch locale `prova-compose` unendo `feature/app-compose` e `origin/feature/agente` (conflitto su `.env.example` risolto tenendo entrambe le sezioni), copiare `.env.example` in `.env` ed eseguire `docker compose up --build`; verificare con `docker compose ps` che i cinque servizi siano attivi
- [x] 3.2 Verificare la rete: `http://localhost:8501` e `http://localhost:8080/docs` rispondono, l'agente e PostgreSQL non sono raggiungibili dall'host, il backend raggiunge l'agente (`/health` chiamato da dentro il container del backend)
- [ ] 3.3 Con LM Studio acceso e il modello caricato, verificare che `/health` dell'agente riporti il modello disponibile; poi dal browser (Playwright) creare una conversazione, inviare una domanda e vedere la risposta (o, se il catalogo non è ancora pronto, un errore chiaro)
- [x] 3.4 Senza il modello (LM Studio spento o modello non caricato), inviare una domanda dal browser e verificare che compaia l'errore nella conversazione e che l'interfaccia resti utilizzabile
- [x] 3.5 Eseguire `docker compose down` e poi `docker compose up`, e verificare che le conversazioni create siano ancora presenti

## 4. Documentazione

- [x] 4.1 Aggiornare `app/README.md` con l'avvio tramite Docker Compose: prerequisiti (Docker Desktop, LM Studio con il modello), `cp .env.example .env`, `docker compose up --build`, porte, primo avvio lento del catalogo, `down` e `down -v`, LM Studio sulla rete locale se necessario; verificare che i comandi documentati siano quelli usati nella prova

## Workflow follow-up

- Eliminare il branch locale `prova-compose` dopo le prove (non va pubblicato).
- Comunicare al gruppo: Qdrant su `http://qdrant:6333` (dall'host `localhost:6333`) e blocco dell'agente inserito come proposto.
- Aprire la PR `feature/app-compose` → `feature/app`.
- Archiviare il change dopo il merge di `feature/app` su `dev`.
