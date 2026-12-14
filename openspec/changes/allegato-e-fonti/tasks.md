# Tasks

## 1. Backend: allegato salvato e restituito

- [ ] 1.1 Scrivere i test di `ClienteAgente._leggi` (allegato valido copiato; assente, `null` o malformato → `null` con la risposta salvata; esiti di errore con `allegato` `null`), poi implementarli in `agente.py` (design D2) e verificare che `pytest tests/test_agente.py` passi
- [ ] 1.2 Aggiungere la colonna `allegato jsonb` allo schema e la riga `ALTER TABLE messaggi ADD COLUMN IF NOT EXISTS allegato jsonb`, salvarla in `aggiungi_risposta` e restituirla con i messaggi (design D1); aggiornare `ArchivioFinto` e i test di `test_db.py`, compreso il database creato prima della colonna (su PostgreSQL reale con `TEST_DATABASE_URL`)
- [ ] 1.3 Aggiungere il modello `Allegato` e il campo `Messaggio.allegato` in `schemi.py` (design D3); test dell'API: allegato nella risposta all'invio e nella lettura, cronologia verso l'agente senza allegato
- [ ] 1.4 Eseguire `python -m pytest` dalla cartella `app/backend/` e verificare che passi senza servizi

## 2. Frontend: download e titolo della direttiva

- [ ] 2.1 Scrivere i test di `riga_fonte` con il titolo della direttiva (numero intero e testo, titolo assente o `null`), poi implementarlo (design D5)
- [ ] 2.2 Scrivere i test `AppTest` per l'allegato (pulsante con nome e byte giusti, nessun pulsante senza allegato, avviso con base64 non valido, pulsante disattivato durante l'attesa), poi implementare il pulsante (design D4)
- [ ] 2.3 Eseguire `python -m pytest` dalla cartella `app/frontend/` e verificare che passi senza backend

## 3. Compose e README

- [ ] 3.1 Aggiungere al servizio `agente` di `docker-compose.yml` `QDRANT_URL`, `EMBEDDING_BASE_URL` e `depends_on: [qdrant]` (design D6) e verificare con `docker compose config` che i valori nel container siano quelli del compose
- [ ] 3.2 Aggiornare `app/README.md`: prerequisiti dell'avvio (modello di embedding, ingestion dall'host una volta, rimando a `retrieval/README.md`), allegato e titolo della direttiva nella descrizione del frontend e dell'API

## 4. Prova con il sistema reale

- [ ] 4.1 Con il sistema avviato (backend e frontend ricostruiti, agente di `feature/agente`) e un volume `chat_postgres` già esistente, verificare che il backend aggiunga la colonna, che le vecchie conversazioni si aprano e che una richiesta di piano alimentare mostri il pulsante e scarichi un PDF leggibile
