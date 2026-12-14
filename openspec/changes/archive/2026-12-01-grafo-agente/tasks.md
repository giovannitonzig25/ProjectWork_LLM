# Tasks

## 1. Preparazione

- [x] 1.1 Verificare sul pacchetto installato le API di `langchain-mcp-adapters` 0.3.2 usate in design D8 (`MultiServerMCPClient.session(nome)`, `load_mcp_tools(session)`) e la forma del valore restituito da uno strumento MCP con `fastmcp` 3.4.11, con un breve script sul server `prodotti` e il catalogo di prova; annotare in `design.md` le differenze rispetto a D5/D8
- [x] 1.2 Creare `agente/grafo/` (con `__init__.py`), `agente/config/ambito.txt` (testo dell'ambito: prodotti confezionati, valori nutrizionali, Nutri-Score, allergeni, educazione alimentare dalle linee guida CREA; fuori ambito: medicina, diete per patologie, temi non alimentari) e `agente/config/mcp_server.json` con il server `prodotti`; verificare che `pytest` continui a passare (60 test)
- [x] 1.3 Implementare `grafo/configurazione.py` (variabili `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODELLO` obbligatoria, `LLM_TEMPERATURA`, `LLM_TIMEOUT`, `LLM_REASONING_ROUTER`, `MAX_PASSI`, `MCP_CONFIG`, `AMBITO_PATH`, `NOME_STRUMENTO_RICERCA`) e aggiungere le voci a `.env.example`; test che verificano i default e l'errore sulla variabile del modello mancante
- [x] 1.4 Aggiornare `docs/agente.md` (stato del passo 2, diario: preparazione completata, esito della verifica 1.1)

## 2. Controllo delle citazioni

- [x] 2.1 Implementare `grafo/citazioni.py` (estrazione con la regex di D6, verifica rispetto ai passaggi, nota per le sconosciute, fonti verificate in ordine e senza duplicati) e `tests/test_citazioni.py` con un test per ogni scenario della spec `controllo-citazioni`; verificare con `pytest tests/test_citazioni.py`
- [x] 2.2 Aggiornare `docs/agente.md` (diario: controllo delle citazioni completato)

## 3. Prompt e grafo

- [x] 3.1 Scrivere `grafo/prompt.py`: system prompt dell'agente con tutte le regole della spec `ciclo-agente`, prompt del router che include il testo dell'ambito e chiede `in_ambito` in caso di dubbio, testi fissi di rifiuto e di limite raggiunto; test che verifica la presenza di ciascuna regola nel system prompt
- [x] 3.2 Scrivere `tests/finti.py` con il modello finto di design D10 e gli strumenti finti (`cerca_linee_guida` conforme al contratto 1, uno strumento che solleva eccezione); verificare che sia importabile da un test minimo
- [x] 3.3 Implementare in `grafo/grafo.py` stato (D2), nodi `router`, `rifiuto`, `modello`, `strumenti`, `limite`, `controllo_finale`, archi condizionali (D3) e `crea_grafo(modello, strumenti, config)`, con le righe di log di D11
- [x] 3.4 Scrivere `tests/test_router.py`: domanda in ambito (prosegue al modello, log con categoria e motivo), fuori ambito (rifiuto con motivo, modello mai invocato, nessuno strumento), output non valido (prosegue come in ambito, log), contesto degli ultimi messaggi passato al router; verificare con `pytest tests/test_router.py`
- [x] 3.5 Scrivere `tests/test_grafo.py` con modello finto: risposta senza strumenti; una chiamata a strumento; due strumenti in sequenza; strumento sconosciuto; strumento che fallisce; limite di passi (3 esecuzioni e messaggio di limite); i quattro casi della Lez. 8 p.24 (chiamata a strumento, citazione valida, citazione sconosciuta con nota, nessuna citazione); `strumenti_usati` con nome, argomenti, esito e durata; verificare con `pytest tests/test_grafo.py`
- [x] 3.6 Aggiornare `docs/agente.md` (diario: grafo e router completati, con il disegno finale del grafo)

## 4. MCP, modello e turno

- [x] 4.1 Implementare `grafo/strumenti_mcp.py` (D8): lettura di `mcp_server.json`, sostituzione di `python` con `sys.executable`, `cwd` sulla cartella `agente/`, una sessione per server per turno con `AsyncExitStack`, caricamento degli strumenti; test che carica `cerca_prodotto` e `verifica_allergeni` dal server reale con il catalogo di prova, e test con un comando inesistente che produce l'errore atteso
- [x] 4.2 Implementare `grafo/turno.py` (D9): validazione della cronologia, conversione dei messaggi, creazione del modello (D7) e degli strumenti se non passati, esecuzione del grafo con `recursion_limit`, traduzione degli errori nei codici della spec, risultato nel formato del contratto 2
- [x] 4.3 Scrivere `tests/test_turno.py`: cronologia vuota o con l'ultimo messaggio dell'assistente → `richiesta_non_valida`; modello non configurato → errore che nomina la variabile; modello finto che solleva `APIConnectionError` → `modello_non_raggiungibile`; server MCP non avviabile → `strumenti_non_disponibili`; turno completo con modello finto e server `prodotti` reale (Baiocchi e frutta a guscio) → `strumenti` con `cerca_prodotto` e `verifica_allergeni`; due turni consecutivi indipendenti; verificare con `pytest tests/test_turno.py`
- [x] 4.4 Prova manuale con LM Studio **spento**: `python -m grafo.prova "Che Nutri-Score ha l'Oreo?"` deve stampare l'errore `modello_non_raggiungibile` senza traceback e terminare
- [x] 4.5 Aggiornare `docs/agente.md` (diario: MCP e turno completati, comportamento senza modello)

## 5. Prova reale, documentazione e integrazione

- [x] 5.1 Implementare `grafo/prova.py`: legge una domanda (o più turni) da riga di comando, esegue `esegui_turno`, stampa risposta, fonti e strumenti in modo leggibile; verificare il comando di 4.4 e `--help`
- [x] 5.2 Aggiornare il **contratto 2** in `docs/contratti.md` con il formato concreto di ingresso (`messaggi` con `ruolo` e `contenuto`) e uscita (`risposta`, `fonti`, `strumenti`, `errore` con `codice` e `messaggio`), con un esempio preso dall'output reale del test di turno completo; stato "proposta"
- [x] 5.3 Aggiornare `agente/README.md` (struttura di `grafo/` e `config/`, variabili del modello, comando di prova, comportamento senza modello) e la sezione "Comandi" di `CLAUDE.md`; verificare i comandi così come scritti
- [x] 5.4 Eseguire l'intera suite con `python -m pytest` da `agente/` senza LM Studio né rete e verificare che passi
- [x] 5.5 Aggiornare `docs/agente.md` (passo 2 completato, decisioni emerse in implementazione, cosa manca), commit su `feature/agente-grafo`, merge in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Quando verrà scelto il modello: eseguire `python -m grafo.prova` sui casi di prova della Spec §6.2 con LM Studio acceso, tarare `MAX_PASSI` e `config/ambito.txt` e registrare gli esiti in `docs/agente.md`.
- Archiviare il change dopo il merge in `feature/agente`.
- Passo successivo: change `api-agente` (FastAPI `/chat` e `/health`, sessioni MCP aperte all'avvio, Dockerfile).
