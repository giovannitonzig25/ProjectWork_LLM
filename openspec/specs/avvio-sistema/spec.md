# avvio-sistema Specification

## Purpose

Avvio riproducibile dell'intero sistema con un solo comando, `docker compose up`, su una macchina senza configurazioni preesistenti (Spec §1.1 punto 8, §6.3).

## Requirements

### Requirement: Un solo comando per l'intero sistema
Dopo aver copiato `.env.example` in `.env`, il comando `docker compose up` SHALL costruire e avviare i cinque servizi: `frontend`, `backend`, `agente`, `postgres` e `qdrant`. LM Studio resta sull'host e MUST NOT essere un servizio del compose.

#### Scenario: Avvio da zero
- **GIVEN** un clone pulito del repository e `.env` copiato da `.env.example`
- **WHEN** si esegue `docker compose up --build`
- **THEN** `docker compose ps` mostra i cinque servizi in esecuzione

### Requirement: Cosa raggiunge il browser
Il frontend SHALL essere raggiungibile dal browser su `http://localhost:8501`. La documentazione del backend SHALL essere consultabile su `http://localhost:8080/docs`. L'agente e PostgreSQL MUST NOT avere porte pubblicate sull'host.

#### Scenario: Pagina e documentazione
- **WHEN** il sistema è avviato
- **THEN** `http://localhost:8501` mostra l'interfaccia e `http://localhost:8080/docs` la documentazione OpenAPI del backend

#### Scenario: Agente non esposto
- **WHEN** il sistema è avviato
- **THEN** nessuna porta dell'host porta all'agente o a PostgreSQL, e il backend raggiunge l'agente come `http://agente:8000`

### Requirement: Dati persistenti
Conversazioni (PostgreSQL), collezioni (Qdrant) e catalogo dei prodotti (agente) SHALL stare su volumi Docker con nome, che sopravvivono a `docker compose down` e a un nuovo `docker compose up`.

#### Scenario: Riavvio dei container
- **GIVEN** una conversazione creata dall'interfaccia
- **WHEN** si eseguono `docker compose down` e poi `docker compose up`
- **THEN** la conversazione è ancora nell'elenco, con i suoi messaggi

### Requirement: Backend avviato a database pronto
Il servizio `backend` SHALL avviarsi solo dopo che PostgreSQL risponde alle connessioni.

#### Scenario: Primo avvio
- **WHEN** si avvia il sistema e PostgreSQL impiega alcuni secondi a inizializzarsi
- **THEN** il backend parte dopo che PostgreSQL è pronto e crea le tabelle senza errori

### Requirement: Configurazione da `.env`
Credenziali e impostazioni SHALL essere lette da `.env`, che è escluso da Git. Gli indirizzi tra i servizi (database, agente, backend) MUST essere quelli della rete interna del compose, anche se `.env` contiene i valori per l'esecuzione in locale.

#### Scenario: Stesso `.env` in locale e in Docker
- **GIVEN** un `.env` con `DATABASE_URL` verso `localhost` per l'esecuzione locale
- **WHEN** si avvia il sistema con il compose
- **THEN** il backend si collega al servizio `postgres` della rete interna

### Requirement: LM Studio sull'host
Il servizio `agente` SHALL raggiungere il modello di LM Studio in esecuzione sull'host tramite `host.docker.internal`.

#### Scenario: Modello disponibile
- **GIVEN** LM Studio è avviato sull'host con il modello configurato
- **WHEN** l'agente controlla il proprio stato
- **THEN** il modello risulta disponibile

### Requirement: Sistema utilizzabile senza modello
Se LM Studio è spento o il modello non è caricato, il sistema SHALL avviarsi comunque e l'interfaccia MUST mostrare l'errore nella conversazione senza bloccarsi (Spec §6.3).

#### Scenario: LM Studio spento
- **WHEN** LM Studio è spento e l'utente invia una domanda dall'interfaccia
- **THEN** nella conversazione compare un messaggio d'errore sul modello non raggiungibile e l'interfaccia resta utilizzabile
