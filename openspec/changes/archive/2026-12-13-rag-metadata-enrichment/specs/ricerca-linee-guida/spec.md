## ADDED Requirements

### Requirement: Filtro per presenza di tabelle
La ricerca SHALL accettare un filtro facoltativo `contiene_tabella` (vero o falso), applicato da Qdrant durante la ricerca vettoriale e combinabile con `direttiva` (entrambe le condizioni MUST valere). Senza filtro i risultati MUST restare identici a prima. Un valore non booleano MUST produrre `esito` uguale a `errore`. Il filtro MUST NOT entrare nei parametri del futuro strumento MCP.

#### Scenario: Solo chunk con tabella
- **WHEN** si cerca «Quali alimenti contengono sale nascosto?» con `contiene_tabella` vero e `k` 5
- **THEN** tutti i passaggi restituiti, al massimo 5, hanno `contiene_tabella` vero

#### Scenario: Filtri combinati
- **WHEN** si cerca «Quanto sale al giorno?» con `direttiva` 7 e `contiene_tabella` vero
- **THEN** ogni passaggio ha `direttiva` uguale a 7 e `contiene_tabella` vero

#### Scenario: Esclusione delle tabelle
- **WHEN** si cerca con `contiene_tabella` falso
- **THEN** nessun passaggio restituito ha `contiene_tabella` vero

#### Scenario: Filtro assente
- **GIVEN** la stessa collezione
- **WHEN** si cerca la stessa domanda senza `contiene_tabella`
- **THEN** passaggi, ordine e punteggi coincidono con quelli della ricerca senza il nuovo parametro

#### Scenario: Nessun chunk soddisfa i filtri
- **WHEN** si cerca con una combinazione di `direttiva` e `contiene_tabella` che nessun chunk soddisfa
- **THEN** `esito` è `nessun_risultato`, `passaggi` è vuota e il messaggio nomina i filtri applicati

#### Scenario: Valore non valido
- **WHEN** si cerca con `contiene_tabella` uguale a `"forse"`
- **THEN** `esito` è `errore`, il messaggio indica i valori ammessi e il modello di embedding non viene chiamato

### Requirement: Tabella non significa affidabilità
Il filtro e il campo `contiene_tabella` SHALL descrivere solo la struttura del chunk. La ricerca MUST NOT modificare il `punteggio`, l'ordine dei passaggi o `qualita_estrazione` in base alla presenza di una tabella.

#### Scenario: Chunk con tabella degradata
- **GIVEN** un chunk con `contiene_tabella` vero e `qualita_estrazione` uguale a `degradata`
- **WHEN** viene restituito da una ricerca filtrata per tabelle
- **THEN** il passaggio riporta `qualita_estrazione` uguale a `degradata` e il suo punteggio è la similarità coseno restituita da Qdrant

### Requirement: Confronto riproducibile tra valutazioni
Un comando SHALL confrontare due file di risultati della valutazione sulle stesse domande, senza servizi. Per ogni domanda MUST riportare fonti recuperate, posizione e punteggio della fonte attesa nelle due esecuzioni ed esito (migliorata, peggiorata, invariata). Per ciascuna esecuzione MUST riportare Hit@k e MRR@k. Le differenze di punteggio entro una tolleranza configurabile MUST valere come uguali; timestamp e durate MUST NOT essere confrontati.

#### Scenario: Esecuzioni equivalenti
- **GIVEN** due file con gli stessi passaggi nelle stesse posizioni e punteggi che differiscono di meno della tolleranza
- **WHEN** si esegue il confronto
- **THEN** tutte le domande risultano invariate e il comando dichiara le esecuzioni equivalenti

#### Scenario: Fonte attesa salita
- **GIVEN** una domanda con la fonte attesa assente nei primi k della prima esecuzione e in posizione 2 nella seconda
- **WHEN** si esegue il confronto
- **THEN** la domanda risulta migliorata, e Hit@k e MRR@k della seconda esecuzione ne tengono conto (MRR con 1/2 per quella domanda)

#### Scenario: Domande diverse
- **WHEN** i due file non contengono le stesse domande
- **THEN** il comando termina con un messaggio che elenca le domande non comuni, senza produrre il confronto

## MODIFIED Requirements

### Requirement: CLI di interrogazione
Un comando da terminale SHALL eseguire la ricerca con domanda, direttiva facoltativa, filtro facoltativo per tabelle e k. Per ogni passaggio stampa posizione, punteggio, id, direttiva, sezione, pagine ed estratto del testo. Con un'opzione stampa invece il risultato JSON completo del contratto. Il comando MUST funzionare senza l'agente.

#### Scenario: Interrogazione da terminale
- **GIVEN** la collezione indicizzata, Qdrant e LM Studio attivi
- **WHEN** si esegue la CLI con «Quanto sale al giorno?», direttiva 7 e k 3
- **THEN** il terminale mostra 3 passaggi della direttiva 7, ciascuno con id, sezione, pagina e punteggio

#### Scenario: Interrogazione con filtro per tabelle
- **GIVEN** la collezione indicizzata, Qdrant e LM Studio attivi
- **WHEN** si esegue la CLI con «Quanto sale al giorno?», direttiva 7 e l'opzione che limita la ricerca ai chunk con tabella
- **THEN** ogni passaggio stampato è della direttiva 7 ed è segnalato come tabella

### Requirement: Valutazione riproducibile del retrieval
Un comando SHALL valutare la ricerca su un file versionato con almeno 8 domande con fonte attesa (direttiva e pagine lette nel PDF) e 2 senza risposta. MUST scrivere nella repository una tabella con domanda, fonte attesa, posizione e punteggio del primo passaggio pertinente, punteggio migliore, presenza nei primi k, configurazione e osservazioni. La configurazione MUST indicare l'arricchimento del testo registrato nella collezione valutata.

#### Scenario: Passaggio pertinente
- **GIVEN** una domanda con fonte attesa direttiva 7, pagine stampate 101–102
- **WHEN** un passaggio restituito ha direttiva 7 e pagine 102–103
- **THEN** è considerato pertinente, perché la direttiva coincide e le pagine si sovrappongono; un passaggio della direttiva 6 non lo è

#### Scenario: Esecuzione della valutazione
- **GIVEN** la collezione indicizzata e il file delle domande
- **WHEN** si esegue il comando di valutazione con k uguale a 5
- **THEN** viene scritta una tabella con una riga per domanda e il riepilogo «fonte attesa trovata in X casi su N»; le domande senza risposta riportano solo il punteggio migliore

#### Scenario: Ripetibilità
- **GIVEN** la stessa collezione e la stessa configurazione
- **WHEN** si esegue due volte la valutazione
- **THEN** le posizioni e i punteggi sono gli stessi nelle due tabelle

#### Scenario: Configurazioni distinguibili
- **GIVEN** una valutazione eseguita sulla collezione senza arricchimento e una sulla collezione arricchita
- **WHEN** si confrontano i file prodotti
- **THEN** intestazione e nome di ciascun file indicano l'arricchimento della collezione, e nessuna delle due esecuzioni sovrascrive i file dell'altra
