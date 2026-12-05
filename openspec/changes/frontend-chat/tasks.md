# Tasks

## 1. Preparazione

- [x] 1.1 Creare `app/frontend/` con `tests/__init__.py` (come `app/backend/`) e `requirements.txt` con le versioni di design D8; creare l'ambiente virtuale con Python 3.14 e verificare che `python -c "import streamlit, httpx"` non dia errori

## 2. Configurazione e client del backend

- [x] 2.1 Scrivere i test di `configurazione.py` (predefiniti `http://backend:8000` e `640`, valori da ambiente, barra finale tolta dall'URL), poi implementarlo e verificare che `pytest tests/test_configurazione.py` passi
- [x] 2.2 Aggiungere `BACKEND_URL` e `BACKEND_TIMEOUT` in fondo a `.env.example`, nella sezione dell'Applicazione, e verificare che i nomi coincidano con quelli letti dal codice
- [x] 2.3 Scrivere i test di `ClienteBackend` con `httpx.MockTransport` (URL, metodi e corpi delle cinque chiamate, timeout, errori della tabella di design D4), poi implementare `backend.py` e verificare che `pytest tests/test_backend.py` passi

## 3. Pagina Streamlit

- [x] 3.1 Scrivere `BackendFinto` in `tests/finti.py` con gli stessi metodi pubblici di `ClienteBackend` (verificato da un test) e la possibilità di simulare il backend spento o un errore 503
- [x] 3.2 Scrivere i test `AppTest` per barra laterale ed eliminazione: elenco nell'ordine del backend, conversazione aperta evidenziata, "Nuova conversazione" che crea e apre, apertura di una conversazione, eliminazione (anche di quella aperta); poi implementare questa parte di `app.py` e verificare che i test passino
- [x] 3.3 Scrivere i test `AppTest` per i messaggi: utente e agente distinguibili, Markdown, HTML non eseguito (nessun `unsafe_allow_html`), fonti sotto la risposta e sezione assente senza fonti, riquadro degli strumenti, messaggio `errore` mostrato come errore; poi implementare il disegno dei messaggi (design D5) e verificare che i test passino
- [x] 3.4 Scrivere i test `AppTest` per l'invio: primo messaggio senza conversazione aperta (crea e invia), invio in una conversazione aperta, comandi disattivati al momento della chiamata (finto che registra lo stato), comandi riattivati alla fine; poi implementare l'attesa bloccante in due esecuzioni (design D3) e verificare che i test passino
- [x] 3.5 Scrivere i test `AppTest` per gli errori: backend spento all'apertura, 503 durante l'invio, conversazione aperta non più esistente, nessun traceback nella pagina; poi implementare la gestione con `st.error` e verificare che i test passino
- [x] 3.6 Eseguire l'intera suite con `python -m pytest` dalla cartella `app/frontend/` e verificare che passi senza backend e senza rete

## 4. Documentazione

- [x] 4.1 Aggiornare `app/README.md` con il frontend: struttura, configurazione, avvio locale con `streamlit run app.py` insieme al backend, test; verificare che i comandi documentati funzionino così come sono scritti

## 5. Verifica d'integrazione

- [x] 5.1 Avviare in locale PostgreSQL (Docker), il backend e il frontend, e con `AppTest` puntato al backend vero verificare il giro completo: nuova conversazione, invio con l'agente spento (messaggio di errore nella chat), rilettura, eliminazione
- [ ] 5.2 Prova manuale nel browser da parte dell'utente: aspetto delle due colonne, Markdown, tasto Invio, comandi disattivati durante l'attesa, avviso con il backend spento

## Workflow follow-up

- Comunicare al gruppo l'uso di Streamlit per il frontend (libreria nuova, frontend a tecnologia libera).
- Aprire la PR `feature/app-frontend` → `feature/app`.
- Archiviare il change dopo il merge di `feature/app` su `dev`.
