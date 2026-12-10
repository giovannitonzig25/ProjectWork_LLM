# Design

## Context

- Il nodo `controllo_finale` di `agente/grafo/grafo.py` riceve l'ultimo messaggio del modello e chiama `grafo/citazioni.py`, un modulo di funzioni pure (`estrai`, `verifica`, `nota`, `controlla`). Il modulo aggiunge una nota in fondo alla risposta e scrive una riga di log (D14, Lez. 8 p.19: l'host osserva e registra, non corregge).
- Lo stato del grafo contiene in `messages` la cronologia ricevuta dal backend, solo testo (`HumanMessage`, `AIMessage`), seguita dai messaggi del turno: le richieste di strumenti del modello e i `ToolMessage`, il cui `content` è il JSON del risultato. I risultati degli strumenti dei turni precedenti **non** sono nella cronologia (contratto 2).
- Le risposte di rifiuto del router non passano da `controllo_finale`. Il percorso del limite di passi invece ci passa, con il testo fisso `RISPOSTA_LIMITE`, che non contiene quantità.
- I casi di prova leggono la categoria del router dal log del logger `agente` (`Raccoglitore` in `casi_di_prova/esegui.py`) e calcolano l'esito con la funzione pura `valuta` (`casi_di_prova/valuta.py`).

Motivazione e perimetro: vedi `proposal.md`. Requisiti: vedi `specs/controllo-valori/spec.md` e `specs/casi-di-prova/spec.md`.

## Goals / Non-Goals

**Goals:**
- Un controllo semplice da spiegare alla lavagna: espressioni regolari e confronti numerici, senza il modello, con la stessa struttura del controllo delle citazioni.
- Nessuna modifica a contratti, prompt, strumenti MCP o configurazione: cambia solo il testo di `risposta` quando c'è un valore non verificato.

**Non-Goals:**
- Collegare il valore al campo giusto (ad esempio verificare che «42,9 g» sia proprio lo zucchero di quel prodotto). Richiederebbe di interpretare il testo libero; il controllo verifica solo che il numero provenga dai dati.
- Correggere o togliere i valori dalla risposta.
- Controllare Nutri-Score, esiti degli allergeni e numeri senza unità di misura.

## Decisions

### 1. Modulo separato `grafo/valori.py`, con funzioni pure
Stessa forma di `citazioni.py`: `estrai(testo)`, `abbinamento(testo, inizio, unita)` (decisione 3b), `riferimenti(testi)`, `verifica(testo, riferimenti)`, `nota(sconosciuti)`, `controlla(risposta, testi)`. `controllo_finale` chiama prima le citazioni, poi i valori, sul testo che ha già l'eventuale nota delle citazioni (che non contiene quantità).
- *Alternativa scartata*: estendere `citazioni.py`. Mescolerebbe due controlli con regole diverse e renderebbe più difficili i test.

### 2. Riferimenti: tutti i messaggi dello stato tranne l'ultimo
I valori di riferimento sono i numeri trovati nel testo di **tutti i messaggi dello stato tranne l'ultimo**, cioè la risposta da controllare:
- i `ToolMessage` del turno: il loro contenuto è il JSON del risultato, quindi un'unica espressione regolare trova sia i campi numerici (`"zuccheri": 42.9`) sia i numeri dentro i testi (i passaggi delle linee guida);
- i messaggi della cronologia, dell'utente e dell'assistente, compreso il messaggio corrente dell'utente.

I messaggi precedenti dell'assistente contano perché hanno già superato il controllo nel loro turno (oppure portano già una nota), e senza di loro una risposta che ripete un valore del turno prima verrebbe segnalata.
- *Alternativa scartata*: usare solo i campi `valori_100g` dei risultati di `cerca_prodotto`. Più preciso, ma ignora i passaggi delle linee guida e dipende dal formato di un solo strumento.
- *Alternativa scartata*: usare solo i risultati del turno. Darebbe falsi positivi su ogni valore ripreso dai messaggi precedenti.

### 3. Riconoscimento delle quantità
- **Quantità nella risposta**: numero intero o decimale (virgola o punto), spazio facoltativo, unità tra `kcal`, `kJ`, `mg`, `g`, senza distinguere maiuscole e minuscole e con un confine di parola dopo l'unità (così «grammi» o «gr» non vengono presi per `g`).
- **Numeri prima e dopo**: il numero non deve essere preceduto da una cifra, una lettera, un punto o una virgola, per non spezzare numeri più lunghi.
- **Base per 100 g**: una quantità preceduta da `per` o da `/` (ad esempio «per 100 g», «/100g») viene scartata.
- **Numeri di riferimento**: lo stesso numero, senza unità. La virgola diventa punto prima della conversione in `float`.

### 3b. Abbinamento al nutriente (aggiunta dopo la base di partenza offline)
La base di partenza offline (task 4.1, prima versione) ha mostrato che con i soli numeri il caso del 01/12 **non** viene intercettato. La Coca-Cola Original Taste cercata in quel turno ha `grassi`, `sale` e `proteine` a 0.0, quindi «0 g di zuccheri» coincideva con uno zero dei dati. Con le bevande gli zeri sono frequenti.

**Riferimenti divisi in tre gruppi.** I testi dei messaggi si leggono come JSON quando possibile, cioè i risultati degli strumenti:
- *campi*: i valori numerici, raggruppati per nome della chiave (`zuccheri`, `grassi`, `sale`, `proteine`, `energia_kcal`);
- *testi*: i numeri trovati dentro le stringhe del JSON (passaggi, nomi, messaggi) e nei messaggi in testo semplice della conversazione;
- *tutti*: l'unione dei due gruppi, usata quando la quantità non è abbinata a un nutriente.

