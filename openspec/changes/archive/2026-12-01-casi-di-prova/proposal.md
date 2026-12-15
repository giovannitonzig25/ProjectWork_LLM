# Proposal

## Why

La specifica chiede almeno un caso di prova per ognuna delle 7 tipologie, e per ognuno vanno registrati richiesta, strumenti invocati, risposta ed esito (Spec §6.2). Questi dati sono la base del rapporto di valutazione e della presentazione.

Oggi le prove si fanno a mano con `grafo.prova`, oppure con lo script della gara, che però sta fuori dal repository (`gara_modelli.py`). Quello script non stabilisce l'esito e non produce la tabella. Ogni modifica al prompt o al modello (regola dei file "caldi") richiede di rifare i casi di prova: serve un comando ripetibile, versionato e spiegabile.

## What Changes

- Nuovo pacchetto `agente/casi_di_prova/`:
  - **`casi.json`**: i casi, con la tipologia della Spec §6.2, i messaggi dell'utente (anche più turni) e le **attese verificabili dal codice**:
    - categoria del router;
    - strumenti che devono, o non devono, essere chiamati;
    - codice di errore;
    - strumenti necessari per eseguire il caso.
  - **Comando** `python -m casi_di_prova.esegui`: esegue ogni caso con `esegui_turno` (modello reale e server MCP configurati), confronta il risultato con le attese e scrive:
    - una **tabella Markdown** con tipologia, richiesta, strumenti invocati con argomenti, risposta abbreviata, esito, controlli falliti, durata e una colonna "note" vuota per il giudizio sul testo;
    - un file **JSONL** con le risposte complete.
- **Esiti possibili**:
  - `superato`;
  - `non superato`, con l'elenco dei controlli falliti;
  - `non eseguito`, quando uno strumento richiesto manca, come `cerca_linee_guida` finché il Retrieval non ha il suo server.
- **Casi iniziali**:
  - le 7 tipologie della specifica. I casi "documenti", "senza evidenze" e la parte del caso combinato sulle linee guida restano `non eseguito` finché non arriva il server del Retrieval;
  - i casi aggiunti finora: troppe corrispondenze, prodotto nominato senza codice, più prodotti con lo stesso nome;
  - il prodotto "non verificabile", quando il change `catalogo-codici-extra` l'avrà aggiunto.
- `gara_modelli.py` (fuori dal repository) diventa superfluo.

## Capabilities

### New Capabilities
- `casi-di-prova`: definizione dei casi con attese verificabili, esecuzione ripetibile con il modello reale, calcolo dell'esito e tabella dei risultati per il rapporto di valutazione.

### Modified Capabilities
Nessuna.

## Impact

- **Codice nuovo**: `agente/casi_di_prova/` (`casi.json`, `esegui.py`, `valuta.py`) e i test in `agente/tests/test_casi_di_prova.py`. I test usano il modello finto e non richiedono LM Studio.
- **Risultati**: `agente/casi_di_prova/risultati/` contiene file Markdown e JSONL con data e nome del modello. Si versionano solo quelli citati nel rapporto di valutazione.
- **Durata**: con Gemma 4 E4B su CPU, circa 15–25 minuti per tutti i casi.
- **Contratti**: nessuna modifica.
- **Altre parti**: il Retrieval potrà aggiungere i suoi casi a `casi.json`. I casi che richiedono `cerca_linee_guida` partono da soli quando il suo server compare in `config/mcp_server.json`.
