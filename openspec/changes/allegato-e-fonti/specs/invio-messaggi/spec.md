## MODIFIED Requirements

### Requirement: Fonti e strumenti salvati con la risposta
Quando l'agente risponde con successo, il backend SHALL salvare insieme alla risposta le `fonti`, gli `strumenti` e l'`allegato` restituiti, senza modificarli. Li SHALL restituire sia nella risposta all'invio sia nella lettura della conversazione. L'`allegato` vale `null` se l'agente non lo manda, se vale `null` o se non ha i campi testuali `nome`, `tipo` e `contenuto_base64`: in questi casi la risposta MUST essere salvata comunque come messaggio `assistente`. L'allegato MUST NOT essere inviato all'agente nella cronologia.

#### Scenario: Risposta con fonte e strumento
- **GIVEN** l'agente restituisce una fonte e uno strumento usato
- **WHEN** il frontend invia la domanda e poi rilegge la conversazione
- **THEN** in entrambe le risposte il messaggio `assistente` riporta la stessa fonte e lo stesso strumento

#### Scenario: Risposta con il PDF del piano
- **GIVEN** l'agente restituisce `allegato` con nome `piano-alimentare.pdf`, tipo `application/pdf` e un contenuto in base64
- **WHEN** il frontend invia la domanda e poi rilegge la conversazione
- **THEN** in entrambe le risposte il messaggio `assistente` riporta lo stesso allegato

#### Scenario: Agente che non manda l'allegato
- **GIVEN** la risposta dell'agente non ha il campo `allegato`, oppure lo ha malformato
- **WHEN** il frontend invia la domanda
- **THEN** la risposta è salvata come messaggio `assistente` con `allegato` uguale a `null`

#### Scenario: Allegato escluso dalla cronologia
- **GIVEN** una conversazione con una risposta che ha un allegato
- **WHEN** l'utente invia un nuovo messaggio
- **THEN** la cronologia inviata all'agente contiene per ogni messaggio solo `ruolo` e `contenuto`
