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
Il risultato SHALL contenere `esito` (`ok`, `nessun_risultato` o `errore`), `messaggio` (testo in italiano), `passaggi` (lista) e `nota` (testo o null). Ogni passaggio SHALL contenere `id`, `testo`, `documento`, `direttiva`, `titolo_direttiva`, `sezione`, `pagina`, `pagina_fine`, `pagina_pdf`, `punteggio`, `contiene_tabella` e `qualita_estrazione`. I passaggi sono ordinati per `punteggio` decrescente.

#### Scenario: Risultato con passaggi
- **WHEN** una ricerca valida trova dei punti
- **THEN** ogni passaggio ha tutti i campi del contratto, il `testo` è quello originale del chunk (senza prefissi per l'embedding) e i punteggi non crescono scorrendo la lista

#### Scenario: Compatibilità con l'agente
- **GIVEN** il risultato serializzato in JSON
- **WHEN** lo si legge come fa l'agente (lista `passaggi`, ogni elemento con `id`)
- **THEN** ogni `id` restituito è riconosciuto come citazione verificata se compare nella risposta tra parentesi quadre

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

### Requirement: Nessun giudizio sul punteggio
La ricerca SHALL restituire i top-k passaggi senza soglie e senza usare un modello generativo. Il `punteggio` è la similarità coseno restituita da Qdrant e MUST NOT essere presentato come prova che il passaggio contenga la risposta.

#### Scenario: Domanda senza risposta nel corpus
- **WHEN** si cerca una domanda non trattata dalle linee guida (es. una ricetta)
- **THEN** la ricerca restituisce comunque fino a k passaggi con il loro punteggio, senza esito diverso da `ok`

### Requirement: CLI di interrogazione
Un comando da terminale SHALL eseguire la ricerca con domanda, direttiva facoltativa e k. Per ogni passaggio stampa posizione, punteggio, id, direttiva, sezione, pagine ed estratto del testo. Con un'opzione stampa invece il risultato JSON completo del contratto. Il comando MUST funzionare senza l'agente.

#### Scenario: Interrogazione da terminale
- **GIVEN** la collezione indicizzata, Qdrant e LM Studio attivi
- **WHEN** si esegue la CLI con «Quanto sale al giorno?», direttiva 7 e k 3
- **THEN** il terminale mostra 3 passaggi della direttiva 7, ciascuno con id, sezione, pagina e punteggio

### Requirement: Valutazione riproducibile del retrieval
Un comando SHALL valutare la ricerca su un file versionato con almeno 8 domande con fonte attesa (direttiva e pagine lette nel PDF) e 2 senza risposta. MUST scrivere nella repository una tabella con domanda, fonte attesa, posizione e punteggio del primo passaggio pertinente, punteggio migliore, presenza nei primi k, configurazione e osservazioni.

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
