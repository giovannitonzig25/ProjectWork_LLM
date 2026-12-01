# container-agente Specification

## Purpose

Permette di eseguire il servizio dell'agente e i suoi server MCP in un container Docker che parte con `docker compose up` su una macchina senza configurazioni preesistenti, procurandosi da solo il catalogo dei prodotti al primo avvio.

## Requirements

### Requirement: Immagine dell'agente
Il repository SHALL contenere un Dockerfile dell'agente. L'immagine avvia il servizio HTTP e contiene tutto il necessario per avviare al suo interno i server MCP configurati via stdio. Il servizio MUST essere raggiungibile solo dalla rete interna di compose, senza porte pubblicate sull'host.

#### Scenario: Costruzione dell'immagine
- **WHEN** si costruisce l'immagine dell'agente da un clone pulito del repository
- **THEN** la costruzione termina senza errori e senza richiedere file esclusi da Git (`.env`, catalogo, dati scaricati)

#### Scenario: Server MCP nel container
- **WHEN** il container è avviato
- **THEN** `GET /health`, chiamato dalla rete di compose, elenca gli strumenti `cerca_prodotto` e `verifica_allergeni`

### Requirement: Configurazione dall'ambiente del container
Tutta la configurazione dell'agente (modello, URL, timeout, limiti, User-Agent di Open Food Facts, percorso del catalogo) SHALL arrivare da variabili d'ambiente. L'immagine MUST NOT contenere il file `.env`. L'indirizzo predefinito del server del modello nel container SHALL essere `http://host.docker.internal:1234/v1`.

#### Scenario: LM Studio sull'host
- **WHEN** il container parte senza un valore esplicito per l'URL del modello e LM Studio è in ascolto sulla porta 1234 dell'host
- **THEN** l'agente raggiunge il modello e `GET /health` lo segnala come disponibile

### Requirement: Catalogo generato al primo avvio
All'avvio il container SHALL lanciare lo script di acquisizione del catalogo prima del servizio. Lo script scarica i prodotti solo se il catalogo manca o è incompleto. Il catalogo MUST essere salvato in un percorso montato su un volume Docker, così sopravvive alla ricreazione del container.

#### Scenario: Primo avvio
- **WHEN** il container parte con il volume del catalogo vuoto e la rete disponibile
- **THEN** lo script crea il catalogo rispettando i limiti di Open Food Facts, poi parte il servizio e `GET /health` riporta il catalogo come completo

#### Scenario: Avvii successivi
- **WHEN** il container viene ricreato con il volume che contiene già un catalogo completo
- **THEN** nessuna richiesta parte verso Open Food Facts e il servizio parte subito

### Requirement: Servizio disponibile anche se l'acquisizione fallisce
Se lo script di acquisizione termina con un errore (rete assente, User-Agent mancante, catalogo incompleto), il container SHALL avviare comunque il servizio e registrare nel log un messaggio chiaro. Lo stato del catalogo MUST risultare da `GET /health`.

#### Scenario: Primo avvio senza rete
- **WHEN** il container parte con il volume vuoto e Open Food Facts non è raggiungibile
- **THEN** il servizio risponde, il log spiega che il catalogo non è stato creato e `GET /health` ha `stato` = `degradato` con zero prodotti nel catalogo

#### Scenario: Ripresa al riavvio
- **WHEN** un'acquisizione interrotta ha lasciato un catalogo incompleto e il container viene riavviato con la rete disponibile
- **THEN** lo script riprende dalle categorie mancanti e completa il catalogo
