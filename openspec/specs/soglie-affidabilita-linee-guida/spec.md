# soglie-affidabilita-linee-guida Specification

## Purpose

Soglie sulla similarità coseno nella ricerca delle linee guida CREA: esclusione dei passaggi poco simili, lista vuota dichiarata quando non resta nulla, affidabilità `alta` o `media` per ogni passaggio e calibrazione riproducibile delle soglie sui risultati della valutazione (Lez. 8, esercizio 4).

## Requirements

### Requirement: Soglie dalla configurazione
La ricerca SHALL leggere `RICERCA_SOGLIA_BASSA` e `RICERCA_SOGLIA_ALTA`, numeri decimali tra 0 e 1. Se mancano o sono vuote valgono i default calibrati. Un valore non numerico o fuori intervallo, oppure una soglia bassa maggiore della alta, MUST rendere la configurazione non valida, con un messaggio che nomina la variabile.

#### Scenario: Soglie assenti
- **GIVEN** le due variabili non impostate
- **WHEN** si carica la configurazione
- **THEN** le soglie sono i default calibrati, con la bassa non maggiore della alta

#### Scenario: Soglia non numerica
- **GIVEN** `RICERCA_SOGLIA_BASSA` uguale a `alta`
- **WHEN** si carica la configurazione
- **THEN** la configurazione è rifiutata con un messaggio che nomina `RICERCA_SOGLIA_BASSA`

#### Scenario: Soglie invertite
- **GIVEN** `RICERCA_SOGLIA_BASSA` uguale a 0.8 e `RICERCA_SOGLIA_ALTA` uguale a 0.7
- **WHEN** si carica la configurazione
- **THEN** la configurazione è rifiutata con un messaggio che nomina le due variabili

#### Scenario: Virgola decimale
- **GIVEN** `RICERCA_SOGLIA_ALTA` uguale a `0,74`
- **WHEN** si carica la configurazione
- **THEN** la configurazione è rifiutata con un messaggio che chiede il punto come separatore decimale

### Requirement: Esclusione sotto la soglia bassa
In ogni modalità, un passaggio con `punteggio` minore della soglia bassa MUST NOT comparire nel risultato. L'esclusione SHALL avvenire sui candidati della ricerca vettoriale, dopo la fusione RRF e prima del reranking. Il reranker MUST NOT ricevere candidati esclusi. Un passaggio con `punteggio` uguale alla soglia bassa resta.

#### Scenario: Passaggi sotto soglia in base
- **GIVEN** la modalità `base`, la soglia bassa 0.70 e una ricerca che trova punteggi 0.75, 0.71, 0.69
- **WHEN** la ricerca termina
- **THEN** il risultato contiene solo i due passaggi con punteggio 0.75 e 0.71, nello stesso ordine

#### Scenario: Punteggio uguale alla soglia
- **GIVEN** la soglia bassa 0.70 e un passaggio con punteggio 0.70
- **WHEN** la ricerca termina
- **THEN** il passaggio è nel risultato

#### Scenario: Reranking solo sui candidati ammessi
- **GIVEN** la modalità `reranking`, la soglia bassa 0.70 e 15 candidati di cui 4 con punteggio almeno 0.70
- **WHEN** si esegue la ricerca
- **THEN** il prompt del reranker contiene solo i 4 candidati ammessi

### Requirement: Lista vuota dichiarata per soglia
Se nessun candidato raggiunge la soglia bassa, il risultato SHALL avere `esito` `nessun_risultato` e `passaggi` vuota, senza `codice`. Il `messaggio` MUST dire che nessun passaggio raggiunge la soglia, con il suo valore. Il modello generativo del reranking MUST NOT essere chiamato.

#### Scenario: Domanda senza risposta sotto soglia
- **GIVEN** la soglia bassa 0.70 e una domanda i cui candidati hanno tutti punteggio minore di 0.70
- **WHEN** si esegue la ricerca
- **THEN** `esito` è `nessun_risultato`, `passaggi` è vuota, non c'è `codice` e il `messaggio` nomina la soglia 0.70

#### Scenario: Nessuna chiamata al reranker
- **GIVEN** la modalità `entrambe` e tutti i candidati fusi sotto la soglia bassa
- **WHEN** si esegue la ricerca
- **THEN** il modello generativo è chiamato solo per la riscrittura, e il risultato è `nessun_risultato`

#### Scenario: Collezione vuota distinta dalla soglia
- **GIVEN** una collezione senza punti
- **WHEN** si esegue una ricerca valida
- **THEN** `esito` è `nessun_risultato` con il messaggio che non è stato trovato nessun passaggio, senza riferimenti alla soglia

