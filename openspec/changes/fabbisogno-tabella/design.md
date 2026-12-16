# Design

## Context

Il ramo `scheda` (D25–D27) funziona così:
1. estrae un `ProfiloUtente` dalla cronologia (`agente/grafo/scheda.py`);
2. `controlla_profilo` decide se chiedere i dati, rinviare al medico o proseguire;
3. il codice chiama `calcola_fabbisogno` del server MCP `scheda` (`agente/mcp_scheda/calcolo.py`, parametri in `agente/config/ripartizione.json`);
4. il codice compone i pasti sulle kcal di ogni pasto;
5. il codice scrive il piano in Markdown e il PDF; il modello scrive solo l'introduzione.

Il calcolo di oggi è Mifflin-St Jeor oppure Katch-McArdle, moltiplicato per i LAF LARN 1,45/1,60/1,75, con proteine al 15% e grassi al 30%. I motivi del cambiamento sono in `proposal.md`; i requisiti nei delta di `strumenti-scheda`, `scheda-alimentare` e `router-ambito`.

Vincoli:
- consegna il 16/12/2026;
- tutti i numeri li calcola il codice (CLAUDE.md, Determinismo);
- i parametri stanno in configurazione;
- il contratto 2 con l'applicazione non cambia;
- le regole del controllo dei valori (D23) restano: le kcal stanno sotto `energia_kcal`, i macronutrienti sotto `proteine`/`grassi`/`carboidrati`.

## Goals / Non-Goals

**Goals:**
- fabbisogno e macronutrienti presi dalla tabella `docs/tabella_fabbisogno_calorico_completo.md`, in modo verificabile a mano (cella, correzioni, valore finale nel risultato dello strumento);
- un solo messaggio fisso per i dati mancanti, che il seguito deterministico del router (prefisso) continua a riconoscere;
- composizione dei pasti, settimana tipo e PDF invariati, salvo i testi del fabbisogno e dell'avvertenza.

**Non-Goals:**
- la massa grassa (estensione futura);
- dimagrimento rapido e aumento di peso rapido;
- carboidrati concentrati prima e dopo l'allenamento per la ricomposizione (la tabella lo cita, ma il piano non distingue i giorni di allenamento): diventa un limite noto;
- giorni ON/OFF della ricomposizione.

## Decisions

### D1. La tabella diventa `agente/config/fabbisogno.json`
Il file contiene:
- per sesso: i limiti superiori delle fasce di peso e di altezza (`null` per la fascia aperta) e le celle come `[min, max]`, `{"minimo": X}` (valore con «+») oppure `null` («—»);
- le correzioni per età come intervalli `[da, a]` con la correzione centrale;
- i livelli di attività con la correzione centrale e le soglie di allenamenti, con e senza lavoro fisico;
- gli obiettivi con la correzione centrale, la ripartizione dei macronutrienti e l'etichetta in italiano;
- le soglie di BMI: rinvio sotto 17 e da 35, invito al medico fuori da 18,5–25, sottopeso sotto 18,5, obesità da 30;
- il massimo plausibile degli allenamenti a settimana (14);
- la fonte.

`ripartizione.json` tiene solo quello che serve alla composizione dei pasti: pasti, piano, fonti proteiche, gruppi, consigli, intervalli plausibili, età minima, carboidrati min/max, proteine minime per kg. Si tolgono i LAF, Katch-McArdle, la composizione corporea, `bmi_minimo`/`bmi_massimo` e le quote di proteine e grassi. Il percorso arriva da `FABBISOGNO_PATH`, come `RIPARTIZIONE_PATH`.

*Alternative scartate*:
- **Tutto in `ripartizione.json`**: lo allunga e mescola due fonti diverse (tabella del gruppo e CREA).
- **Valori nel codice Python**: va contro la regola «configurazione fuori dal codice».
- **Leggere il `.md` a runtime**: è fragile e non si può validare all'avvio.

