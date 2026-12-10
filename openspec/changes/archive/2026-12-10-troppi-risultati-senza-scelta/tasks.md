# Tasks

## 1. Attesa `max_chiamate` nei casi di prova

- [x] 1.1 Creare il branch `feature/agente-troppi-risultati` da `feature/agente`. Verifica: `git status` mostra il nuovo branch, pulito
- [x] 1.2 In `casi_di_prova/valuta.py` aggiungere l'attesa `max_chiamate` (design, decisione 2):
  - chiave ammessa in `ATTESE_NOTE`;
  - in `carica_casi`, validazione dei valori (interi ≥ 0), con un errore che nomina il caso;
  - in `valuta`, il controllo «troppe chiamate a X: al massimo N, ottenute M».

  In `tests/test_casi_di_prova.py` aggiungere i test degli scenari "Troppe chiamate allo stesso strumento" e "Chiamate entro il massimo", più quello di un valore non valido. Verifica: `python -m pytest tests/test_casi_di_prova.py`
- [x] 1.3 In `casi_di_prova/casi.json` aggiungere al caso `ambigua_troppi_risultati` l'attesa `"max_chiamate": {"cerca_prodotto": 1}`. Documentare la nuova attesa in `agente/README.md`, nella sezione "Casi di prova", nell'elenco delle `attese`. Verifica: `python -m pytest`, l'intera suite

## 2. Base di partenza

- [x] 2.1 Con E4B caricato in LM Studio, prima di toccare prompt e messaggio, lanciare 3 volte `python -m casi_di_prova.esegui --solo ambigua_troppi_risultati`. Registrare per ogni esecuzione l'esito automatico, le chiamate e la presenza di valori nella risposta. Se il difetto non compare in nessuna delle 3, fermarsi e riparlarne con l'utente. *Esito (10/12/2026, 12:09, 12:13, 12:17): 3/3 superati, una sola `cerca_prodotto`, nessun valore. Nella 1 e nella 3 però il modello indica un candidato come «il prodotto più generico», e la 3 chiude con «Se ti riferisci alla versione Original Taste, posso dirti che ha un contenuto di zuccheri». In tutto il difetto si è visto 1 volta su 6: è intermittente. L'utente ha deciso di correggere comunque, come prevenzione.*

## 3. Messaggio dello strumento e prompt

- [x] 3.1 In `mcp_prodotti/strumenti.py` sostituire il messaggio di `troppi_risultati` con il testo del design (decisione 1). In `tests/test_strumenti.py`, `test_troppe_corrispondenze` verifica che il messaggio contenga «Non scegliere un candidato» e «chiedi all'utente». Allineare la docstring di `cerca_prodotto` in `mcp_prodotti/server.py` se cita il vecchio comportamento. Verifica: `python -m pytest tests/test_strumenti.py tests/test_server_mcp.py`
- [x] 3.2 In `grafo/prompt.py` aggiungere la riga su `troppi_risultati` in "Uso degli strumenti", subito dopo la regola sull'esito `ok` (testo del design, decisione 1). In `tests/test_prompt.py` aggiungere a `REGOLE` le voci «troppi risultati: non scegliere» e «troppi risultati: niente valori». Verifica: `python -m pytest tests/test_prompt.py`, poi l'intera suite

## 4. Prove con il modello reale e documentazione

- [x] 4.1 Lanciare con E4B `--solo ambigua_troppi_risultati` 5 volte. Verifica: 5/5 superati e nessun valore nutrizionale nelle risposte, controllato leggendole nel file `.jsonl`. Se non passa, fermarsi e proporre all'utente il ripiego del design (risposta fissa nel grafo)
- [x] 4.2 Lanciare la serie completa, `python -m casi_di_prova.esegui`. Verifica: nessun caso peggiorato rispetto alla serie del 01/12/2026 delle 16:27; `combinato_allergeni` e `dati_nome_senza_codice` usano ancora gli strumenti su tutti i prodotti trovati
- [x] 4.3 Aggiornare `docs/agente.md`:
  - voce di diario con base di partenza e risultati;
  - decisione D22;
  - compito #16 chiuso;
  - nuovo compito per il controllo dei valori numerici a fine turno;
  - limiti noti con la frequenza osservata;
  - correggere la riga del passo 3 (`api-agente`) nello stato dei passi, che risulta ancora "da unire".
- [x] 4.4 Commit su `feature/agente-troppi-risultati`, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Archiviare il change dopo il merge (`/openspec-archive-change`).
- Aggiornare `docs/HANDOFF.md`.
