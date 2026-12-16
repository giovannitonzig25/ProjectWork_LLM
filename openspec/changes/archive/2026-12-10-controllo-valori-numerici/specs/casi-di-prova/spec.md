# Spec Delta

## MODIFIED Requirements

### Requirement: Esito calcolato dal codice
Per ogni caso il comando SHALL confrontare il risultato con le attese dichiarate e assegnare l'esito `superato` se tutti i controlli riescono, altrimenti `non superato` con l'elenco dei controlli falliti. I controlli possibili sono: categoria del router, strumenti chiamati, strumenti non chiamati, numero massimo di chiamate per strumento, codice di errore. Il controllo dei valori non verificati nell'ultimo turno MUST valere per ogni caso, anche se non è dichiarato nelle attese.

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
