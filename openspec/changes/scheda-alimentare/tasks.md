# Tasks

## 1. Base di partenza

- [x] 1.1 Annotare in `docs/agente.md` (diario) la base di partenza: tag `prima-scheda` (`3933a8f`), branch `feature/agente-scheda`, ultima serie dei casi del 10/12 alle 17:26 (11 superati, 0 non superati, 3 non eseguiti) e 245 test verdi. Verifica: `cd agente && .venv\Scripts\python -m pytest` → 245 passed.

## 2. Calcoli e tabella degli alimenti (funzioni pure)

- [x] 2.1 Creare `agente/config/ripartizione.json`, con questi parametri:
  - coefficienti LAF;
  - percentuali dei pasti;
  - soglie di età e BMI;
  - intervalli plausibili;
  - proteine in g/kg, grassi in % dell'energia;
  - tolleranza delle kcal;
  - composizione dei pasti e codici candidati del catalogo (design, decisione 7).

  Annotare le fonti (LARN 2014, Mifflin-St Jeor 1990) in un campo `fonti`. Verifica: il file si legge come JSON.
- [x] 2.2 Creare `agente/mcp_scheda/calcolo.py`: BMI, Mifflin-St Jeor, fabbisogno, macronutrienti, kcal per pasto, esclusioni ed errori sui valori. In `agente/tests/test_calcolo.py` un test per ogni scenario dei requisiti "Calcolo del fabbisogno", "Esclusioni nel calcolo" e "Valori non validi" di `specs/strumenti-scheda/spec.md`: 75 kg / 178 cm / 30 anni / m → dispendio a riposo 1717,5; somma dei pasti e dei macronutrienti coerente; età 16; BMI 38; attività sconosciuta; peso 5. Verifica: `python -m pytest tests/test_calcolo.py`.
- [x] 2.3 Creare la **struttura** di `agente/config/alimenti.json`: circa 30–40 voci con nome, gruppo, porzione, frequenza, allergeni e fonte. I valori nutrizionali sono **segnaposto (`null`)**, da compilare a cura dell'utente con le Tabelle di composizione CREA. Verifica: elenco delle voci mostrato all'utente.
- [x] 2.4 Creare `agente/mcp_scheda/alimenti.py`: caricamento e validazione della tabella (campi completi, kcal coerenti con 4·P + 4·C + 9·G entro la tolleranza, gruppi noti, allergeni tra i 14 UE), ricerca per nome senza distinzione tra maiuscole, minuscole e accenti, ricerca per gruppo, esclusione degli allergeni. In `agente/tests/test_alimenti.py` i test usano una **tabella di prova** in `tmp_path`, quindi non dipendono dai valori reali: voce incoerente, voce incompleta, ricerca per gruppo, nessuna corrispondenza, gruppo sconosciuto, allergia al latte, allergene sconosciuto. Verifica: `python -m pytest tests/test_alimenti.py`.
- [x] 2.5 **L'utente compila i valori CREA** in `config/alimenti.json`. Un test sulla tabella reale (`test_tabella_reale_valida`) la carica con la validazione del 2.4. Verifica: il test passa con la tabella compilata.

## 3. Server MCP `scheda`

- [x] 3.1 Creare `agente/mcp_scheda/strumenti.py` (risultati con `esito` e `messaggio`, nello stesso stile di `mcp_prodotti/strumenti.py`) e `agente/mcp_scheda/server.py` (fastmcp, stdio, `_esegui` con una riga di log per ogni chiamata, descrizioni e parametri tipizzati). Verifica: `python -m mcp_scheda.server` si avvia; `tests/test_server_scheda.py` con un client in memoria (come `tests/test_server_mcp.py`) controlla gli strumenti esposti, gli esiti e la riga di log.
- [x] 3.2 Aggiungere il server `scheda` a `agente/config/mcp_server.json`. Verifica: `tests/test_strumenti_mcp.py` è verde e un test carica i 4 strumenti dalla configurazione reale.

## 4. Grafo: divisione degli strumenti, router, seguito

