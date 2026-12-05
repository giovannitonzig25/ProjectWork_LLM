# Tasks

## 1. Preparazione

- [x] 1.1 Creare la struttura `app/backend/` (solo `tests/__init__.py`, come `agente/`, così i moduli si importano direttamente lanciando pytest da `app/backend/`) come in design D1 e verificare che i file esistano
- [x] 1.2 Scrivere `app/backend/requirements.txt` con le versioni di design D10 (`psycopg[binary]` fissato alla versione installata), creare un ambiente virtuale e verificare che `python -c "import fastapi, httpx, psycopg"` non dia errori
- [x] 1.3 Verificare che `.gitignore` escluda l'ambiente virtuale e i file `.env`; aggiungere le voci mancanti

## 2. Configurazione e titolo

- [x] 2.1 Scrivere i test di `configurazione.py` (`DATABASE_URL` obbligatoria con messaggio chiaro se manca; `AGENTE_URL` e `AGENTE_TIMEOUT` con i predefiniti `http://agente:8000` e `620`), poi implementarlo e verificare che `pytest tests/test_configurazione.py` passi
- [x] 2.2 Aggiungere `DATABASE_URL`, `AGENTE_URL`, `AGENTE_TIMEOUT` a `.env.example` con un commento ciascuna (design D7) e verificare che i nomi coincidano con quelli letti dal codice
- [x] 2.3 Scrivere i test di `titolo_da` (testo corto invariato, spazi e a capo ridotti, troncamento a 50 caratteri con "…"), poi implementarla e verificare che i test passino

## 3. Archivio su PostgreSQL

- [x] 3.1 Scrivere `tests/test_db.py` contro un PostgreSQL reale, saltato se manca `TEST_DATABASE_URL`: creazione dello schema due volte senza perdere dati, crea/elenca/leggi/elimina, ordine per `aggiornata_il`, cascata sui messaggi, `fonti` e `strumenti` restituiti identici, titolo impostato solo al primo messaggio utente
- [x] 3.2 Implementare in `db.py` lo `SCHEMA` di design D4 e la classe `Archivio` (una connessione per operazione, query con parametri, design D3); avviare PostgreSQL con `docker run` e verificare che `pytest tests/test_db.py` passi con `TEST_DATABASE_URL` impostata
- [x] 3.3 Implementare `ArchivioFinto` in `tests/finti.py` con gli stessi metodi e lo stesso comportamento di `Archivio`, e verificare con un test che i metodi pubblici delle due classi coincidano

## 4. Client dell'agente

- [x] 4.1 Scrivere i test di `ClienteAgente` con `httpx.MockTransport` per i cinque casi di design D5 (riuscito, errore 503 del contratto, corpo illeggibile, connessione rifiutata, timeout) e per il corpo inviato (`messaggi` nel formato del contratto 2)
- [x] 4.2 Implementare `agente.py` (timeout da `AGENTE_TIMEOUT`, nessuna eccezione verso il chiamante, messaggi d'errore in italiano) e verificare che `pytest tests/test_agente.py` passi
- [x] 4.3 Implementare la costruzione della cronologia (solo `utente` e `assistente` in ordine, messaggi `errore` esclusi, contenuto dell'assistente invariato) e verificarla con un test su una conversazione che contiene un errore

## 5. Endpoint delle conversazioni

- [x] 5.1 Scrivere `schemi.py` con i modelli di richiesta e risposta (conversazione, riepilogo, messaggio, esito dell'invio) e verificare che compaiano in `/openapi.json`
- [x] 5.2 Scrivere i test con `TestClient` e `ArchivioFinto` per `POST /conversazioni`, `GET /conversazioni`, `GET /conversazioni/{id}`, `DELETE /conversazioni/{id}` (201/200/204, 404 per le chat inesistenti, lista vuota), seguendo gli scenari di `specs/conversazioni/spec.md`
- [x] 5.3 Implementare `crea_app(archivio=..., agente=...)` in `api.py` con questi endpoint e la creazione dello schema all'avvio (con nuovo tentativo se il database non risponde), e verificare che i test del punto 5.2 passino
- [x] 5.4 Gestire il database non raggiungibile con HTTP 503 e un `detail` in italiano, senza traceback, e verificarlo con un archivio finto che solleva un errore di connessione

## 6. Invio dei messaggi

- [x] 6.1 Scrivere i test di `POST /conversazioni/{id}/messaggi` seguendo `specs/invio-messaggi/spec.md`: risposta riuscita con fonti e strumenti, errore dell'agente salvato come messaggio `errore` (201), agente spento, contenuto vuoto (422, nulla salvato, agente non chiamato), chat inesistente (404), domanda salvata prima della chiamata, titolo dal primo messaggio, `aggiornata_il` aggiornata anche con un errore
- [x] 6.2 Implementare l'endpoint nei tre passi di design D2 (nessuna connessione aperta durante la chiamata all'agente) e verificare che i test del punto 6.1 passino
- [x] 6.3 Aggiungere la riga di log per ogni invio (id della conversazione, esito, durata; nessun contenuto, design D9) e verificarla con `caplog`
- [x] 6.4 Eseguire l'intera suite con `python -m pytest` dalla cartella `app/backend/` e verificare che passi senza PostgreSQL, senza agente e senza rete

## 7. Documentazione

- [x] 7.1 Scrivere `app/README.md`: prerequisiti, variabili d'ambiente, avvio locale con `uvicorn`, test (anche quelli con PostgreSQL reale), comportamento con l'agente spento e limite noto della pagina ricaricata durante l'attesa; verificare che i comandi documentati funzionino così come sono scritti
- [x] 7.2 Aggiornare la sezione "Comandi" di `CLAUDE.md` con avvio e test del backend e verificare che i comandi coincidano con quelli del README

## 8. Verifica d'integrazione

- [x] 8.1 Avviare il backend in locale con PostgreSQL in Docker e verificare da `/docs` il giro completo: creare una chat, inviare un messaggio con l'agente spento (messaggio `errore` con `agente_non_raggiungibile`), rileggere la chat, eliminarla
- [x] 8.2 Avviare il servizio dell'agente di `feature/agente` in locale (`uvicorn api.app:app --port 8001`, con `AGENTE_URL` puntato lì) con LM Studio spento e verificare che il backend salvi l'errore `modello_non_raggiungibile` con il messaggio dell'agente; se LM Studio è disponibile, verificare anche una risposta reale con fonti e strumenti
- [x] 8.3 Riavviare backend e PostgreSQL (container con volume) e verificare che le chat create siano ancora presenti

## Workflow follow-up

- Confermare ad Alberto il contratto 2 (design D11).
- Aprire la PR `feature/app-backend` → `feature/app`, farla rivedere da un collega e poi portare `feature/app` su `dev` (primo traguardo).
- Archiviare il change con `/openspec-archive-change` dopo il merge su `dev`.
