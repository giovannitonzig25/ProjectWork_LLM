# Tasks

## 1. Base di partenza con il modello reale

- [x] 1.1 Con LM Studio e Gemma 4 E4B caricato (contesto 8192), lanciare da `agente/` `python -m grafo.prova` con ciascuna delle 3 domande del design (Decisione 5), **prima** di modificare qualsiasi file. Annotare per ciascuna strumenti chiamati, esito e tempo. Verifica: il difetto (codice chiesto all'utente o catena incompleta) è riprodotto su almeno una domanda. Se non si riproduce mai, fermarsi e riparlarne con l'utente

## 2. Prompt e descrizione dello strumento

- [x] 2.1 In `grafo/prompt.py` aggiungere alla sezione "Uso degli strumenti" la procedura per i prodotti nominati senza codice (design, Decisioni 1 e 2) e sostituire nella sezione "Dialogo" la regola sull'ambiguità con la definizione stretta (Decisione 3), unendo la regola su `troppi_risultati`. In `tests/test_prompt.py` aggiungere le regole "prima `cerca_prodotto`", "non chiedere né inventare il codice", "più prodotti: tutti", "nome senza codice non è ambiguo" e aggiornare il frammento della regola sul chiarimento. Verificare con `python -m pytest tests/test_prompt.py`
- [x] 2.2 In `mcp_prodotti/server.py` aggiungere a `DESCRIZIONE_VERIFICA` la frase su come ricavare il codice con `cerca_prodotto` (Decisione 4). In `tests/test_server_mcp.py` verificare che la descrizione ricevuta dal client MCP contenga il rimando a `cerca_prodotto`. Verificare con `python -m pytest tests/test_server_mcp.py`
- [x] 2.3 Eseguire l'intera suite con `python -m pytest` da `agente/` e verificare che passi (173 test più i nuovi)

## 3. Prove dopo la modifica

- [x] 3.1 Ripetere le 3 domande del task 1.1 con `python -m grafo.prova` e annotare strumenti, esito e tempo. Verifica: criterio di successo del design (catena senza chiedere il codice almeno su 2 domande su 3, compresa la prima). Se il limite di passi viene raggiunto, provare con `MAX_PASSI` più alto da ambiente e annotarlo. Se il criterio non è raggiunto, fermarsi e riparlarne con l'utente (alternativa C)
- [x] 3.2 Eseguire i 7 casi della gara con `gara_modelli.py` (dalla cartella `agente/`: `python ..\..\gara_modelli.py <file>.jsonl`, con `LLM_MODELLO` impostata). Verifica: nessun peggioramento rispetto al 7/7 di D17, in particolare sui casi "ambiguo" e "troppi"

## 4. Documentazione

- [x] 4.1 Aggiornare `docs/agente.md`:
  - voce di diario con il confronto prima e dopo (tabella con le 3 domande e i 7 casi: strumenti, esito, tempi);
  - nuova decisione numerata con la motivazione e le alternative C e D;
  - compito #13 della tabella "Da fare" (parte prompt);
  - limiti noti residui.

  Verifica: la tabella riporta i numeri delle prove 1.1, 3.1 e 3.2
- [x] 4.2 Commit su un branch `feature/agente-prompt` creato da `feature/agente`, con Conventional Commits, poi merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Archiviare il change con `/openspec-archive-change` dopo il merge in `feature/agente`.