### D2. Valore centrale e arrotondamento esatto
Per ogni intervallo si prende il centro: le kcal della cella, le correzioni per età, attività e obiettivo e la ripartizione. Il calcolo usa le percentuali come numeri (es. `-12.5`) e la formula `base × (100 + p) / 100`. L'arrotondamento è all'intero con la metà per eccesso (`decimal.ROUND_HALF_UP`): così 2632,5 dà 2633 e non 2632, come farebbe `round()` di Python con l'arrotondamento bancario. L'ordine è quello della tabella (§4, «Esempio pratico»):
1. cella;
2. età;
3. attività;
4. obiettivo.

### D3. Ricerca della cella
- **Fasce di peso e di altezza**: si sceglie la prima fascia il cui limite superiore è ≥ al valore. Le fasce aperte («oltre») non hanno limite.
- **Valori decimali**: 55,5 kg cade nella fascia 56–65. Si confronta con il limite superiore della fascia precedente, quindi i buchi fra 55 e 56 non esistono.
- **Sotto la prima fascia** (uomo < 160 cm o < 55 kg, donna < 150 cm o < 45 kg): si usa la prima fascia, con l'avviso.
- **Cella `null`**: esito `escluso`.
- **Cella `{"minimo": X}`**: base = X, con l'avviso del valore minimo.

### D4. Esclusioni e avvisi, nell'ordine
Le esclusioni si controllano in quest'ordine, e vale la prima che scatta:
1. errori dei valori;
2. età;
3. BMI < 17 o ≥ 35;
4. cella `null`;
5. combinazioni di obiettivo (sottopeso + perdere peso; massa o ricomposizione con 0 allenamenti; massa con BMI ≥ 30).

I messaggi delle combinazioni stanno nella configurazione. Si sono sempre il motivo, poi l'invito a scegliere un altro obiettivo oppure a sentire un dietista, poi il `RINVIO`.

Gli avvisi sono questi:
- fascia più vicina;
- valore minimo;
- invito al medico (BMI fuori da 18,5–25);
- massa in sovrappeso;
- carboidrati fuori dall'intervallo LARN (quello di oggi).

La **cella «APERTA» di D29** (normopeso non allenato che vuole perdere peso) si chiude così: la tabella non limita «Dimagrimento / Definizione» a chi si allena, quindi il piano si fa. Per chi è normopeso e non si allena, ma vuole prendere peso, l'unica riga disponibile sarebbe l'aumento di peso rapido, che è escluso: quindi rinvio.

### D5. Profilo: due dati al posto di quattro
`ProfiloUtente` perde `attivita`, `si_allena` e i tre campi della massa grassa, e guadagna tre campi:
- `allenamenti_settimana: int | None`: 0 se l'utente dice di non allenarsi. «Faccio sport» senza un numero vale `null`, e allora si chiede;
- `lavoro_fisico: bool | None`;
- `obiettivo: Literal["mantenimento","perdere_peso","ricomposizione","massa"] | None`.

Le descrizioni dei campi dicono al modello di usare l'ultimo obiettivo dichiarato e di mappare «dimagrire» e «definizione» su `perdere_peso` e «ingrassare» e «massa» su `massa`. La mappa dal numero di allenamenti al livello di attività sta nel codice di calcolo (D1), non nel modello.

*Alternativa scartata*: far scegliere al modello uno dei 5 livelli. È meno deterministico e il modello non saprebbe stimare il lavoro (decisione di Alberto).

### D6. Messaggio dei dati mancanti
`OBBLIGATORI` diventa: età, sesso, peso, altezza, `allenamenti_settimana`, `obiettivo`.
- **Voce dell'attività**: «attività fisica: quante volte a settimana ti alleni (0 se non ti alleni). Se il tuo lavoro è fisicamente impegnativo (ad esempio lavoro manuale o sempre in piedi), dimmelo».
- **Voce dell'obiettivo**: elenca le quattro scelte.
- **Riga facoltativa sul lavoro**: c'è solo quando l'attività non manca.
- **Allergie**: la riga resta.
- **Massa grassa**: la riga sparisce.
- **Frase finale**: «pensato per adulti sani», senza «per il mantenimento del peso».

Il **prefisso** resta `Per preparare la scheda alimentare mi servono`. Il seguito deterministico del router (`router-ambito`, «Seguito deterministico della scheda») lo riconosce, e così continuano a funzionare anche le conversazioni già salvate nel database dell'applicazione.

