# Spec Delta

## MODIFIED Requirements

### Requirement: Errori di servizio comprensibili
Se il modello non è raggiungibile o non risponde entro il tempo configurato, se i server MCP non si avviano, oppure se l'intero turno supera il limite di tempo configurato, il turno SHALL restituire `errore` con un codice (`modello_non_raggiungibile`, `strumenti_non_disponibili`, `tempo_scaduto`, `errore_interno`) e un messaggio in italiano comprensibile all'utente, senza traceback. Il dettaglio tecnico MUST andare solo nel log.

#### Scenario: LM Studio spento
- **WHEN** si esegue un turno con LM Studio non raggiungibile
- **THEN** il risultato ha `errore.codice` = `modello_non_raggiungibile` e un messaggio che invita a verificare che il modello sia avviato

#### Scenario: Server MCP non avviabile
- **WHEN** il comando di un server MCP configurato non esiste
- **THEN** il risultato ha `errore.codice` = `strumenti_non_disponibili`

#### Scenario: Turno troppo lungo
- **WHEN** il turno (router, modello e strumenti insieme) supera il limite di tempo configurato
- **THEN** il turno si interrompe e il risultato ha `errore.codice` = `tempo_scaduto`, `risposta` vuota e un messaggio che invita a riprovare o a semplificare la domanda

### Requirement: Configurazione del modello fuori dal codice
URL del server del modello, nome del modello, temperatura, timeout della singola chiamata al modello, limite di tempo del turno e limite di passi SHALL essere letti da variabili d'ambiente. Il nome del modello MUST essere obbligatorio: se manca, il turno restituisce un errore che indica la variabile da impostare.

#### Scenario: Modello non configurato
- **WHEN** si esegue un turno senza la variabile del nome del modello
- **THEN** il risultato ha `errore` con un messaggio che nomina la variabile mancante

#### Scenario: Limite di tempo del turno configurabile
- **WHEN** la variabile del limite di tempo del turno vale 1 secondo e il modello impiega più tempo
- **THEN** il turno restituisce `errore.codice` = `tempo_scaduto` dopo circa 1 secondo