- [x] 4.1 Spostare l'esecuzione di una chiamata da `nodo_strumenti` a una funzione comune `esegui_strumento` (design, decisione 4), senza cambiare comportamento. Verifica: tutti i test esistenti del grafo sono verdi senza modifiche.
- [x] 4.2 Aggiungere `STRUMENTI_SCHEDA`, `SCHEDA_MAX_CHIAMATE` e `RIPARTIZIONE_PATH` / `ALIMENTI_PATH` a `grafo/configurazione.py` e `.env.example`. In `crea_grafo` il modello del ciclo riceve solo gli strumenti che non sono della scheda. Verifica: un test in `tests/test_grafo.py` con strumenti finti di nome `calcola_fabbisogno` e `cerca_alimento` controlla che non arrivino a `bind_tools` (scenario "Strumenti della scheda esclusi dal ciclo"); `tests/test_configurazione.py` controlla i default.
- [x] 4.3 Router a tre categorie: aggiungere `scheda` a `EsitoRouter`, aggiornare `SYSTEM_PROMPT_ROUTER` (solo l'elenco delle categorie) e aggiungere la sezione SCHEDA in `config/ambito.txt` (diete per patologie ribadite fuori ambito). Verifica: `tests/test_router.py` con router finto `scheda` → ramo della scheda, senza il nodo del modello; un test controlla che `ambito.txt` contenga la regola della scheda e quella delle patologie.
- [x] 4.4 Seguito deterministico: un nodo d'ingresso che riconosce `RICHIESTA_DATI_PREFISSO` nell'ultimo messaggio dell'assistente e scrive nel log `router categoria=scheda motivo="seguito…"`. Verifica: un test in cui la cronologia termina con la richiesta dei dati controlla che il router finto non venga chiamato e che il log abbia `categoria=scheda`; un test con una conversazione normale controlla che il router venga chiamato.

## 5. Ramo `scheda`

- [x] 5.1 Creare `agente/grafo/scheda.py` con `ProfiloUtente`, `controlla_profilo` (dati mancanti, patologie, gravidanza, normalizzazione degli allergeni, nomi non UE) e i testi fissi (`RICHIESTA_DATI_PREFISSO`, rinvio al medico, scheda non disponibile, avvertenza). Estendere `tests/finti.py` perché `with_structured_output(ProfiloUtente)` restituisca profili finti. Verifica: `tests/test_scheda.py` copre i requisiti "Richiesta dei dati mancanti" e "Rinvio al medico" (patologia) e un profilo con output non valido trattato come vuoto.
- [x] 5.2 Composizione dei pasti (`componi_pasti`): candidati del catalogo per codice con `cerca_prodotto` e `verifica_allergeni`, alimenti con `cerca_alimento`, porzioni a quota e fisse, `max_g`, kcal effettive, sostituzione quando nessun candidato è compatibile, tetto `SCHEDA_MAX_CHIAMATE`. Verifica: test con strumenti finti per gli scenari "Porzioni calcolate", "Porzione limitata", "Allergia al latte" (catalogo e tabella), "Limite di chiamate" e "Escluso dal calcolo" (età 16 → rinvio, nessuna composizione).
- [x] 5.3 Linee guida, redazione e controllo finale: ricerche fisse se c'è lo strumento di ricerca (passaggi citabili), altrimenti la frase fissa; bozza JSON come messaggio di riferimento `bozza_scheda`, assente da `strumenti_usati`; `SYSTEM_PROMPT_SCHEDA`; `controllo_finale` con l'avvertenza nel ramo scheda. Verifica: test del grafo completo con modello finto per gli scenari "Numeri verificati", "Valore inventato", "Ricerca assente", "Avvertenza presente", "Dati in due turni" e "Strumenti chiamati dal codice"; turno con il server `scheda` non configurato → messaggio «non disponibile» senza errore.
- [x] 5.4 Verifica d'insieme senza servizi: `cd agente && .venv\Scripts\python -m pytest`, con tutti i test verdi (i 245 di prima e i nuovi).

## 6. Casi di prova e prova reale

- [x] 6.1 Aggiungere a `casi_di_prova/casi.json` i casi `scheda_completa`, `scheda_due_turni` e `scheda_patologia` (design, decisione 10). Verifica: `tests/test_casi_di_prova.py` è verde (il file si legge e le tipologie sono valide).
- [x] 6.2 Serie completa con Gemma 4 E4B: `python -m casi_di_prova.esegui`. Verifica:
  - i casi che oggi passano restano superati, compreso `fuori_ambito_dieta`;
  - i 3 nuovi casi passano;
  - la durata dei turni della scheda è sotto `TURNO_TIMEOUT`.

  Se il router peggiora, correggere `ambito.txt` e ripetere i casi coinvolti più volte.
- [x] 6.3 Prova manuale: `python -m grafo.prova "Vorrei una scheda alimentare" "Ho 30 anni, maschio, 75 kg, 178 cm, attività moderata, allergico al latte"`. Verifica:
  - i numeri coincidono con `calcola_fabbisogno`;
  - nessun alimento contiene latte;
  - nel log ci sono `categoria=scheda` e le chiamate fisse.

## 7. Documentazione

- [x] 7.1 `agente/README.md`: server `scheda`, comando di avvio, tabella degli alimenti (come aggiungere una voce, fonte CREA), parametri e fonti (LARN, Mifflin-St Jeor), nuove variabili. Verifica: i comandi indicati funzionano come scritti.
- [x] 7.2 `docs/agente.md`: decisione D25, diario, voce #19 nel "Da fare", casi nuovi nel rapporto di valutazione, limiti noti (scheda indicativa, solo mantenimento, valori della tabella da verificare). `docs/contratti.md`: nuovi strumenti, come informazione, e categoria del router; il contratto 2 resta invariato. Verifica: lettura e link interni funzionanti.

## Workflow follow-up

- Commit su `feature/agente-scheda`, merge `--no-ff` in `feature/agente`, push e archiviazione con la sincronizzazione delle spec: **solo su richiesta dell'utente**.
- Avvisare il gruppo dei nuovi strumenti e della terza categoria del router prima del merge in `dev`.
- Punto di ritorno: tag `prima-scheda`.
