# invio-messaggi Specification

## Purpose

Inoltra all'agente la domanda dell'utente con la cronologia della sola conversazione selezionata. Salva e restituisce la risposta oppure l'errore, che resta visibile nella conversazione (Spec §5.2, contratto 2).

## Requirements

### Requirement: Invio di un messaggio
Il backend SHALL esporre `POST /conversazioni/{id}/messaggi` con il corpo `{"contenuto": "<testo>"}`. Nella stessa richiesta salva la domanda con ruolo `utente`, chiama l'agente, salva la risposta e risponde HTTP 201 con `domanda` e `risposta`, entrambe nel formato dei messaggi della conversazione. La `risposta` ha ruolo `assistente` oppure `errore`.

#### Scenario: Risposta dell'agente
- **GIVEN** l'agente risponde con `errore` nullo
- **WHEN** il frontend invia "Che Nutri-Score hanno i Baiocchi?"
- **THEN** la risposta ha HTTP 201, `domanda.ruolo` = `utente` e `risposta.ruolo` = `assistente`
- **AND** `risposta.contenuto` è il testo `risposta` restituito dall'agente

### Requirement: Validazione della domanda
Una domanda con contenuto vuoto o di soli spazi SHALL ricevere HTTP 422. Una conversazione inesistente SHALL ricevere HTTP 404. In entrambi i casi il backend MUST NOT salvare nulla e MUST NOT chiamare l'agente.

#### Scenario: Contenuto vuoto
- **WHEN** il frontend invia `{"contenuto": "   "}`
- **THEN** la risposta ha HTTP 422, la conversazione resta invariata e l'agente non viene chiamato

#### Scenario: Conversazione inesistente
- **WHEN** il frontend invia un messaggio a una conversazione che non esiste
- **THEN** la risposta ha HTTP 404 e l'agente non viene chiamato

### Requirement: Domanda salvata prima della chiamata
Il backend SHALL salvare la domanda prima di chiamare l'agente, così da non perderla se la chiamata fallisce o dura a lungo.

#### Scenario: Agente che fallisce
- **GIVEN** l'agente non è raggiungibile
- **WHEN** il frontend invia una domanda
- **THEN** leggendo la conversazione la domanda è presente, seguita dal messaggio di errore

### Requirement: Cronologia della sola conversazione
Il backend SHALL inviare all'agente la cronologia della sola conversazione selezionata, nel formato d'ingresso del contratto 2: i messaggi `utente` e `assistente` in ordine cronologico, chiusi dalla nuova domanda. I messaggi `errore` MUST NOT essere inviati. Il contenuto dei messaggi `assistente` MUST essere identico a quello ricevuto dall'agente.

#### Scenario: Conversazioni separate
- **GIVEN** due conversazioni A e B, ciascuna con dei messaggi
- **WHEN** l'utente invia una domanda in B
- **THEN** la cronologia inviata all'agente contiene solo i messaggi di B

#### Scenario: Errore precedente escluso
- **GIVEN** una conversazione con una domanda, un messaggio `errore` e una seconda domanda appena inviata
- **WHEN** il backend chiama l'agente
- **THEN** la cronologia contiene le due domande con ruolo `utente` e nessun messaggio di errore

### Requirement: Fonti e strumenti salvati con la risposta
Quando l'agente risponde con successo, il backend SHALL salvare insieme alla risposta le `fonti` e gli `strumenti` restituiti, senza modificarli. Li SHALL restituire sia nella risposta all'invio sia nella lettura della conversazione.

#### Scenario: Risposta con fonte e strumento
- **GIVEN** l'agente restituisce una fonte e uno strumento usato
- **WHEN** il frontend invia la domanda e poi rilegge la conversazione
- **THEN** in entrambe le risposte il messaggio `assistente` riporta la stessa fonte e lo stesso strumento

### Requirement: Errore dell'agente come messaggio della conversazione
Quando l'agente risponde con un `errore` nel formato del contratto 2, con qualsiasi codice HTTP, il backend SHALL salvare e restituire un messaggio con ruolo `errore`. Il suo `contenuto` è il `messaggio` dell'agente e il suo `codice_errore` è il `codice` dell'agente. L'invio risponde comunque HTTP 201.

#### Scenario: Modello non raggiungibile
- **GIVEN** l'agente risponde HTTP 503 con `errore.codice` = `modello_non_raggiungibile`
- **WHEN** il frontend invia una domanda
- **THEN** la risposta ha HTTP 201, `risposta.ruolo` = `errore`, `risposta.codice_errore` = `modello_non_raggiungibile` e il `contenuto` è il messaggio in italiano dell'agente

### Requirement: Agente non raggiungibile o risposta non valida
Se l'agente non risponde, il backend SHALL salvare e restituire un messaggio `errore` con un messaggio in italiano. I codici sono `agente_non_raggiungibile` se la connessione fallisce, `tempo_scaduto` se il timeout verso l'agente scade, e `risposta_agente_non_valida` se la risposta non è nel formato del contratto 2. Nessun traceback MUST comparire nella risposta.

#### Scenario: Agente spento
- **WHEN** il servizio dell'agente è spento e il frontend invia una domanda
- **THEN** la risposta ha HTTP 201, `risposta.ruolo` = `errore`, `risposta.codice_errore` = `agente_non_raggiungibile` e un messaggio comprensibile

#### Scenario: Risposta illeggibile
- **WHEN** l'agente risponde con un corpo che non è nel formato del contratto 2
- **THEN** la risposta ha `risposta.codice_errore` = `risposta_agente_non_valida`

### Requirement: Attesa del turno completo
Il backend SHALL attendere la risposta dell'agente per un tempo configurabile, che per impostazione predefinita è di almeno 620 secondi (contratto 2). Così un turno lento ma regolare dell'agente non viene interrotto dal backend.

#### Scenario: Turno lungo
- **GIVEN** il timeout verso l'agente è configurato a 620 secondi
- **WHEN** l'agente impiega 300 secondi a rispondere
- **THEN** il backend salva e restituisce la risposta dell'agente

### Requirement: Data di aggiornamento della conversazione
Ogni invio SHALL aggiornare `aggiornata_il` della conversazione, sia che la risposta sia dell'agente sia che sia un errore.

#### Scenario: Errore che aggiorna la data
- **WHEN** l'utente invia una domanda e l'agente risponde con un errore
- **THEN** la conversazione risulta la più recente nell'elenco
