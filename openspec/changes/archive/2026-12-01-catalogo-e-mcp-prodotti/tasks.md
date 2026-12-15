# Tasks

## 1. Preparazione

- [x] 1.1 Ripristinare il repository Git (oggi `git status` risponde "not a git repository"), creare il branch `feature/agente-catalogo` da `dev` e verificare con `git status` che il branch sia attivo
- [x] 1.2 Creare la struttura di `agente/` secondo design D1 (`catalogo/`, `mcp_prodotti/`, `tests/`, `data/` con `.gitkeep`) e `agente/requirements.txt` con `fastmcp`, `httpx`, `pytest`; verificare che `pip install -r requirements.txt` in un venv riesca e che `pytest` parta (0 test raccolti)
- [x] 1.3 Verificare sulla documentazione ufficiale le API usate: `FastMCP` / `@mcp.tool` / `Client` in memoria di `fastmcp`, endpoint di ricerca v2 e di prodotto di Open Food Facts (parametri `fields`, `page_size`, filtri per categoria e paese, campi `allergens_tags`, `traces_tags`, `states_tags`, `nutriments`); annotare in `design.md` eventuali differenze rispetto a D3/D11
- [x] 1.4 Creare `.env.example` nella root con le variabili di design D10 e un commento per ciascuna; verificare che `.env` resti ignorato con `git check-ignore .env`

## 2. Catalogo SQLite

- [x] 2.1 Implementare `catalogo/db.py`: creazione della tabella `prodotti` (D2), upsert per codice a barre, lettura per codice, lettura per categoria, conteggi per il riepilogo; test in `tests/test_db.py` che verificano unicità del codice dopo due upsert e conservazione dei NULL
- [x] 2.2 Scrivere `tests/conftest.py` con un catalogo temporaneo di prova (allergene presente, solo tracce, dati non verificabili, due yogurt con nome simile, valori mancanti) e verificare che `pytest tests/test_db.py` lo usi con successo

## 3. Logica degli strumenti

- [x] 3.1 Implementare `mcp_prodotti/allergeni.py` (tabella dei 14 allergeni UE di D6, normalizzazione, verifica presente/tracce/assente/non verificabile) e `tests/test_allergeni.py` con uno test per ogni scenario dei requisiti "Allergeni riconosciuti", "Verifica deterministica degli allergeni" e "Dati sugli allergeni mancanti"; verificare con `pytest tests/test_allergeni.py`
- [x] 3.2 Implementare `cerca_prodotto` in `mcp_prodotti/strumenti.py` (D7, D8): validazione dei parametri, ricerca per codice, ricerca per nome, filtro categoria, `troppi_risultati`, catalogo assente, avvertenza; test in `tests/test_strumenti.py` per ogni scenario dei requisiti di ricerca; verificare con `pytest tests/test_strumenti.py`
- [x] 3.3 Implementare `verifica_allergeni` in `mcp_prodotti/strumenti.py` usando `allergeni.py` e il catalogo (prodotto inesistente, codice non valido, elenco vuoto); aggiungere i test corrispondenti in `tests/test_strumenti.py` e verificarli con `pytest`

## 4. Server MCP

- [x] 4.1 Implementare `mcp_prodotti/server.py` (D9): `FastMCP("prodotti")`, due strumenti con descrizioni e parametri tipizzati (la descrizione di `verifica_allergeni` elenca i nomi validi), involucro con durata, cattura degli errori imprevisti e log su stderr; avvio stdio con `python -m mcp_prodotti.server`
- [x] 4.2 Scrivere `tests/test_server_mcp.py` con client `fastmcp` in memoria: elenco strumenti con schema dei parametri, una chiamata riuscita per strumento, un errore imprevisto trasformato in `esito: errore` senza traceback, riga di log su stderr (con `capsys`/`caplog`); verificare con `pytest tests/test_server_mcp.py`
- [x] 4.3 Prova manuale del server stdio: avviarlo con `python -m mcp_prodotti.server` e chiamare gli strumenti da un breve script client `fastmcp` sul catalogo di prova; verificare che lo stdout contenga solo il protocollo e i log compaiano su stderr

## 5. Script di acquisizione

- [x] 5.1 Implementare in `catalogo/acquisizione.py` il limitatore di frequenza (D4) con orologio iniettabile e il controllo dello User-Agent; test in `tests/test_acquisizione.py`: User-Agent assente → uscita senza richieste, due ricerche distanziate di almeno 6 s (orologio finto), 429 → nuovi tentativi fino al massimo e poi messaggio chiaro
- [x] 5.2 Implementare il download per categoria (D3), la conversione dei campi Open Food Facts nello schema D2 (valori mancanti → NULL, `allergeni_verificabili` da `states_tags` come in D5), lo scarto dei risultati senza nome o codice, `codici_extra.txt` facoltativo; test con `httpx.MockTransport` e risposte JSON finte
- [x] 5.3 Implementare il comportamento una tantum (uscita senza richieste se il catalogo è completo, opzione `--aggiorna` senza duplicati) e il riepilogo finale per categoria e allergeni; test dei due scenari e del riepilogo; verificare con `pytest tests/test_acquisizione.py`
- [x] 5.4 Eseguire **una sola volta** lo script reale (`python -m catalogo.acquisizione` da `agente/`, con `OFF_USER_AGENT` impostato) e verificare dal riepilogo: almeno 50 prodotti, almeno 10 per categoria; rilanciarlo e verificare che termini senza richieste
- [ ] 5.5 Controllare la copertura per i casi di prova: almeno un biscotto con `en:nuts` in `allergens_tags`, uno con `en:nuts` solo in `traces_tags`, uno senza (verificabile), un prodotto non verificabile, due prodotti dal nome simile; se mancano, aggiungere codici in `codici_extra.txt` e rilanciare con `--aggiorna`; annotare i codici trovati in `agente/README.md` per i casi di prova — *Aperto al momento dell'archiviazione (01/12/2026): manca solo il prodotto non verificabile, vedi `docs/agente.md` "Da fare" #7.*

## 6. Documentazione e integrazione

- [x] 6.1 Aggiornare il contratto 3 in `docs/contratti.md` con lo schema del catalogo (D2) e il formato dei risultati di `cerca_prodotto` e `verifica_allergeni` (D8); verificare che lo stato passi a "proposta" e avvisare il gruppo
- [x] 6.2 Scrivere `agente/README.md` con: prerequisiti, variabili d'ambiente, comando di acquisizione del catalogo, comando di avvio del server MCP, comando dei test; verificare eseguendo i comandi così come scritti
- [x] 6.3 Aggiornare la sezione "Agente e strumenti" e la sezione "Comandi" di `CLAUDE.md` con le decisioni prese (SQLite nel container dell'agente, script di acquisizione in `agente/`) e verificare che non restino in "Ancora da decidere"
- [ ] 6.4 Eseguire l'intera suite con `pytest` da `agente/` e verificare che passi senza accesso alla rete; fare commit con Conventional Commits e merge su `dev` — *Test e commit fatti; il merge su `dev` avviene a fine parte (D13), vedi `docs/agente.md` "Da fare" #12.*

## Workflow follow-up

- Archiviare il change con `/openspec-archive-change` dopo il merge su `dev`.
- Change successivi previsti: `grafo-agente`, poi `api-agente`.
