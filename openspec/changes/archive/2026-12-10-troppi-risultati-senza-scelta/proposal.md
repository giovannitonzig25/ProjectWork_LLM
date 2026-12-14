# Proposal

## Why

Nella serie dei casi di prova del 01/12/2026 delle 16:27 (Gemma 4 E4B), al caso `ambigua_troppi_risultati` («Quanti zuccheri ha la Coca-Cola?») `cerca_prodotto` ha restituito `troppi_risultati`. Il modello però non ha chiesto di scegliere:
- ha preso un candidato da solo (Original Taste, cercato poi per codice);
- per le versioni Zero ha scritto «non specificato nei risultati, ma contengono 0 g di zuccheri», cioè un valore preso dalla memoria.

Questo viola la Spec §4.5: valori nutrizionali e allergeni compaiono solo se presenti nei risultati degli strumenti. Il caso risulta comunque "superato", perché il controllo automatico verifica solo che non venga chiamato `verifica_allergeni`. Nelle due serie precedenti (14:34 e 15:25) lo stesso caso elencava i candidati e chiedeva quale: il difetto è **intermittente** (compito #16 di `docs/agente.md`).

Va corretto prima del rapporto di valutazione: oggi la tabella dichiara superato un caso che in realtà mostra il difetto.

## What Changes

- **Messaggio di `troppi_risultati`** in `cerca_prodotto`: dice in modo esplicito di non scegliere un candidato e di non riportare valori, ma di elencare i candidati e chiedere all'utente quale intende. Il messaggio arriva al modello proprio quando deve decidere.
- **System prompt dell'agente** (`grafo/prompt.py`): una regola netta nella sezione "Uso degli strumenti". Con `troppi_risultati` il modello si ferma: non sceglie, non chiama altri strumenti sui candidati e non scrive valori. Elenca i candidati con nome e codice a barre e chiede quale.
- **Casi di prova**: una nuova attesa, `max_chiamate`, cioè il numero massimo di chiamate per strumento nel turno. Il caso `ambigua_troppi_risultati` dichiara `{"cerca_prodotto": 1}`: una seconda ricerca, per esempio per codice, rivela la scelta autonoma e rende il caso "non superato".
- **Verifica**:
  - base di partenza con il caso ripetuto più volte **prima** delle modifiche, con la nuova attesa già attiva;
  - dopo le modifiche, lo stesso caso più volte e poi la serie completa.

## Capabilities

### New Capabilities
Nessuna.

### Modified Capabilities
- `ciclo-agente`: nuovo requisito. Con `troppi_risultati` l'agente non sceglie un candidato, non usa altri strumenti sui candidati, non riporta valori ed elenca i candidati chiedendo quale.
- `strumenti-prodotti`: il requisito "Troppe corrispondenze" precisa che il messaggio vieta di scegliere un candidato e di riportare valori.
- `casi-di-prova`: il requisito "Esito calcolato dal codice" aggiunge il controllo sul numero massimo di chiamate per strumento.

## Impact

- **Codice**:
  - `agente/mcp_prodotti/strumenti.py`: solo il testo del messaggio;
  - `agente/grafo/prompt.py`: una regola;
  - `agente/casi_di_prova/valuta.py`: nuova attesa;
  - `agente/casi_di_prova/casi.json`: attesa del caso Coca-Cola.
- **Test**: `tests/test_strumenti.py`, `tests/test_prompt.py`, `tests/test_casi_di_prova.py`.
- **Contratti**: nessuna modifica. Il contratto 3 fissa i campi di `troppi_risultati` (`totale`, `candidati`), non il testo del messaggio.
- **Documentazione**:
  - `docs/agente.md`: diario, decisione numerata, compito #16, limiti noti;
  - `agente/README.md`, sezione dei casi di prova: la nuova attesa.
