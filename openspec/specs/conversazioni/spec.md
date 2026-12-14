# conversazioni Specification

## Purpose

Permette al frontend di creare, elencare, leggere ed eliminare conversazioni tramite il backend. Le conversazioni restano salvate in modo persistente e separate tra loro (Spec §5.1, §5.2).

## Requirements

### Requirement: Creazione di una conversazione
Il backend SHALL esporre `POST /conversazioni`, che crea una conversazione vuota e risponde HTTP 201 con `id`, `titolo`, `creata_il` e `aggiornata_il`. Il titolo iniziale è "Nuova conversazione".

#### Scenario: Nuova conversazione vuota
- **WHEN** il frontend invia `POST /conversazioni`
- **THEN** la risposta ha HTTP 201, un `id` nuovo e `titolo` = "Nuova conversazione"
- **AND** leggendo quella conversazione l'elenco dei messaggi è vuoto

### Requirement: Elenco delle conversazioni dalla più recente
Il backend SHALL esporre `GET /conversazioni`, che restituisce tutte le conversazioni con `id`, `titolo` e `aggiornata_il`. Le conversazioni sono ordinate per `aggiornata_il` decrescente. `aggiornata_il` è la data dell'ultimo messaggio oppure, per una conversazione senza messaggi, la data di creazione.

#### Scenario: Ordine per ultimo messaggio
- **GIVEN** due conversazioni A e B, create in quest'ordine
- **WHEN** si invia un messaggio in A e poi si chiede `GET /conversazioni`
- **THEN** A compare prima di B

#### Scenario: Nessuna conversazione
- **WHEN** non esiste nessuna conversazione e si chiede `GET /conversazioni`
- **THEN** la risposta ha HTTP 200 e una lista vuota

### Requirement: Lettura di una conversazione
Il backend SHALL esporre `GET /conversazioni/{id}`, che restituisce la conversazione con tutti i suoi messaggi in ordine cronologico. Ogni messaggio ha `id`, `ruolo` (`utente`, `assistente` oppure `errore`), `contenuto`, `fonti`, `strumenti`, `codice_errore` e `creato_il`. Per una conversazione inesistente la risposta MUST essere HTTP 404.

#### Scenario: Conversazione con risposta dell'agente
- **GIVEN** una conversazione con una domanda e una risposta dell'agente che cita una fonte e usa uno strumento
- **WHEN** si chiede `GET /conversazioni/{id}`
- **THEN** i messaggi sono nell'ordine domanda, risposta
- **AND** la risposta riporta le stesse `fonti` e gli stessi `strumenti` restituiti dall'agente

#### Scenario: Conversazione inesistente
- **WHEN** si chiede `GET /conversazioni/999999` e quella conversazione non esiste
- **THEN** la risposta ha HTTP 404 con un messaggio in italiano

### Requirement: Eliminazione di una conversazione
Il backend SHALL esporre `DELETE /conversazioni/{id}`, che elimina la conversazione insieme a tutti i suoi messaggi e risponde HTTP 204. Per una conversazione inesistente la risposta MUST essere HTTP 404.

#### Scenario: Eliminazione con i messaggi
- **GIVEN** una conversazione con alcuni messaggi
- **WHEN** si invia `DELETE /conversazioni/{id}`
- **THEN** la risposta ha HTTP 204
- **AND** `GET /conversazioni/{id}` risponde HTTP 404 e la conversazione non compare più nell'elenco

#### Scenario: Eliminazione di una conversazione inesistente
- **WHEN** si invia `DELETE /conversazioni/999999` e quella conversazione non esiste
- **THEN** la risposta ha HTTP 404

### Requirement: Titolo dal primo messaggio
Al primo messaggio dell'utente in una conversazione, il backend SHALL sostituire il titolo provvisorio con il testo di quel messaggio: spazi e a capo ridotti a un solo spazio, al massimo 50 caratteri, con "…" in fondo se il testo è stato troncato. I messaggi successivi MUST NOT cambiare il titolo. Il titolo MUST NOT essere generato dal modello.

#### Scenario: Primo messaggio lungo
- **WHEN** il primo messaggio è "Sono allergico alla frutta a guscio: quale di questi due biscotti posso acquistare?"
- **THEN** il titolo è formato dai primi 50 caratteri di quel testo seguiti da "…"

#### Scenario: Messaggi successivi
- **GIVEN** una conversazione che ha già un titolo dal primo messaggio
- **WHEN** l'utente invia un secondo messaggio
- **THEN** il titolo non cambia

### Requirement: Conversazioni persistenti
Conversazioni e messaggi SHALL restare disponibili dopo il riavvio del backend e del database. Lo schema del database SHALL essere creato all'avvio del backend se non esiste, senza cancellare i dati già presenti.

#### Scenario: Riavvio
- **GIVEN** una conversazione con alcuni messaggi
- **WHEN** backend e database vengono riavviati
- **THEN** `GET /conversazioni/{id}` restituisce gli stessi messaggi di prima

#### Scenario: Avvio ripetuto
- **WHEN** il backend si avvia su un database che contiene già le tabelle e dei dati
- **THEN** i dati restano invariati

### Requirement: Database non raggiungibile
Se il database non risponde, il backend SHALL rispondere HTTP 503 con un messaggio in italiano. Nella risposta MUST NOT comparire un traceback.

#### Scenario: Database spento
- **WHEN** il database è spento e il frontend chiede `GET /conversazioni`
- **THEN** la risposta ha HTTP 503 e un messaggio comprensibile, senza traceback
