# Spec Delta

## MODIFIED Requirements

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
