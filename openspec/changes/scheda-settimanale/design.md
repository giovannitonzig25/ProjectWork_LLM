# Design

## Context

Il ramo `scheda` (D25) è una procedura fissa in `agente/grafo/scheda.py`. Il modello interviene solo per estrarre il profilo e per scrivere la risposta.

`Compositore.pasto()` compone un pasto a partire dai componenti di `config/ripartizione.json`:
- per ogni componente sceglie un alimento: il primo non ancora usato nella giornata;
- divide le kcal con `_ripartisci`, rispettando le porzioni massime (`_massimo`).

Gli strumenti li chiama il codice e passano da `chiama()` in `grafo.py`, con il tetto `SCHEDA_MAX_CHIAMATE` (40).

Altri punti che vincolano la progettazione:
- **Controllo dei valori (D23)**: `grafo/valori.py` cerca ogni quantità in `g` o `kcal` della risposta tra i numeri dei messaggi precedenti, tra cui il `ToolMessage` `bozza_scheda`. Se sulla stessa riga una parola come «proteine» o «grassi» precede la quantità, la confronta solo con quel nutriente.
- **Tabella CREA**: ha 34 voci in 9 gruppi, raggruppate per gruppo e non per tipo. In `carne` ci sono pollo, tacchino e manzo; in `pesce` anche il tonno in salamoia; in `latticini` anche il latte.
- **Fonte delle frequenze**: Tabella 9.1 delle Linee guida 2018, pp. 130–132 (PDF CREA). Ha tre colonne, 1500, 2000 e 2500 kcal/die:

  | Tipo | 1500 | 2000 | 2500 |
  |---|---|---|---|
  | carne rossa | 1 | 1 | 1 |
  | carne bianca | 1 | 2 | 3 |
  | pesce | 2 | 2 | 3 |
  | pesce conservato | 0 | 1 | 1 |
  | uova | 2 | 3 | 4 |
  | legumi | 3 | 3 | 3 |
  | formaggi | 3 | 3 | 3 |
  | **totale** | 12 | 15 | 18 |

## Goals / Non-Goals

**Goals:**
- riusare `pasto()`, `_ripartisci` e `_massimo` così come sono, cambiando solo la scelta degli alimenti e il ciclo sui giorni;
- restare sotto le 40 chiamate agli strumenti anche con 7 giorni;
- tenere la parte del modello corta, entro il contesto di 8192 token.

**Non-Goals:**
- obiettivi di peso, percorsi nel tempo, frequenze giornaliere di frutta, verdura e latte (resta la composizione dei pasti di oggi);
- nuove voci nella tabella degli alimenti (passo facoltativo, fuori da questo change);
- modifiche ai server MCP o al contratto 2.

## Decisions

### 1. Tipi proteici in configurazione, filtrati per nome sulla tabella
`ripartizione.json` ha una sezione `fonti_proteiche`:
- `fonte`: il riferimento alla Tabella 9.1 con le pagine;
- `livelli`: `[1500, 2000, 2500]`;
- `tipi`: un elenco ordinato in cui ogni voce ha `id`, `etichetta`, `gruppo`, `nomi` facoltativi e `volte` (livello → numero).

Esempi:
- `carne_bianca` = gruppo `carne` con nomi `pollo` e `tacchino`;
- `formaggi` = gruppo `latticini` con nomi `ricotta`, `mozzarella` e `fiocchi di formaggio`.

Il filtro per nome lo applica il codice sui risultati di `cerca_alimento` per gruppo, senza distinguere maiuscole e accenti (`normalizza`), invece di fare una chiamata per ogni nome. Così le chiamate restano circa 1 per il fabbisogno, 9 per i gruppi e fino a 14 per il catalogo.
*Alternativa scartata*: un campo `tipo` in `alimenti.json`. Avrebbe cambiato lo schema della tabella e la spec `strumenti-scheda`, per un'informazione che serve solo al piano.

