# Tasks

## 1. Configurazione delle frequenze

- [x] 1.1 Aggiungere a `agente/config/ripartizione.json` la sezione `fonti_proteiche`:
  - `fonte`: Linee guida CREA 2018, Tabella 9.1, pp. 130–132;
  - `livelli`;
  - i `tipi` con `id`, `etichetta`, `gruppo`, `nomi` e `volte` per livello, letti dal PDF;
  - la sezione `settimana` (giorni 7);
  - pranzo e cena con il componente `fonte: "proteine"` e i nomi dei cereali (pranzo `pasta` e `riso`).

  Validazione nel codice: errore chiaro se un tipo non ha le volte per tutti i livelli o se manca la fonte. Verifica: test in `tests/test_scheda.py` sulla configurazione reale e su una configurazione rotta.

## 2. Calendario delle fonti proteiche

- [x] 2.1 Implementare in `agente/grafo/scheda.py`:
  - la scelta del livello più vicino al fabbisogno;
  - il calendario deterministico dei 14 pasti principali, con 0–2 porzioni per pasto e mai due dello stesso tipo;
  - la ridistribuzione delle volte dei tipi non disponibili, entro il massimo della Tabella 9.1, con un avviso per le volte che avanzano.

  Verifica: test unitari sugli scenari "Conteggi uguali alle frequenze", "Colonna più vicina" e "Tipo escluso per allergia", più i totali 12, 15 e 18.

## 3. Esclusioni

- [x] 3.1 Esclusione per nome degli alimenti non UE, con la radice del termine, sui risultati della tabella, e catalogo sostituito dai `sostituti` con un avviso quando c'è almeno un termine da evitare. Aggiornare `ProfiloUtente.allergeni` e `SYSTEM_PROMPT_PROFILO` (anche gli alimenti da non mangiare) e `testo_richiesta_dati` (invito a indicarli), lasciando invariata la frase iniziale. Verifica: test "Allergia ai fagioli", "Allergia al latte" sull'intera settimana e "Allergia dichiarata in un turno precedente", con il modello finto che riceve tutta la cronologia.

## 4. Settimana e rotazione

- [x] 4.1 Rendere la scelta del `Compositore` una rotazione con un puntatore per componente, tipo e categoria del catalogo, preferendo gli alimenti non usati nella giornata e poi quelli non usati nel pasto. Il componente `proteine` si risolve con i tipi assegnati dal calendario. `componi()` compone 7 giorni, e la bozza contiene `giorni`, `frequenze_settimanali`, `esclusi`, `avvisi` e i totali per pasto e per giorno. Verifica: test "Sette giorni", "Porzioni calcolate" su tutti i giorni, "Giorni diversi", "Stesso profilo, stesso piano", "Porzione limitata", "Pesce magro al massimo" e "Limite di chiamate"; un test che conta le chiamate (≤ 40 con i dati di prova).

## 5. Tabelle e redazione

- [x] 5.1 Implementare `tabelle_markdown(bozza)`, con la riga «Esclusi dal piano», la tabella delle frequenze con la fonte e una tabella per giorno senza parole di nutrienti nelle righe, e `riepilogo(bozza)` per il modello. In `grafo.py`, `redigi` manda il riepilogo e unisce testo e tabelle. In `prompt.py` cambiano `SYSTEM_PROMPT_SCHEDA` (solo introduzione e consigli) e `AVVERTENZA_SCHEDA` (piano settimanale). Verifica: test "Tabelle dal codice", "Numeri verificati" (log `valori … sconosciuti=[]` sulla risposta completa), "Valore inventato", "Avvertenza presente" ed "Esclusioni elencate / Nessuna esclusione".

## 6. Casi di prova e documentazione

- [x] 6.1 Aggiornare in `agente/casi_di_prova/casi.json` i casi della scheda e aggiungere `scheda_allergia_fagioli` e `scheda_allergia_latte_prima`, su più turni. Verifica: `python -m casi_di_prova.esegui --solo …` con Gemma 4 E4B, confrontato con la base del 11/12: esito, durata e controllo dei valori senza note.
- [x] 6.2 Aggiornare `agente/README.md` (sezione scheda: piano settimanale, frequenze con la fonte, esclusioni per nome e loro limiti) e `docs/agente.md` (diario, decisione D26). Verifica: lettura e `python -m pytest` tutto verde.

- [x] 6.3 Router: aggiungere in `config/ambito.txt`:
  - nella sezione SCHEDA, la regola sulle allergie dichiarate nella richiesta del piano, con un esempio;
  - nella sezione IN AMBITO, la regola sulle dichiarazioni di allergia fatte da sole, senza sintomi né terapie, con un esempio diverso dagli alimenti dei casi di prova.

  Verifica: test sul testo dell'ambito; caso `scheda_completa` superato con Gemma, ripetuto più volte; primi turni «Sono allergico ai fagioli.», «Ho un'allergia al latte.» e «Sono allergico alla frutta a guscio.» `in_ambito`, 3 ripetizioni; casi fuori ambito (`fuori_ambito_dieta`, `fuori_ambito_reazione_allergica`, `scheda_patologia`) invariati.
- [x] 6.4 Rifiniture emerse dalla lettura del piano di esempio:
  - stato del peso leggibile con la nota «Come pesare»;
  - marca accorciata;
  - prodotto unico non ripetuto nella giornata;
  - abbinamenti `uova`+`formaggi` e `legumi`+`pesce_conservato` in `fonti_proteiche.abbinamenti`;
  - avviso sulle fonti proteiche assenti, scritto in modo chiaro;
  - nota sulle linee guida non consultate scritta per l'utente, senza «configurazione» né «strumento»: il modello la riporta così com'è (serie completa del 12/12, 4 piani su 4).

  Verifica: test in `tests/test_scheda.py` e piano di esempio con i dati reali.
- [x] 6.5 Controllo dei valori: aggiungere in `agente/grafo/valori.py` la radice «carboidrat» e la parola intera «fibre» ai nutrienti dell'abbinamento (delta `controllo-valori`, design 8). Verifica: test in `tests/test_valori.py` sugli scenari "Carboidrati dopo un altro nutriente" e "Fibre di un alimento", e sul nome «Frutta e fibra» che non diventa un nutriente; `scheda_due_turni` ripetuto con Gemma senza la nota «⚠».

## Workflow follow-up

- Commit su `feature/agente-scheda-settimana`, merge `--no-ff` in `feature/agente`, push e archiviazione con la sincronizzazione delle spec, solo su richiesta dell'utente. All'archiviazione, aggiornare il Purpose di `openspec/specs/scheda-alimentare/spec.md` ("piano settimanale" al posto di "un giorno").