### Requirement: Affidabilità di ogni passaggio
Ogni passaggio restituito SHALL avere `affidabilita` uguale ad `alta` se il `punteggio` è almeno la soglia alta, a `media` altrimenti. L'affidabilità MUST NOT cambiare l'ordine dei passaggi stabilito dalla modalità.

#### Scenario: Due fasce
- **GIVEN** la soglia bassa 0.70 e la soglia alta 0.74
- **WHEN** la ricerca restituisce passaggi con punteggio 0.80, 0.74 e 0.72
- **THEN** i primi due hanno `affidabilita` `alta` e il terzo `media`

#### Scenario: Ordine del reranker conservato
- **GIVEN** la modalità `reranking` e un reranker che mette prima un passaggio `media` e poi uno `alta`
- **WHEN** la ricerca termina
- **THEN** i passaggi restano nell'ordine del reranker, ciascuno con la propria affidabilità

### Requirement: Affidabilità media dichiarata nella nota
Quando almeno un passaggio ha `affidabilita` `media`, la `nota` SHALL elencarne gli id e dire di verificarli sulla fonte. Questa parte MUST seguire la riduzione di k e i ripieghi. Le parti già presenti nella nota MUST essere conservate.

#### Scenario: Nota con k ridotto e affidabilità media
- **GIVEN** `RICERCA_K_MAX` uguale a 10 e una ricerca con `k` 20 che restituisce un passaggio `media`
- **WHEN** la ricerca termina
- **THEN** la `nota` contiene prima la riduzione di k e poi l'id del passaggio `media` con l'invito a verificarlo sulla fonte

#### Scenario: Solo passaggi alta
- **WHEN** tutti i passaggi hanno `affidabilita` `alta`, k non è ridotto e non ci sono ripieghi
- **THEN** la `nota` è null

### Requirement: Soglie disattivabili
Con entrambe le soglie a 0 la ricerca SHALL restituire gli stessi passaggi, nello stesso ordine e con gli stessi punteggi, della ricerca precedente al change, ciascuno con `affidabilita` `alta`.

#### Scenario: Soglie a zero
- **GIVEN** `RICERCA_SOGLIA_BASSA` e `RICERCA_SOGLIA_ALTA` uguali a 0 e la modalità `base`
- **WHEN** si cerca «Qual è la ricetta del tiramisù?» con k 5
- **THEN** il risultato ha `esito` `ok`, 5 passaggi e tutti con `affidabilita` `alta`

### Requirement: Domande per la calibrazione
Un file versionato separato SHALL contenere le domande per calibrare le soglie: almeno 5 senza risposta, con l'assenza verificata sul testo dei chunk prima di qualsiasi ricerca; almeno una con risposta che non sta in `domande.json`; almeno due con un filtro per direttiva. `domande.json` e `domande_composte.json` MUST NOT cambiare.

#### Scenario: Domanda con filtro
- **GIVEN** una domanda del file con fonte attesa nella direttiva 1 e filtro sulla direttiva 1
- **WHEN** la valutazione la esegue
- **THEN** la ricerca è filtrata sulla direttiva 1 e la riga dei risultati riporta il filtro usato

#### Scenario: File esistenti invariati
- **WHEN** si confronta il change con il branch di partenza
- **THEN** `domande.json` e `domande_composte.json` non hanno differenze

### Requirement: Calibrazione delle soglie dai risultati
Un comando SHALL leggere uno o più file di risultati di valutazioni senza soglie e, senza servizi, calcolare per ogni coppia di soglie di una griglia: liste vuote corrette ed errate, fonti attese perse e fonti attese nelle due fasce. MUST scrivere una tabella e indicare la coppia scelta con il criterio fissato nel design. File con soglie attive MUST essere rifiutati.

#### Scenario: Fonte persa
- **GIVEN** una domanda con la fonte attesa in posizione 2 e punteggio 0.709
- **WHEN** la calibrazione valuta la soglia bassa 0.71
- **THEN** la domanda è contata tra le fonti perse per quella soglia

#### Scenario: Lista vuota corretta
- **GIVEN** una domanda senza risposta con punteggio migliore 0.698
- **WHEN** la calibrazione valuta la soglia bassa 0.70
- **THEN** la domanda è contata tra le liste vuote corrette

#### Scenario: File con soglie attive
- **GIVEN** un file di risultati scritto con la soglia bassa 0.70
- **WHEN** lo si passa al comando di calibrazione
- **THEN** il comando termina con un messaggio che chiede una valutazione con le soglie a 0, senza produrre la tabella

#### Scenario: Ripetibilità
- **WHEN** si esegue due volte la calibrazione sugli stessi file
- **THEN** le due tabelle e la coppia scelta sono identiche
