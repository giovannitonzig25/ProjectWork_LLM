# Tasks

## 1. Casi e valutazione (senza servizi)

- [x] 1.1 Creare `agente/casi_di_prova/__init__.py` e `casi.json` con i casi iniziali del design (Decisione 6), escluso `dati_non_verificabile`. Verifica: il file si carica e copre le 7 tipologie (test del task 1.2)
- [x] 1.2 Creare `agente/casi_di_prova/valuta.py` con `carica_casi` (validazione: tipologia nota, messaggi non vuoti, campi di `attese` noti; errore con id e campo) e `valuta(caso, risultato, categoria_router)` (Decisione 2). Test in `tests/test_casi_di_prova.py`:
  - copertura delle 7 tipologie in `casi.json`;
  - caso malformato con un messaggio che indica id e campo;
  - strumento atteso non chiamato → `non superato`, con lo strumento nei controlli falliti;
  - argomenti attesi presenti o assenti;
  - errore atteso e inatteso;
  - router fuori ambito e nessuno strumento → `superato`;
  - router mancante con controllo dichiarato → `non superato`.
- [x] 1.3 Aggiungere a `valuta.py` `tabella_markdown(righe, intestazione)` (Decisione 5). Test: intestazione con modello, data e riepilogo dei tre esiti; risposta troncata a 300 caratteri senza a capo; caratteri `|` nel testo neutralizzati, così la tabella resta valida

## 2. Comando

- [x] 2.1 Creare `agente/casi_di_prova/esegui.py` (`python -m casi_di_prova.esegui`), con:
  - sessioni MCP aperte una volta;
  - casi `non eseguito` quando manca uno strumento in `richiede`, senza chiamare il modello;
  - casi a più turni come conversazione;
  - router letto dal log (Decisione 3);
  - file `.md` e `.jsonl` in `casi_di_prova/risultati/`;
  - opzioni `--solo` e `--casi`.

  Test con il modello finto e strumenti finti (funzione del turno e strumenti iniettabili):
  - caso `non eseguito` senza chiamate al modello;
  - caso a due turni con la cronologia corretta;
  - errore del modello → `non superato`, e il comando prosegue;
  - file scritti con il riepilogo;
  - formato della riga di log del router ancora leggibile.
- [x] 2.2 Eseguire `python -m pytest` da `agente/` e verificare che passino tutti i test

## 3. Esecuzione reale e documentazione

- [x] 3.1 Con LM Studio e Gemma 4 E4B, eseguire `python -m casi_di_prova.esegui` su tutti i casi. Verifica: i casi che richiedono `cerca_linee_guida` sono `non eseguito`; gli altri hanno un esito coerente con le prove del 01/12/2026 (gara 7/7 e prove di D20). Versionare la tabella prodotta, che serve al rapporto, e annotare eventuali differenze
- [x] 3.2 Aggiornare:
  - `agente/README.md`: sezione "Casi di prova" con il comando, le opzioni, il formato di `casi.json` e come aggiungere un caso;
  - `CLAUDE.md`, sezione Comandi: la voce «esecuzione dei casi di prova»;
  - `docs/agente.md`: diario, compito #8 della tabella "Da fare", e la nota che `gara_modelli.py` è superato.

  Verificare i comandi così come scritti
- [x] 3.3 Commit su `feature/agente-casi`, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Aggiungere il caso `dati_non_verificabile` quando il change `catalogo-codici-extra` avrà aggiunto il prodotto.
- Archiviare il change dopo il merge.
