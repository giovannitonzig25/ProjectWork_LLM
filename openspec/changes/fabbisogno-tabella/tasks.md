# Tasks

## 1. Tabella in configurazione e calcolo del fabbisogno

- [x] 1.1 Creare `agente/config/fabbisogno.json` (design D1) con le celle di donna e uomo copiate da `docs/tabella_fabbisogno_calorico_completo.md`, correzioni per età, livelli di attività con le soglie, obiettivi con correzioni e macronutrienti, soglie di BMI, massimo degli allenamenti e fonte. Si verifica con un test che carica il file e controlla 3 celle a campione contro la tabella (uomo 86–95 × 171–180 = 2600–2800; donna 56–65 × 161–170 = 1900–2050; uomo 55–65 × oltre 190 = `null`).
- [x] 1.2 Scrivere in `agente/tests/test_calcolo.py` i test degli scenari di `strumenti-scheda` (Calcolo del fabbisogno, Esclusioni nel calcolo, Valori non validi, ripartizione per obiettivo, Livello di attività, Obiettivi, Fuori tabella e righe aperte, Invito al medico). Togliere i test di Mifflin, Katch-McArdle e della composizione. I test nuovi devono fallire prima della modifica.
- [x] 1.3 Riscrivere `agente/mcp_scheda/calcolo.py`: caricamento di `fabbisogno.json` (`FABBISOGNO_PATH`), ricerca della cella (D3), correzioni con `ROUND_HALF_UP` (D2), livello di attività, esclusioni e avvisi nell'ordine di D4, macronutrienti per obiettivo, `pasti` invariati. Si verifica con i test del punto 1.2 verdi.
- [x] 1.4 Togliere da `agente/config/ripartizione.json` i parametri non più usati (LAF, Katch-McArdle, composizione corporea, BMI min/max, quote di proteine e grassi) e aggiornare le `fonti`. Si verifica con `python -m pytest tests/test_calcolo.py tests/test_configurazione.py` verdi.

## 2. Strumento MCP `calcola_fabbisogno`

- [x] 2.1 Aggiornare `agente/mcp_scheda/strumenti.py` e `agente/mcp_scheda/server.py`: nuova firma (D8), `obiettivo` come `Literal` e descrizione che cita la tabella e i quattro obiettivi. Si verifica con `tests/test_server_scheda.py` aggiornato (parametri esposti, esito `ok` con i dati dell'esempio, log della chiamata) verde.

## 3. Profilo, domande e piano

- [x] 3.1 In `agente/grafo/scheda.py`: `ProfiloUtente` con `allenamenti_settimana`, `lavoro_fisico`, `obiettivo` al posto di `attivita`, `si_allena` e massa grassa (D5); `OBBLIGATORI` e `testo_richiesta_dati` come in D6 (prefisso invariato). Si verifica con i test di `tests/test_scheda.py`: messaggio con tutti i dati mancanti, messaggio con il solo obiettivo mancante (riga facoltativa sul lavoro presente), nessuna riga sulla massa grassa.
- [x] 3.2 In `componi` e nella bozza: argomenti nuovi a `calcola_fabbisogno`, chiave `calcolo` al posto di `dispendio_a_riposo` e `composizione`, avvisi del calcolo tra gli avvisi del piano; `testo_fabbisogno` con kcal, obiettivo e livello (D7). Si verifica con `tests/test_piano.py` e `tests/test_piano_pdf.py` aggiornati e verdi, e con il controllo dei valori che non trova quantità sconosciute nel Markdown del piano.
- [x] 3.3 In `agente/grafo/prompt.py`: avvertenza senza «mantenimento del peso» e con la tabella di riferimento; nel prompt dell'introduzione, «composizione corporea» sostituita da obiettivo e livello di attività. Si verifica con `tests/test_prompt.py` aggiornato e verde.

## 4. Router

- [x] 4.1 Aggiungere a `agente/config/ambito.txt` la regola sugli obiettivi del piano, con i due esempi di D9. Si verifica con il test che legge il file (`tests/test_router.py`).

## 5. Casi di prova

- [x] 5.1 In `agente/casi_di_prova/casi.json`: aggiungere l'obiettivo e il numero di allenamenti ai messaggi dei casi `scheda_*` esistenti e aggiornare le attese (`scheda_palestra` senza massa grassa; `scheda_palestra_bmi_35` con il motivo del BMI). Aggiungere tre casi: `scheda_chiede_obiettivo` (il messaggio d'esempio di Alberto, attesa la domanda dell'obiettivo e nessuno strumento), `scheda_perdere_peso` (2363 kcal nel testo), `scheda_massa_senza_allenamento` (rinvio). Si verifica con `tests/test_casi_di_prova.py` verde.

## 6. Documentazione

- [x] 6.1 Aggiungere `docs/tabella_fabbisogno_calorico_completo.md` al repository; in `docs/agente.md`: decisione D33 (sostituisce D29 e la parte di D27 sulla composizione corporea), voce del diario, limiti noti (fonte della tabella, proteine sul peso totale, ricomposizione senza giorni ON/OFF) e riga di «Da fare»; aggiornare la sezione del piano in `agente/README.md` e nel README principale; aggiornare la sezione Agente di `CLAUDE.md` (decisioni). Si verifica rileggendo i file: nessuna menzione di Mifflin, Katch-McArdle o massa grassa come comportamento attuale.

## 7. Verifica integrata

- [x] 7.1 Eseguire tutta la suite dell'agente da `agente/` (`.venv\Scripts\python -m pytest`): tutti verdi.
- [x] 7.2 Prova reale con LM Studio (gemma-4-e4b): `python -m casi_di_prova.esegui --solo scheda_chiede_obiettivo,scheda_perdere_peso,scheda_massa_senza_allenamento,scheda_completa,scheda_due_turni`. Si verifica che i casi siano superati e che il router classifichi `scheda` le richieste con obiettivo; registrare i risultati nel diario.
- [x] 7.3 `openspec validate fabbisogno-tabella --strict` valido.

## Workflow follow-up

- Commit Conventional Commits per incremento verificato, solo su richiesta di Alberto.
- Merge `--no-ff` in `feature/agente` e poi in `dev`, push e archiviazione del change, solo su richiesta di Alberto.
- Avvisare il compagno che doveva sviluppare D29 (`feature/agente-obiettivi`): la proposta è assorbita da questo change.