**Quando una quantità è abbinata a un nutriente** (in ordine):
1. l'unità è `kcal` o `kJ` → energia;
2. dopo la quantità c'è «di <nutriente>», ammettendo `**` e spazi (ad esempio «**0 g** di zuccheri»);
3. sulla stessa riga, prima della quantità, c'è il nome di un nutriente, senza altre quantità in mezzo (ad esempio «Zuccheri: 42,9 g», «| Sale | 0.445 g |»). Vale il nutriente più vicino.

**Parole riconosciute**, senza distinguere maiuscole: `zuccher…`, `grass…`, `sale`, `protein…`, `energia`, `calori…`.

Una quantità abbinata si confronta con i *campi* di quel nutriente più i *testi*. I numeri nei testi restano validi per i valori citati dai passaggi («5 g di sale» delle linee guida) e per quelli scritti dall'utente.
- *Alternativa scartata*: tenere solo i numeri e documentare il limite. Il controllo non avrebbe intercettato proprio il caso che lo ha motivato.
- *Alternativa scartata*: abbinare anche il prodotto, oltre al nutriente. Richiederebbe di capire a quale prodotto si riferisce ogni riga della risposta: troppo fragile nel testo libero.

### 4. Tolleranza di mezza unità dell'ultima cifra scritta
Una quantità scritta con `d` decimali è verificata se `|valore − riferimento| ≤ 0,5 · 10^(−d) + 1e−9`. Il piccolo margine assorbe gli errori di rappresentazione dei `float` (ad esempio 0,45 contro 0.445). L'unità non si confronta: il catalogo ha solo grammi e kcal, e confrontarla richiederebbe di sapere a quale campo si riferisce il numero.
- *Alternativa scartata*: uguaglianza esatta. Il modello arrotonda spesso («0,45 g» per 0.445): i falsi positivi sarebbero frequenti.
- *Alternativa scartata*: tolleranza percentuale fissa. È meno intuitiva e non segue la precisione che il modello ha scelto.

### 5. Nota e log
- **Nota**, aggiunta in fondo solo se ci sono quantità non verificate, ognuna una volta, scritta come compare nella risposta: «> ⚠ Il valore 0 g non risulta dai dati degli strumenti: verificarlo sull'etichetta del prodotto.» (al plurale: «I valori … non risultano …»).
- **Log**, una riga per ogni turno che arriva al controllo finale: `valori verificati=<n> sconosciuti=<lista JSON>`. La lista JSON si rilegge facilmente dai casi di prova.

### 6. Casi di prova: esito dal log, sempre attivo
- `Raccoglitore` legge l'ultima riga `valori verificati=… sconosciuti=[…]` del turno, come fa già con `router categoria=…`.
- `valuta` riceve l'elenco delle quantità non verificate come argomento facoltativo. Se non è vuoto, aggiunge il controllo fallito «valori non verificati: 0 g, …».
- Nella riga JSONL dei risultati si salva anche l'elenco.
- Un test fissa il formato della riga di log, come per il router.
- *Alternativa scartata*: cercare la nota nel testo della risposta. È fragile, perché dipende dalla formulazione della nota.
- *Alternativa scartata*: aggiungere un campo al risultato di `esegui_turno`. Cambierebbe la forma del contratto 2.

## Risks / Trade-offs

- **Falsi positivi**: un valore corretto viene segnalato se il modello lo converte (kcal → kJ), lo calcola (somma, differenza tra due prodotti, valore per porzione) o lo arrotonda oltre mezza unità («26 g» per 26.6). → La nota non cambia il testo e invita solo a verificare. Per i calcoli la segnalazione è giusta: in questo progetto i calcoli li fa il codice, non il modello. I casi di prova, sempre attivi, misurano quanto spesso succede.
- **Falsi negativi**: una quantità non abbinata a un nutriente passa se coincide per caso con un numero qualsiasi del turno (ad esempio «5 g» quando un messaggio dice «Trovati 5 prodotti»). Una quantità abbinata passa se coincide con lo stesso nutriente di un altro prodotto del turno, o con un numero di un testo (ad esempio lo 0 di «Yogurt greco Total 0%»). → È accettato: il controllo riduce il rischio, non lo azzera. Resta il system prompt, e la lettura delle risposte resta nel metodo del rapporto di valutazione.
- **Abbinamento sbagliato**: in una frase complessa la quantità può essere abbinata al nutriente sbagliato (ad esempio «grassi saturi 2 g» confrontato con `grassi`). Il risultato è un falso positivo, cioè una nota inutile. → Si misura con la base di partenza offline e con la serie completa.
- **Unità e formati non riconosciuti**: «grammi», «gr», «1.000 kcal» con il punto delle migliaia. → Sono limiti noti da documentare. Si possono aggiungere unità in seguito, senza cambiare l'approccio.
- **Riferimenti dalla cronologia**: un valore inventato in un turno precedente, che lì aveva già ricevuto la nota, se ripetuto risulta verificato. → Raro e accettato: nel turno in cui è comparso era già stato segnalato.

## Migration Plan

Nessuna migrazione: il controllo si attiva con il codice. Prima della modifica si esegue la serie dei casi di prova come base di partenza; dopo si ripete la serie completa e si leggono le note aggiunte, per distinguere i valori davvero inventati dai falsi positivi. Per tornare indietro si annulla il merge.
