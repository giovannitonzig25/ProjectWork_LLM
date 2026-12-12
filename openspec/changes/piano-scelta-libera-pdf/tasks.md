# Tasks

## 1. Dati in configurazione

- [x] 1.1 Aggiungere a `config/alimenti.json` le 21 voci CREA (valori per 100 g, porzione, stato, allergeni, fonte con codice e URL) e i gruppi nuovi (`tuberi`, `frutta secca`, `dolci`) in `gruppi_alimenti`. Il caricatore della tabella deve passare (test esistenti verdi, più un test sulla frutta a guscio esclusa).
- [x] 1.2 In `config/ripartizione.json`: sezione `composizione_corporea` con le fonti; `porzioni_per_pasto` delle uova; nuova `composizione` (alternative di colazione, opzioni di spuntino e merenda, pasto principale con carboidrati, condimento e verdura); `consigli` con pagina ed evidenza. `errore_configurazione` aggiornato, con un test.

## 2. Composizione corporea (`mcp_scheda/`)

- [x] 2.1 Test in `tests/test_calcolo.py` (prima del codice): massa grassa dichiarata in %, in kg e come massa magra; default per uomini e donne con origine `stimata` e avviso; Katch-McArdle; soglia della massa grassa; BMI 30,9 con composizione dichiarata ammesso; tetto 35 con la stima; valori non plausibili; caso senza allenamento invariato.
- [x] 2.2 Implementare in `mcp_scheda/calcolo.py` e i parametri nuovi di `calcola_fabbisogno` in `mcp_scheda/server.py`, con la descrizione dello strumento aggiornata e il test in `test_server_scheda.py`.
- [x] 2.3 `ProfiloUtente`: nuovi campi (`si_allena`, massa grassa e magra) con le descrizioni; `testo_richiesta_dati` con la riga facoltativa; `componi` passa i campi allo strumento. Test in `test_scheda.py`.

## 3. Modello del piano e Markdown (`grafo/scheda.py`)

- [x] 3.1 Test (prima del codice) sul modello `bozza["piano"]`: struttura, alternative entro il 15%, carboidrati equivalenti, uova a 2 per pasto, settimana tipo coerente con la Tabella 9.1 nelle tre colonne, esclusioni (latte, fagioli), determinismo.
- [x] 3.2 Implementare la composizione: alternative di colazione, opzioni di spuntino e merenda, pasto principale, settimana tipo con il calendario a pasti, consigli. Togliere il codice del formato a 7 giorni (pasto per giorno, rotazione, sostituti, `COME_PESARE`) e i suoi test.
- [x] 3.3 `markdown_piano`: una quantità per riga, intestazioni senza numeri, riga degli esclusi, composizione corporea accanto al fabbisogno, avvisi. Test di invariante del controllo dei valori su sei profili e lunghezza sotto i 6000 caratteri.
- [x] 3.4 `riepilogo`, `redigi` e `SYSTEM_PROMPT_SCHEDA` sul formato nuovo: il modello scrive solo l'introduzione in paragrafi semplici, che resta nello stato come `introduzione`.
- [x] 3.5 Prova manuale con Gemma (`grafo.prova`) su un piano senza esclusioni e su uno per chi si allena con BMI 30,7. Si legge la risposta completa: nessuna nota ⚠, numeri coerenti.

## 4. PDF e contratto 2

- [x] 4.1 Aggiungere `fpdf2` a `agente/requirements.txt` e installarlo nella venv.
- [x] 4.2 Test (prima del codice) per `grafo/piano_pdf.py`: inizio `%PDF-`, almeno tre pagine, meno di 300 KB, caratteri tipografici sostituiti senza errore, stesso testo a parità di data.
- [x] 4.3 Implementare `crea_pdf(bozza, introduzione, data)` con l'impaginazione del design: copertina, consigli evidenziati, pasti, settimana tipo, avvertenza, piè di pagina.
- [x] 4.4 Grafo: campi `introduzione`, `note` e `allegato` nello `Stato`; nodo `allega_pdf` dopo `controllo_finale` con arco condizionale; errore del PDF → warning e `allegato` nullo. Test in `test_grafo` o `test_scheda` con il PDF che fallisce.
- [x] 4.5 `turno.py` (`_esegui`, `risultato_errore`) e `api/schemi.py` (`Allegato`, `RispostaChat.allegato`); aggiornare `test_turno.py` e `test_api.py` (allegato nullo negli altri turni, presente nel piano).
- [x] 4.6 `grafo/prova.py --pdf <file>` salva il PDF; prova manuale: aprire il PDF e confrontarlo con il piano di riferimento.
- [x] 4.7 `docs/contratti.md`: campo `allegato` nel contratto 2 come aggiunta compatibile, con un esempio; testo del messaggio per il proprietario di `app/`.

## 5. Casi di prova

- [x] 5.1 `valuta.py`: attesa `allegato` (true/false) con test; `esegui.py`: il PDF salvato accanto ai risultati, nel JSONL solo nome e dimensione dell'allegato, con test.
- [x] 5.2 `casi.json`: `testo_contiene` dei casi della scheda aggiornato al formato nuovo, `allegato` nei casi del piano e in uno fuori ambito; nuovi casi `scheda_palestra` e `scheda_palestra_bmi_35`.
- [x] 5.3 Serie completa con Gemma, in background. Si leggono le risposte e si aprono i PDF; le correzioni seguono il processo di debug.
- [x] 5.4 Correzioni emerse dalle prove manuali del 12/12, con test: livelli di attività spiegati nel prompt del profilo (con «mi alleno in palestra» Gemma sceglieva «sedentaria»); frase di rinvio al medico non più ripetuta quando l'esclusione viene da `calcola_fabbisogno`.
- [x] 5.5 Correzioni emerse dalla serie del 12/12 alle 19:40, con test: l'introduzione non parla della composizione corporea (la mostra il codice); spuntino e merenda tengono la frutta con i fabbisogni alti (si prova il frutto successivo del gruppo).

## 6. Documentazione e verifica finale

- [x] 6.1 `docs/agente.md`: decisione D27, voce del diario, rapporto sulla serie nuova e limiti (fasce ACE, default, PDF).
- [x] 6.2 `agente/README.md` (sezione Scheda alimentare, `--pdf`, composizione corporea) e `README.md` della radice.
- [x] 6.3 `python -m pytest` tutto verde, `docker build -f agente/Dockerfile .` riuscito con fpdf2, `openspec validate --strict` valido.

## Workflow follow-up

- Merge `--no-ff` in `feature/agente`, push e archiviazione del change: solo su richiesta dell'utente.
- Avviso al gruppo per `fpdf2` e al proprietario di `app/` per il campo `allegato`.