### 2. Colonna più vicina al fabbisogno
Si sceglie il livello con la minima |fabbisogno − livello|; a parità si prende il più basso. È la stessa logica illustrativa della Tabella 9.1, che collega le frequenze al livello calorico. I numeri della colonna si riportano così come sono.
*Alternativa scartata*: riscalare le frequenze a 14. Avrebbe prodotto numeri che non sono nella fonte.

### 3. Calendario delle porzioni proteiche
1. Si parte dalle volte della colonna per i tipi disponibili. Un tipo è disponibile se, dopo allergeni ed esclusioni, ha almeno un alimento.
2. Le volte dei tipi non disponibili vanno, una alla volta e nell'ordine della configurazione, ai tipi disponibili con il margine più ampio rispetto al loro massimo nella Tabella 9.1, cioè il valore più alto tra le tre colonne. Le volte che restano sono dichiarate in un avviso.
3. Le porzioni (N in totale) si dividono tra i 14 pasti principali, nell'ordine pranzo 1, cena 1, pranzo 2, … Ogni pasto riceve ⌊N/14⌋ porzioni, più una per i primi N mod 14 pasti distribuiti a intervalli regolari (indice `round(i·14/r)`).
4. La sequenza dei tipi si costruisce scegliendo ogni volta il tipo con più porzioni rimaste, diverso dal precedente; a parità vince l'ordine della configurazione. Si riempiono i pasti nell'ordine, senza due porzioni dello stesso tipo nello stesso pasto quando è evitabile.

In un pasto con due porzioni ognuna ha metà della quota proteica. Un pasto con zero porzioni lascia la quota agli altri componenti, perché `_ripartisci` normalizza sulle quote presenti.

### 4. Rotazione con puntatore per componente
Il `Compositore` tiene un puntatore per ogni chiave di scelta:
- per la tabella, la chiave è il componente (gruppi e nomi); per le proteine è il tipo;
- per il catalogo, la chiave è la categoria.

I candidati sono gli alimenti filtrati per `nomi`, se ce ne sono, altrimenti tutto il gruppo, sempre dopo le esclusioni. Partendo dal puntatore si prende il primo candidato non usato nella giornata, poi il primo non usato nel pasto, poi quello al puntatore; dopo la scelta il puntatore avanza. Con lo stesso profilo il piano è sempre identico.

Il catalogo verifica gli allergeni di tutti i candidati una sola volta, grazie alla cache per categoria, e poi ruota sui prodotti ammessi. Il pranzo passa a nomi `pasta` e `riso` per il primo e `pane` per il secondo; la cena resta pane, riso e fonti proteiche.

### 5. Esclusione per nome degli alimenti non UE
Gli elementi di `allergeni` che non sono tra i 14 allergeni UE diventano «termini da evitare». Un alimento della tabella è escluso se una parola del suo nome normalizzato comincia con la radice del termine. La radice è il termine senza l'ultima lettera quando ha più di 4 lettere: `fagioli` → `fagiol`, che copre anche `fagiolo`.
- Gli errori, se ci sono, vanno verso l'esclusione eccessiva (`mele` esclude anche `melanzane`). È la direzione prudente, ed è un limite documentato.
- Con almeno un termine da evitare non si propongono prodotti del catalogo, perché il catalogo non ha gli ingredienti; si usano i `sostituti`, con un avviso. È la stessa regola di «non verificabile ≠ assente».

### 6. Tabelle dal codice, introduzione dal modello
`componi()` produce la bozza completa, con `giorni`, frequenze, avvisi ed esclusi. La bozza resta nel `ToolMessage` come riferimento per D23.
- `redigi` manda al modello solo `riepilogo(bozza)`: profilo, fabbisogno, macronutrienti, frequenze, avvisi, esclusi e linee guida.
- La risposta è: testo del modello + `\n\n` + `tabelle_markdown(bozza)`. Il controllo finale e l'avvertenza restano come oggi.
- Le tabelle hanno le colonne Pasto | Alimento | Quantità | kcal e nessuna parola di nutriente nelle righe. Così l'abbinamento di D23 confronta i grammi con tutti i numeri e le kcal con `energia_kcal`.

