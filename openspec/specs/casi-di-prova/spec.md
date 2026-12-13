# casi-di-prova Specification

## Purpose

Rende ripetibili i casi di prova della Spec §6.2: ogni caso dichiara attese verificabili dal codice, un comando li esegue con il modello reale e produce la tabella di richiesta, strumenti, risposta ed esito per il rapporto di valutazione.

## Requirements

### Requirement: Casi definiti in un file di dati
I casi di prova SHALL stare in un file di dati versionato, separato dal codice. Ogni caso MUST avere un identificativo, una delle 7 tipologie della Spec §6.2, uno o più messaggi dell'utente e le attese. Per ogni tipologia MUST esserci almeno un caso.

#### Scenario: Copertura delle tipologie
- **WHEN** si leggono i casi dal file
- **THEN** ciascuna delle 7 tipologie della Spec §6.2 compare in almeno un caso

#### Scenario: Caso malformato
- **WHEN** un caso ha una tipologia sconosciuta o nessun messaggio
- **THEN** il comando si ferma prima di chiamare il modello e indica il caso e il campo errato

### Requirement: Esecuzione con l'agente reale
Il comando SHALL eseguire ogni caso con la stessa funzione del turno usata dal servizio, con il modello e i server MCP configurati. Un caso con più messaggi MUST essere eseguito come una conversazione: dopo ogni turno la risposta dell'agente entra nella cronologia.

#### Scenario: Caso a più turni
- **WHEN** un caso ha due messaggi dell'utente
- **THEN** il secondo turno riceve la cronologia con il primo messaggio e la risposta dell'agente, e l'esito si valuta sull'ultimo turno

### Requirement: Esito calcolato dal codice
Per ogni caso il comando SHALL confrontare il risultato con le attese e assegnare `superato` se tutti i controlli riescono, altrimenti `non superato` con i controlli falliti. I controlli possibili sono: router, strumenti chiamati e non chiamati, massimo di chiamate per strumento, codice di errore, frasi attese o vietate nella risposta, allegato. Il controllo dei valori non verificati nell'ultimo turno MUST valere per ogni caso, anche se non è dichiarato.

#### Scenario: Strumento atteso non chiamato
- **WHEN** un caso si aspetta `verifica_allergeni` e il turno non lo chiama
- **THEN** l'esito è `non superato` e i controlli falliti nominano `verifica_allergeni`

#### Scenario: Fuori ambito
- **WHEN** un caso si aspetta il router `fuori_ambito` e nessuno strumento, e il turno lo rispetta
- **THEN** l'esito è `superato`

#### Scenario: Troppe chiamate allo stesso strumento
- **WHEN** un caso dichiara al massimo 1 chiamata a `cerca_prodotto` e il turno lo chiama 2 volte
- **THEN** l'esito è `non superato` e i controlli falliti nominano `cerca_prodotto` con il numero di chiamate atteso e ottenuto

#### Scenario: Chiamate entro il massimo
- **WHEN** un caso dichiara al massimo 1 chiamata a `cerca_prodotto` e il turno lo chiama una volta sola
- **THEN** il controllo sul numero di chiamate riesce

#### Scenario: Valore non verificato
- **WHEN** l'ultimo turno di un caso termina con la quantità non verificata «0 g», e tutte le attese dichiarate sono rispettate
- **THEN** l'esito è `non superato` e i controlli falliti nominano «0 g»

#### Scenario: Nessun valore non verificato
- **WHEN** l'ultimo turno di un caso non ha quantità non verificate
- **THEN** il controllo dei valori riesce e non compare tra i controlli falliti

#### Scenario: Allegato atteso assente
- **WHEN** un caso di piano dichiara l'attesa dell'allegato e l'ultimo turno ha `allegato` nullo
- **THEN** l'esito è `non superato` e i controlli falliti nominano l'allegato

#### Scenario: Allegato non atteso
- **WHEN** un caso dichiara che l'allegato non è atteso e l'ultimo turno ne restituisce uno
- **THEN** l'esito è `non superato` e i controlli falliti nominano l'allegato

### Requirement: Casi non eseguibili
Un caso che richiede uno strumento non disponibile (ad esempio `cerca_linee_guida` senza il server del Retrieval) SHALL avere esito `non eseguito`, con il motivo, senza chiamare il modello. MUST NOT contare come `non superato`.

#### Scenario: Ricerca nelle linee guida assente
- **WHEN** la configurazione MCP non espone `cerca_linee_guida` e un caso lo richiede
- **THEN** il caso ha esito `non eseguito` con il motivo «strumento cerca_linee_guida non disponibile» e il modello non riceve chiamate per quel caso

### Requirement: Tabella dei risultati
Il comando SHALL scrivere una tabella Markdown con, per ogni caso: tipologia, richiesta, strumenti con argomenti ed esito, risposta abbreviata, esito, controlli falliti, durata e una colonna di note. In testa MUST comparire modello, data e riepilogo degli esiti. SHALL scrivere anche il file delle risposte complete, dove l'allegato MUST comparire solo con nome e dimensione; il PDF MUST essere salvato a parte nella cartella dei risultati.

#### Scenario: File prodotti
- **WHEN** il comando termina
- **THEN** nella cartella dei risultati ci sono la tabella Markdown e il file con le risposte complete, con la data e il modello nel nome o nell'intestazione, e la tabella riporta quanti casi sono `superato`, `non superato` e `non eseguito`

#### Scenario: Errore del modello durante un caso
- **WHEN** il modello non è raggiungibile durante un caso che non si aspetta errori
- **THEN** il caso ha esito `non superato` con il codice di errore tra i controlli falliti, e il comando prosegue con i casi successivi

#### Scenario: PDF salvato accanto ai risultati
- **WHEN** un caso di piano restituisce l'allegato
- **THEN** il PDF è salvato nella cartella dei risultati con l'identificativo del caso nel nome, e il file delle risposte riporta solo nome e dimensione dell'allegato
