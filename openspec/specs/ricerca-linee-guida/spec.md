# ricerca-linee-guida Specification

## Purpose

Ricerca semantica sulla collezione delle linee guida CREA, indipendente dall'agente, con un contratto di ingresso e uscita compatibile con il futuro strumento MCP `cerca_linee_guida(query, direttiva=None, k=5)` e verificabile con una valutazione riproducibile (Spec §4.4, Lez. 7).

## Requirements

### Requirement: Contratto di ingresso
La ricerca SHALL accettare `query` (testo obbligatorio), `direttiva` (facoltativa, intero da 1 a 13) e `k` (facoltativo, intero, default 5). Il risultato MUST essere un oggetto strutturato serializzabile in JSON. Gli errori previsti MUST essere restituiti nel risultato e MUST NOT essere sollevati come eccezioni verso chi chiama.

#### Scenario: Chiamata con i soli argomenti obbligatori
- **WHEN** si cerca «Quante porzioni di frutta e verdura al giorno?» senza `direttiva` né `k`
- **THEN** il risultato ha `esito` uguale a `ok` e al massimo 5 passaggi

### Requirement: Contratto di uscita
Il risultato SHALL contenere `esito` (`ok`, `nessun_risultato` o `errore`), `messaggio` (testo in italiano), `passaggi` (lista) e `nota` (testo o null). Ogni passaggio SHALL contenere `id`, `testo`, `documento`, `direttiva`, `titolo_direttiva`, `sezione`, `pagina`, `pagina_fine`, `pagina_pdf`, `punteggio`, `affidabilita`, `contiene_tabella` e `qualita_estrazione`. L'ordine dei passaggi dipende dalla modalità di ricerca.

