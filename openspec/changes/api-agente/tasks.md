# Tasks

## 1. Dipendenze e configurazione

- [x] 1.1 Fissare in `agente/requirements.txt` le versioni di `fastapi` e `uvicorn` già presenti nel venv (righe aggiunte in fondo). Verificare con `pip install -r requirements.txt` senza cambi di versione per `fastmcp`, `mcp` e `langchain-mcp-adapters`
- [x] 1.2 In `grafo/configurazione.py` aggiungere `turno_timeout` (`TURNO_TIMEOUT`, default 600) e `health_timeout` (`HEALTH_TIMEOUT`, default 5), e portare a 300 il default di `LLM_TIMEOUT`. Aggiornare `.env.example`, sezione Agente, con commenti. Verificare con nuovi casi in `tests/test_configurazione.py` (default e valori letti dall'ambiente)

## 2. Limite di tempo del turno (ciclo-agente)

- [x] 2.1 In `grafo/turno.py` avvolgere l'esecuzione in `asyncio.wait_for(..., config.turno_timeout)` e intercettare `TimeoutError` con il nuovo codice `tempo_scaduto` e il suo messaggio in `MESSAGGI_ERRORE`. Il limite copre anche l'apertura delle sessioni quando `strumenti` non è passato. Verificare con un test in `tests/test_turno.py`: modello finto lento e `TURNO_TIMEOUT` molto basso → `errore.codice` = `tempo_scaduto`, `risposta` vuota, nessun traceback
- [x] 2.2 Eseguire `python -m pytest` da `agente/` e verificare che i 126 test esistenti più i nuovi passino

## 3. Gestore delle sessioni MCP

- [x] 3.1 Creare `agente/api/__init__.py` e `agente/api/sessioni.py`. Il gestore apre `strumenti_mcp(config)` in un task di fondo, con un evento "pronto" e un evento di arresto (design, Decisione 3), e offre: `apri()`, `strumenti_pronti()` (riapre se chiuso, con `asyncio.Lock`, e solleva `StrumentiNonDisponibili`), `chiudi()` e lo stato per `/health` (aperto, nomi degli strumenti, ultimo errore)
- [x] 3.2 Test in `tests/test_sessioni.py` con il server `prodotti` reale, come già fa `test_strumenti_mcp.py`. Verificare questi casi:
  - apertura e nomi `cerca_prodotto` / `verifica_allergeni`;
  - due chiamate a `strumenti_pronti()` senza riavviare il server;
  - un server inesistente porta allo stato chiuso, con un messaggio e `StrumentiNonDisponibili`;
  - riapertura riuscita dopo aver corretto la configurazione;
  - `chiudi()` termina senza l'errore "cancel scope in a different task"

## 4. Stato del servizio (`/health`)

- [x] 4.1 Creare `agente/api/stato.py` con tre funzioni:
  - controllo del modello: `GET {LLM_BASE_URL}/models` con `httpx` e `HEALTH_TIMEOUT`, che cerca `LLM_MODELLO` nell'elenco;
  - controllo del catalogo: `apri_in_lettura` più `conteggi` e `catalogo_completo`; con `CatalogoAssente` restituisce 0 prodotti senza creare il file;
  - composizione dello stato complessivo (`ok` / `degradato`) con messaggi in italiano.
- [x] 4.2 Test in `tests/test_stato.py` con `httpx.MockTransport` e cataloghi temporanei. Verificare questi casi:
  - modello presente;
  - modello assente dall'elenco, con un messaggio che lo nomina;
  - server spento o in timeout;
  - catalogo completo, incompleto e assente (file non creato);
  - `stato` è `ok` solo se tutti i componenti sono disponibili

## 5. Applicazione FastAPI

- [x] 5.1 Creare `agente/api/schemi.py` con i modelli pydantic del contratto 2: richiesta (`messaggi`, ciascuno con `ruolo: Literal["utente", "assistente"]` e `contenuto`), risposta (`risposta`, `fonti`, `strumenti`, `errore`) e stato. Servono a documentazione e validazione di base
- [x] 5.2 Creare `agente/api/app.py` con `crea_app(...)` (dipendenze iniettabili) e `app = crea_app()`. Contenuto:
  - lifespan che apre il gestore all'avvio senza bloccarsi se fallisce, e lo chiude allo spegnimento;
  - `POST /chat` → `esegui_turno(messaggi, strumenti=...)`, con `StrumentiNonDisponibili` tradotto in `strumenti_non_disponibili` e lo stato HTTP preso dalla tabella dei codici (design, Decisione 5);
  - gestore di `RequestValidationError` che restituisce 422 nel formato del contratto;
  - `GET /health`;
  - riga di log per richiesta (numero di messaggi, esito, `durata_ms`), log su stderr.
- [x] 5.3 Test in `tests/test_api.py` con `TestClient` e il grafo simulato (`tests/finti.py`, strumenti finti). Verificare questi casi:
  - turno riuscito → 200;
  - richiesta fuori ambito → 200 con `errore` nullo;
  - corpo senza `messaggi` e ultimo messaggio dell'assistente → 422 con `richiesta_non_valida` e nessuna chiamata al modello;
  - modello non raggiungibile → 503;
  - sessioni fallite all'avvio → 503 con `strumenti_non_disponibili` e `/health` degradato;
  - timeout → 504;
  - eccezione imprevista → 500 senza traceback nel corpo;
  - due richieste con cronologie diverse sono indipendenti;
  - `/openapi.json` descrive `POST /chat` con gli schemi;
  - il log contiene la riga per richiesta senza il contenuto dei messaggi
- [x] 5.4 Prova manuale con LM Studio: da `agente/` lanciare `uvicorn api.app:app --port 8001`, chiamare `GET /health` e un `POST /chat` con la domanda dei Baiocchi e della frutta a guscio, e aprire `/docs`. Verificare che il turno riesca e che i server MCP non si riavviino al secondo turno (dal log)

## 6. Container dell'agente

- [x] 6.1 Creare `agente/api/avvio.py`: esegue `catalogo.acquisizione.main([])` dentro un `try` e, se il codice d'uscita non è 0 o c'è un'eccezione, scrive un avviso chiaro nel log; poi `uvicorn.run("api.app:app", host="0.0.0.0", port=8000)`. Verificare con un test che, con l'acquisizione simulata in errore, uvicorn viene comunque avviato (uvicorn finto)
- [x] 6.2 Creare `agente/Dockerfile` (base `python:3.14-slim`, contesto di build alla radice, `ENV` predefiniti per `LLM_BASE_URL`, `CATALOGO_DB_PATH=/dati/catalogo.db` e `PYTHONUNBUFFERED`, `EXPOSE 8000`, `CMD ["python", "-m", "api.avvio"]`) e `agente/Dockerfile.dockerignore`. Verificare con `docker build -f agente/Dockerfile .` dalla radice: l'immagine non deve contenere `.env`, `.venv` né `data/catalogo.db` (controllare con `docker run --rm <immagine> ls -a /app/agente`)
- [x] 6.3 Prova del container con un volume:
  - **primo avvio** con il volume vuoto (`docker run -v catalogo_agente:/dati --env-file .env -e LLM_MODELLO=...`): il catalogo viene creato e `/health` lo dà come completo. In alternativa, per non pesare sull'IP dell'aula, copiare il `catalogo.db` locale nel volume e verificare che lo script non faccia richieste;
  - **riavvio**: nessuna richiesta a Open Food Facts;
  - **senza `OFF_USER_AGENT`** con il volume vuoto: il servizio parte comunque e `/health` è degradato;
  - **con LM Studio acceso sull'host**: `/health` vede il modello tramite `host.docker.internal`.

## 7. Documentazione e contratto

- [x] 7.1 Aggiornare il contratto 2 in `docs/contratti.md` (design, Decisione 10) con:
  - `POST /chat` sulla porta 8000 della rete interna;
  - la tabella dei codici HTTP;
  - il codice `tempo_scaduto`;
  - i tempi: fino a 10 minuti, timeout del backend di almeno 620 s, attesa visibile;
  - il formato di `GET /health`.

  Verificare che l'esempio JSON corrisponda a una risposta reale del test 5.3
- [x] 7.2 Aggiornare `agente/README.md` con:
  - avvio locale del servizio;
  - variabili nuove (`TURNO_TIMEOUT`, `HEALTH_TIMEOUT`, `LLM_TIMEOUT`);
  - build e run del container;
  - comportamento al primo avvio (tempi, IP condiviso, copia di `catalogo.db` nel volume);
  - blocco del servizio `agente` proposto per il `docker-compose.yml` (build dalla radice, volume `catalogo_agente:/dati`, `extra_hosts` host-gateway, `env_file`, nessuna porta pubblicata).

  Aggiornare anche la sezione "Comandi" di `CLAUDE.md`. Verificare i comandi così come scritti
- [x] 7.3 Aggiornare `docs/agente.md`:
  - passo 3 in "Stato in breve";
  - voce di diario con le decisioni emerse in implementazione;
  - compiti #3–#6 della tabella "Da fare";
  - limiti noti (timeout con generazione che continua, primo avvio lento, `/models` con JIT).

## 8. Verifica d'insieme

- [x] 8.1 Eseguire l'intera suite con `python -m pytest` da `agente/`, senza LM Studio, rete o Docker, e verificare che passi. Poi commit su `feature/agente-api` con Conventional Commits, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Avvisare l'Applicazione del contratto 2 aggiornato (timeout del backend di almeno 620 s, codici HTTP, `/health`) e del blocco compose proposto.
- Archiviare il change con `/openspec-archive-change` dopo il merge in `feature/agente`.