*Alternativa scartata*: far scrivere tutto al modello. Circa 140 righe con grammi e kcal da ricopiare: troppo contesto, troppo tempo e rischio di errori.

### 7. Riga degli esclusi
`tabelle_markdown` comincia con «**Esclusi dal piano:** latte, fagioli», oppure con «**Esclusi dal piano:** nessuno (non hai indicato allergie o alimenti da evitare)». La riga sta nella parte scritta dal codice e non dipende dal modello.

### 8. Carboidrati e fibre nell'abbinamento dei valori (D23)
Emerso il 12/12 ripetendo i casi del piano: l'introduzione scriveva «61 g di grassi e 252 g di carboidrati». «Carboidrati» non era tra le parole dei nutrienti, che erano solo quelle del catalogo. Così 252 g veniva abbinato ai grassi che lo precedono sulla stessa riga e finiva tra i valori non verificati, anche se coincide con i carboidrati di `calcola_fabbisogno`.
- Si aggiungono a `PAROLA_NUTRIENTE` la radice «carboidrat» e la parola «fibre», con le chiavi `carboidrati` e `fibre` dei risultati di `calcola_fabbisogno` e `cerca_alimento`.
- «fibre» è una parola intera, non una radice: nel catalogo c'è il prodotto «Frutta e fibra», e il suo nome non deve diventare un nutriente.

*Alternative scartate*: lasciarlo come limite noto (la nota «⚠» compare in fondo a un piano corretto); togliere i grammi dei macronutrienti dal riepilogo (l'introduzione non potrebbe più riportarli); dare la precedenza al nutriente che segue la quantità senza il «di» (cambia l'abbinamento di tutti i casi già verificati).

## Risks / Trade-offs

- [Risposta lunga, circa 12 mila caratteri] → la scrive il codice; il modello riceve solo il riepilogo. Il tempo del turno si misura nei casi di prova.
- [Ripetizioni visibili: 1 tipo di uovo, 3 legumi] → limite dichiarato; ampliare `alimenti.json` è un passo facoltativo successivo.
- [Radice troppo larga nell'esclusione per nome] → l'esclusione eccessiva è la direzione prudente; limite nel README.
- [L'estrazione del profilo può perdere un'allergia detta molti turni prima] → la riga «Esclusi dal piano» la rende visibile; caso di prova su più turni.
- [Due fonti proteiche nello stesso pasto, con i totali 15 e 18, possono sembrare insolite] → è la conseguenza dei numeri della fonte, che riportiamo senza ritoccarli; le spiegano le note della tabella delle frequenze.
- [Con fabbisogni bassi le fonti proteiche scendono sotto la porzione standard (legumi 20–45 g secchi) e il riso della cena resta piccolo (15–25 g crudo, verso le 1500 kcal)] → limite dichiarato. Il minimo di una porzione standard, provato il 12/12, riduce pasta e pane a 5–10 g sotto le 1500 kcal. La Tabella 9.1 gestisce i fabbisogni bassi con meno porzioni, non con porzioni più grandi.
- [Una regola nuova del router può spostare altri messaggi] → voce in ambito per le dichiarazioni di allergia fatte da sole; si verificano di nuovo i primi turni e i casi fuori ambito.
- [SCHEDA_MAX_CHIAMATE] → stima di circa 24–28 chiamate, più le 4 ricerche quando ci sarà il Retrieval; un test lo misura.

## Migration Plan

Branch `feature/agente-scheda-settimana`, tag `prima-settimana` come punto di ritorno. Il formato della risposta (contratto 2) non cambia: cambia solo il contenuto Markdown del testo.