#### Scenario: Risultato con passaggi
- **WHEN** una ricerca valida trova dei punti che raggiungono la soglia bassa
- **THEN** ogni passaggio ha tutti i campi del contratto, il `testo` è quello originale del chunk (senza prefissi per l'embedding), `affidabilita` vale `alta` o `media` e, in modalità `base`, i punteggi non crescono scorrendo la lista

#### Scenario: Compatibilità con l'agente
- **GIVEN** il risultato serializzato in JSON
- **WHEN** lo si legge come fa l'agente (lista `passaggi`, ogni elemento con `id`)
- **THEN** ogni `id` restituito è riconosciuto come citazione verificata se compare nella risposta tra parentesi quadre

#### Scenario: Ordine per modalità
- **WHEN** una ricerca valida restituisce dei passaggi
- **THEN** in modalità `base` sono ordinati per `punteggio` decrescente, in `riscrittura` per `punteggio_rrf` decrescente, in `reranking` ed `entrambe` nell'ordine del reranker oppure, se il reranking ripiega, nell'ordine della fase precedente

### Requirement: Validazione della query
Una `query` assente, vuota o fatta solo di spazi MUST produrre `esito` uguale a `errore`, con un messaggio che chiede una domanda non vuota, senza calcolare embedding né interrogare Qdrant.

#### Scenario: Query vuota
- **WHEN** si cerca con `query` uguale a `"   "`
- **THEN** `esito` è `errore`, `passaggi` è vuota e il modello di embedding non viene chiamato

### Requirement: Filtro per direttiva durante la ricerca
Se `direttiva` è indicata, il filtro SHALL essere applicato da Qdrant durante la ricerca vettoriale, non sui risultati già restituiti. Una direttiva fuori dall'intervallo 1–13 o non numerica MUST produrre un errore che elenca i valori validi con i titoli.

#### Scenario: Ricerca filtrata
- **WHEN** si cerca «Quanto sale al giorno?» con `direttiva` 7 e `k` 5
- **THEN** tutti i passaggi restituiti hanno `direttiva` uguale a 7, e sono 5 se la direttiva contiene almeno 5 chunk

#### Scenario: Direttiva inesistente
- **WHEN** si cerca con `direttiva` uguale a 14
- **THEN** `esito` è `errore` e il messaggio elenca le direttive da 1 a 13 con i loro titoli

### Requirement: Limite su k
`k` SHALL essere un intero almeno pari a 1. Un `k` superiore al massimo configurato (base 10) MUST essere ridotto al massimo, con la riduzione scritta in `nota`. Un `k` minore di 1 o non intero MUST produrre `esito` uguale a `errore`.

#### Scenario: k troppo grande
- **GIVEN** il massimo configurato uguale a 10
- **WHEN** si cerca con `k` uguale a 50
- **THEN** il risultato ha al massimo 10 passaggi e `nota` dice che `k` è stato ridotto da 50 a 10

#### Scenario: k non valido
- **WHEN** si cerca con `k` uguale a 0
- **THEN** `esito` è `errore` e il messaggio indica l'intervallo valido

### Requirement: Stesso embedding dell'ingestion
La domanda SHALL essere trasformata in vettore senza riscritture, con lo stesso modello e lo stesso prefisso per le domande registrati nella collezione. Se il modello configurato è diverso da quello della collezione, o la dimensione del vettore non coincide, la ricerca MUST restituire un errore che chiede di reindicizzare o di correggere la configurazione.

#### Scenario: Modello diverso da quello della collezione
- **GIVEN** una collezione creata con un modello diverso da quello configurato
- **WHEN** si esegue una ricerca
- **THEN** `esito` è `errore` e il messaggio nomina il modello della collezione e quello configurato

#### Scenario: Query aggiuntive con lo stesso prefisso
- **GIVEN** `RICERCA_MODALITA` uguale a `riscrittura` e un modello che genera due query aggiuntive
- **WHEN** si esegue la ricerca
- **THEN** le tre query sono trasformate in vettore con lo stesso modello e lo stesso prefisso per le domande, e la prima è la domanda originale senza modifiche

### Requirement: Errori dei servizi e risultati vuoti
La ricerca SHALL distinguere con messaggi chiari, senza traceback: collezione assente (indicare il comando di ingestion), Qdrant non raggiungibile (indicare l'URL configurato) e servizio di embedding non raggiungibile (indicare URL e modello). Una ricerca valida senza punti MUST restituire `esito` uguale a `nessun_risultato` con `passaggi` vuota.

#### Scenario: Collezione assente
- **GIVEN** Qdrant raggiungibile senza la collezione delle linee guida
- **WHEN** si esegue una ricerca
- **THEN** `esito` è `errore` e il messaggio indica di eseguire l'ingestion

#### Scenario: Qdrant spento
- **GIVEN** Qdrant non raggiungibile
- **WHEN** si esegue una ricerca
- **THEN** `esito` è `errore`, il messaggio contiene l'URL di Qdrant configurato e non compare alcun traceback

#### Scenario: Nessun punto
- **GIVEN** una collezione vuota
- **WHEN** si esegue una ricerca valida
- **THEN** `esito` è `nessun_risultato` e `passaggi` è una lista vuota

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

### Requirement: Campi della modalità nel risultato
Un risultato con `esito` `ok` o `nessun_risultato` SHALL contenere `modalita` (la modalità configurata) e `query_usate` (le query cercate, la domanda originale per prima). Nelle modalità `riscrittura` ed `entrambe` ogni passaggio SHALL contenere anche `punteggio_rrf`. I risultati con `esito` `errore` MUST restare invariati.

#### Scenario: Campi aggiunti
- **WHEN** una ricerca valida termina con `esito` `ok` o `nessun_risultato`
- **THEN** il risultato ha `modalita` con la modalità configurata e `query_usate` con la lista delle query cercate, la domanda originale per prima; `punteggio_rrf` compare solo nei passaggi delle modalità `riscrittura` ed `entrambe`

#### Scenario: Errori invariati
- **WHEN** una ricerca termina con `esito` `errore`
- **THEN** il risultato ha `esito`, `codice`, `messaggio`, `passaggi` vuota e `nota`, come prima del change

### Requirement: Valutazione per modalità
Il comando di valutazione SHALL accettare la modalità (`base`, `riscrittura`, `reranking`, `entrambe` o `tutte`) e un file di domande facoltativo. Per ogni modalità MUST scrivere un file di risultati con la modalità nell'intestazione e nel nome, senza sovrascrivere quelli delle altre. Ogni riga MUST riportare modalità, query usate, chiamate al modello, durata e ripieghi.

#### Scenario: Modalità nel nome del file
- **WHEN** si esegue la valutazione in modalità `reranking` con k 5
- **THEN** il file scritto ha `mod-reranking` nel nome e la modalità nell'intestazione, e i file delle altre modalità restano intatti

#### Scenario: Non regressione della base
- **GIVEN** la collezione arricchita usata per la valutazione ufficiale del 13/12/2026 e le due soglie a 0
- **WHEN** si esegue la valutazione in modalità `base` e la si confronta con quella valutazione
- **THEN** il confronto dichiara le esecuzioni equivalenti

#### Scenario: Astensione nelle metriche
- **WHEN** una modalità restituisce `nessun_risultato`
- **THEN** il caso è contato come lista vuota corretta se la domanda è senza risposta nel corpus, come lista vuota errata se ha una fonte attesa

### Requirement: Domande composte con copertura delle fonti
Un file versionato separato da quello delle domande esistenti SHALL contenere almeno 3 domande composte, ciascuna con almeno due fonti attese (direttiva e pagine lette nel PDF prima di qualsiasi ricerca) in direttive diverse. Per queste domande la valutazione MUST riportare la copertura: quante fonti attese compaiono nei primi k. Il file delle domande esistenti MUST NOT cambiare.

#### Scenario: Copertura parziale
- **GIVEN** una domanda composta con fonti attese nelle direttive 3 e 9
- **WHEN** i primi k passaggi contengono una fonte pertinente della direttiva 3 e nessuna della direttiva 9
- **THEN** la copertura della domanda è 1 su 2

#### Scenario: Metriche separate
- **WHEN** si valutano insieme domande esistenti e composte
- **THEN** Hit@k e MRR@k sono calcolati sulle domande esistenti con fonte attesa, la copertura sulle composte

### Requirement: Confronto delle quattro modalità
Con la modalità `tutte` la valutazione SHALL eseguire le quattro modalità sulle stesse domande e scrivere un confronto con, per modalità: Hit@k, MRR@k, copertura delle composte, liste vuote corrette ed errate, chiamate al modello, latenza media e massima, ripieghi e domande migliorate o peggiorate rispetto a `base`. Il confronto MUST accettare più di due file e i file prodotti prima del change.

#### Scenario: Comando unico
- **GIVEN** la collezione indicizzata, Qdrant e LM Studio con il modello generativo caricato
- **WHEN** si esegue la valutazione con modalità `tutte` e k 5
- **THEN** vengono scritti quattro file di risultati e un documento di confronto con una colonna per modalità

#### Scenario: File precedenti al change
- **GIVEN** un file di risultati scritto prima del change, senza modalità né chiamate al modello
- **WHEN** lo si confronta con un file nuovo
- **THEN** il confronto lo tratta come modalità `base` senza chiamate al modello e produce le metriche senza errori

#### Scenario: Domanda peggiorata
- **GIVEN** una domanda con la fonte attesa in posizione 1 in `base` e assente nei primi k in `reranking`
- **WHEN** si esegue il confronto
- **THEN** la domanda è elencata tra le peggiorate della modalità `reranking`

### Requirement: Il punteggio non prova la risposta
Il `punteggio` SHALL essere sempre la similarità coseno restituita da Qdrant e MUST NOT essere presentato come prova che il passaggio contenga la risposta, nemmeno con `affidabilita` `alta`. Le soglie decidono solo quali passaggi escludere e quale affidabilità assegnare.

#### Scenario: Domanda senza risposta sopra la soglia bassa
- **GIVEN** la soglia bassa 0.70, la soglia alta 0.74 e una domanda senza risposta nel corpus con punteggio migliore 0.719
- **WHEN** si esegue la ricerca in modalità `base`
- **THEN** il risultato ha `esito` `ok`, i passaggi con punteggio almeno 0.70 hanno `affidabilita` `media` e la `nota` invita a verificarli sulla fonte

### Requirement: Soglie e affidabilità nella valutazione
La valutazione SHALL riportare nell'intestazione e nel file dei risultati le soglie usate, e per ogni passaggio la sua `affidabilita`. Una domanda del file può indicare un filtro per direttiva: la valutazione MUST usarlo nella ricerca e riportarlo nella riga. Il nome del file MUST distinguere le valutazioni con soglie diverse.

#### Scenario: Soglie nell'intestazione
- **GIVEN** la soglia bassa 0.70 e la soglia alta 0.74
- **WHEN** si esegue la valutazione con k 5
- **THEN** l'intestazione della tabella riporta le due soglie e ogni passaggio nel JSONL ha la sua `affidabilita`

#### Scenario: Valutazioni con e senza soglie
- **WHEN** si esegue la valutazione prima con le soglie a 0 e poi con le soglie calibrate, nello stesso minuto
- **THEN** i due file hanno nomi diversi e nessuno sovrascrive l'altro

#### Scenario: Filtro per direttiva di una domanda
- **GIVEN** una domanda con filtro sulla direttiva 6
- **WHEN** la valutazione la esegue
- **THEN** ogni passaggio restituito ha `direttiva` 6 e la riga riporta il filtro
