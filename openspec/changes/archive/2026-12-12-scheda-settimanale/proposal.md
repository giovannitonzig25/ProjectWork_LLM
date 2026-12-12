# Proposal

## Why

La scheda di oggi (D25) è **una sola giornata**: a parità di allergeni propone sempre gli stessi alimenti, e per seguirla nel tempo bisognerebbe ripetere ogni giorno lo stesso menù. L'utente (11/12/2026) vuole un piano da seguire **a lungo termine**, come quello che si riceve da un nutrizionista: una settimana varia, con colazione, spuntino, pranzo, merenda e cena, e fonti proteiche alternate secondo le frequenze delle Linee guida CREA. Ogni alimento a cui l'utente si è dichiarato allergico nella conversazione, anche prima di chiedere il piano, deve restare fuori dal piano.

## What Changes

- **Piano di 7 giorni × 5 pasti** al posto della giornata singola. Ogni pasto ha la stessa quota di kcal di oggi (da `calcola_fabbisogno`), con porzioni e massimi calcolati dal codice come adesso.
- **Rotazione deterministica** degli alimenti nella settimana: cereali, verdura, frutta e prodotti del catalogo cambiano da un giorno all'altro, se il gruppo ha alternative. A parità di dati il piano è identico.
- **Frequenze settimanali delle fonti proteiche** dalla **Tabella 9.1 delle Linee guida CREA 2018** (pp. 130–132): carne rossa, carne bianca, pesce, pesce conservato, uova, legumi, formaggi. Il codice usa la colonna (1500, 2000 o 2500 kcal/die) più vicina al fabbisogno calcolato e distribuisce le porzioni sui 14 pranzi e cene. In un pasto le porzioni possono essere 0, 1 o 2, perché i totali della tabella (12, 15, 18) non fanno 14.
- **Esclusione degli alimenti non UE** dichiarati dall'utente (es. fagioli), per nome, su tutta la tabella degli alimenti. Sui prodotti del catalogo l'esclusione non si può verificare, perché il catalogo non ha gli ingredienti: si usano i sostituti della tabella, con un avviso.
- **Riga «Esclusi dal piano: …»** scritta dal codice in cima al piano, perché l'utente veda cosa è stato ricavato dalla conversazione, compresi gli allergeni dichiarati in turni precedenti.
- **Tabelle del piano scritte dal codice** in Markdown. Il modello scrive solo l'introduzione e i consigli, a partire da un riepilogo senza i 35 pasti. Il controllo dei valori (D23) e quello delle citazioni restano attivi su tutta la risposta.
- **Testi fissi**: avvertenza "piano settimanale indicativo"; il testo che chiede i dati mancanti invita anche a indicare gli alimenti da evitare. La frase iniziale non cambia, perché il router la usa per il seguito.
- **Router**: due righe in `config/ambito.txt`.
  - Un piano per adulti sani resta di categoria `scheda` anche con allergie dichiarate, perché escluderle è un controllo dei dati e non un'indicazione medica.
  - Una dichiarazione di allergia fatta da sola, senza sintomi né terapie, è in ambito. Nella seconda serie con Gemma dell'11/12 la prima riga aveva spostato «Sono allergico ai fagioli.» nel fuori ambito, 2 volte su 2.
- **Abbinamenti** delle fonti proteiche nei pasti con due porzioni: uova e formaggi, legumi e tonno.
- **Leggibilità delle tabelle**:
  - lo stato del peso è scritto come indicazione pratica («da crudo», «da secco», «senza scarti»), con una nota «Come pesare»;
  - la marca è accorciata;
  - un prodotto del catalogo già usato nel giorno lascia il posto al sostituto.
- Nessuna modifica ai server MCP, al codice del router, al contratto 2 o agli altri rami del grafo.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `scheda-alimentare`:
  - composizione su 7 giorni con rotazione;
  - frequenze settimanali delle fonti proteiche;
  - esclusione degli alimenti non UE e regola prudente sul catalogo;
  - riga degli esclusi;
  - tabelle scritte dal codice e redazione dal riepilogo;
  - avvertenza settimanale;
  - profilo con gli alimenti da evitare;
  - cena con due cereali e fonte proteica dal calendario.
- `router-ambito`:
  - una richiesta di piano con allergie dichiarate resta di categoria `scheda`. Nella prova con Gemma dell'11/12 «Mi prepari un piano alimentare? … Sono allergico al latte» era finita fuori ambito, come se fosse una richiesta medica;
  - una dichiarazione di allergia fatta da sola è in ambito: dopo la regola precedente, il primo turno dei casi su più turni veniva rifiutato.
- `controllo-valori`:
  - carboidrati e fibre, che arrivano dagli strumenti della scheda, entrano tra i nutrienti dell'abbinamento. Nella ripetizione dei casi del piano del 12/12 «61 g di grassi e 252 g di carboidrati» veniva abbinato ai grassi, e il valore giusto finiva tra quelli non verificati, con la nota «⚠» in fondo al piano.

## Impact

- **Codice**: `agente/grafo/scheda.py` (compositore, calendario, esclusioni, tabelle); `agente/grafo/grafo.py` (nodi `componi_scheda` e `redigi`); `agente/grafo/prompt.py` (prompt della redazione e del profilo, avvertenza); `agente/grafo/valori.py` (parole dei nutrienti).
- **Configurazione**: `agente/config/ripartizione.json` (`settimana`, `fonti_proteiche` con le frequenze, la fonte e gli abbinamenti, composizione di pranzo e cena, sostituti della colazione); `agente/config/ambito.txt` (piano con allergie dichiarate).
- **Test**: `tests/test_scheda.py` (riscrittura delle verifiche sulla bozza), più i test sul calendario e sulle esclusioni; `tests/test_valori.py` (carboidrati e fibre).
- **Casi di prova**: aggiornamento dei 3 casi della scheda; nuovi casi su più turni con l'allergia ai fagioli e al latte.
- **Documentazione**: `agente/README.md`, `docs/agente.md` (diario e D26).
- **Rischi**:
  - la risposta è molto più lunga, circa 35 pasti, ma la scrive il codice;
  - va misurato il tempo del turno;
  - le parole dei nutrienti nelle righe delle tabelle possono confondere l'abbinamento del controllo dei valori, quindi le tabelle non le usano;
  - la tabella CREA ha poche voci per gruppo (3 legumi, 1 uovo): in 7 giorni le ripetizioni si notano.