### D7. Testi del piano
- **`testo_fabbisogno`**: diventa ad esempio «2188 kcal al giorno · obiettivo: perdere peso · attività: moderatamente attivo».
- **Bozza**: al posto di `dispendio_a_riposo` e `composizione` porta `calcolo` con cella, intervallo, base, correzioni, livello e obiettivo. Ogni numero ha una chiave riconoscibile dal controllo dei valori: le kcal sotto `energia_kcal`.
- **Introduzione del modello**: il riepilogo che riceve contiene obiettivo e livello, e il prompt toglie «composizione corporea» dall'elenco delle cose da non ripetere.
- **Avvertenza** (`prompt.py`): «Piano alimentare indicativo per un adulto sano, con il fabbisogno stimato dalla tabella di riferimento: non sostituisce…».
- **PDF**: usa già `testo_fabbisogno` e gli avvisi, quindi non cambia.

### D8. Strumento MCP
La firma diventa `calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso, allenamenti_settimana, obiettivo, lavoro_fisico=False)`, con `Annotated` e le descrizioni. L'obiettivo è un `Literal`, così un valore sbagliato lo rifiuta il protocollo; il codice controlla comunque il valore e risponde `errore` (spec). La descrizione dello strumento cita la tabella e i quattro obiettivi.

### D9. Router
In `config/ambito.txt`, nella sezione della scheda, si aggiunge la regola con due esempi: «piano per perdere peso…» e «e se volessi aumentare la massa?» dopo un piano. Le diete per patologie restano fuori ambito.

## Risks / Trade-offs

- **[La tabella non ha una fonte bibliografica]** → Il piano cita la tabella di riferimento del gruppo, che entra nel repository. È un limite da dichiarare nel rapporto e in presentazione. Se Alberto trova l'origine, basta cambiare la `fonte` nella configurazione.
- **[Proteine in g/kg sul peso totale]** Per chi pesa molto, 2 g/kg sono tanti: con 105 kg fanno 210 g. → Il BMI ≥ 35 è già escluso, e chi ha BMI ≥ 25 riceve l'invito al medico. Limite noto: la tabella ragiona sul peso totale perché la massa grassa è messa da parte.
- **[Un turno in più per l'obiettivo]** Chi non dice l'obiettivo riceve una domanda, e il turno successivo costa altri 2–4 minuti su CPU. → È la scelta di Alberto. Con l'obiettivo nel primo messaggio il piano parte subito.
- **[Estrazione degli allenamenti]** «Vado in palestra» senza un numero dà `null`, quindi una domanda; un modello piccolo potrebbe inventare un numero. → La descrizione del campo dice di lasciarlo `null` senza un numero esplicito. Si verifica con i casi di prova reali.
- **[Router e «perdere peso»]** Il modello potrebbe classificare «piano per dimagrire» come dieta, cioè fuori ambito. → Regola ed esempio in `ambito.txt`, poi prova reale (task dedicato).
- **[Casi di prova del piano da rifare]** I casi `scheda_*` senza obiettivo ora ricevono la domanda. → Si aggiunge l'obiettivo ai messaggi dei casi esistenti e si aggiungono tre casi: domanda dell'obiettivo, piano per perdere peso, massa senza allenamento.
- **[Tempo]** La consegna è domani. → Si fanno prima il calcolo e i test senza servizi, poi la scheda, poi le prove reali. Se il tempo finisce, il branch resta fuori da `dev` e `dev` mantiene il comportamento di oggi.

## Migration Plan

1. Si lavora su `feature/agente-fabbisogno-tabella`.
2. Con i test verdi, merge in `feature/agente` e poi in `dev`, solo su richiesta di Alberto.
3. Le conversazioni già salvate non cambiano. Una richiesta di piano dopo il deploy segue le regole nuove.
4. **Rollback**: si riporta `dev` al merge precedente. La configurazione nuova è un file separato e non tocca i dati.

## Open Questions

- L'origine della tabella, per la `fonte`: non cambia il codice.
