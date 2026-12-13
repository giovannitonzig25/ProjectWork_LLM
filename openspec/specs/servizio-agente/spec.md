# servizio-agente Specification

## Purpose

Espone l'agente come servizio HTTP stateless, chiamato dal backend dell'Applicazione: un endpoint esegue un turno di conversazione nel formato del contratto 2, un altro riporta lo stato di agente, strumenti, modello e catalogo.

## Requirements

### Requirement: Turno di conversazione via HTTP
Il servizio SHALL esporre `POST /chat`. Il corpo contiene `messaggi`, cioè la cronologia della sola conversazione corrente, nel formato d'ingresso del contratto 2.

La risposta ha sempre il formato d'uscita del contratto 2: `risposta`, `fonti`, `strumenti`, `errore` e `allegato`. `allegato` MUST essere sempre presente: vale `null`, oppure è un oggetto con `nome`, `tipo` (tipo MIME) e `contenuto_base64`.

Il servizio MUST NOT conservare stato tra una richiesta e l'altra.

#### Scenario: Turno riuscito
- **WHEN** il backend invia a `POST /chat` una cronologia valida e il modello risponde
- **THEN** la risposta ha HTTP 200, `errore` nullo, `risposta` non vuota, `fonti` e `strumenti` (anche liste vuote) e il campo `allegato`

#### Scenario: Richiesta fuori ambito
- **WHEN** l'ultimo messaggio chiede il meteo
- **THEN** la risposta ha HTTP 200, `errore` nullo, una `risposta` di rifiuto motivato e `allegato` nullo

#### Scenario: Richieste indipendenti
- **WHEN** si inviano due richieste con cronologie di conversazioni diverse
- **THEN** la seconda risposta non contiene strumenti, fonti né allegati della prima

#### Scenario: Piano con allegato
- **WHEN** l'ultimo messaggio chiede un piano alimentare con tutti i dati
- **THEN** la risposta ha HTTP 200 e `allegato` con `nome` = `piano-alimentare.pdf`, `tipo` = `application/pdf` e `contenuto_base64` non vuoto

#### Scenario: Errore con allegato nullo
- **WHEN** il modello non è raggiungibile
- **THEN** la risposta di errore contiene `allegato` nullo, insieme a `errore` con codice e messaggio

### Requirement: Codici HTTP coerenti con l'errore del turno
Quando il turno restituisce un errore, la risposta SHALL avere un codice HTTP che corrisponde al codice di errore e lo stesso corpo nel formato del contratto 2:
- `richiesta_non_valida` → 422;
- `modello_non_raggiungibile` e `strumenti_non_disponibili` → 503;
- `tempo_scaduto` → 504;
- `errore_interno` → 500.

#### Scenario: Modello non raggiungibile
- **WHEN** LM Studio è spento e il backend invia una cronologia valida
- **THEN** la risposta ha HTTP 503, `risposta` vuota ed `errore.codice` = `modello_non_raggiungibile` con un messaggio in italiano

#### Scenario: Tempo scaduto
- **WHEN** il turno supera il limite di tempo configurato
- **THEN** la risposta ha HTTP 504 ed `errore.codice` = `tempo_scaduto`

### Requirement: Richiesta malformata nel formato del contratto
Un corpo non valido (JSON non leggibile, campo `messaggi` mancante, ruolo sconosciuto, contenuto vuoto, ultimo messaggio non dell'utente) SHALL ricevere HTTP 422 con il corpo del contratto 2 ed `errore.codice` = `richiesta_non_valida`, non il formato di errore predefinito del framework. Il modello MUST NOT essere chiamato.

#### Scenario: Campo mancante
- **WHEN** il backend invia `{"testo": "ciao"}` a `POST /chat`
- **THEN** la risposta ha HTTP 422, `risposta` vuota, `fonti` e `strumenti` vuoti ed `errore.codice` = `richiesta_non_valida`

#### Scenario: Ultimo messaggio dell'assistente
- **WHEN** l'ultimo elemento di `messaggi` ha ruolo `assistente`
- **THEN** la risposta ha HTTP 422 ed `errore.codice` = `richiesta_non_valida`, e il modello non riceve chiamate

### Requirement: Nessun dettaglio tecnico nelle risposte
Le risposte HTTP MUST NOT contenere traceback, nomi di eccezioni o percorsi di file. Il dettaglio tecnico degli errori SHALL andare solo nel log del servizio.

#### Scenario: Errore imprevisto
- **WHEN** durante il turno si verifica un'eccezione non prevista
- **THEN** la risposta ha HTTP 500 ed `errore.codice` = `errore_interno` con un messaggio generico in italiano, e il traceback compare solo nel log

### Requirement: Sessioni MCP aperte all'avvio
Il servizio SHALL aprire le sessioni con i server MCP configurati una sola volta, all'avvio, e usarle per tutte le richieste. Le sessioni MUST essere chiuse allo spegnimento del servizio.

#### Scenario: Più turni con le stesse sessioni
- **WHEN** il servizio riceve due richieste di seguito
- **THEN** entrambi i turni usano gli strumenti caricati all'avvio, senza avviare di nuovo i server MCP

#### Scenario: Spegnimento
- **WHEN** il servizio si arresta
- **THEN** i processi dei server MCP avviati dal servizio terminano

### Requirement: Avvio anche senza server MCP
Se all'avvio un server MCP non parte, il servizio SHALL avviarsi comunque e registrare l'errore nel log. A ogni richiesta successiva il servizio SHALL riprovare ad aprire le sessioni. Se non ci riesce, il turno restituisce `strumenti_non_disponibili`.

#### Scenario: Server MCP non avviabile all'avvio
- **WHEN** il comando di un server MCP configurato non esiste e il servizio si avvia
- **THEN** il servizio risponde alle richieste; `POST /chat` ha HTTP 503 con `errore.codice` = `strumenti_non_disponibili`; `GET /health` segnala gli strumenti come non disponibili

#### Scenario: Server tornato disponibile
- **WHEN** l'apertura delle sessioni è fallita all'avvio e alla richiesta successiva il server MCP parte
- **THEN** il turno viene eseguito con gli strumenti caricati, e le richieste seguenti riusano quelle sessioni

### Requirement: Stato del servizio
Il servizio SHALL esporre `GET /health` con HTTP 200 e un oggetto con:
- `stato`: `ok` se tutti i componenti sono disponibili, altrimenti `degradato`;
- `strumenti`: disponibilità e nomi degli strumenti caricati;
- `modello`: raggiungibilità del server del modello e presenza del modello configurato;
- `catalogo`: numero di prodotti e copertura del minimo richiesto.

Il controllo MUST NOT generare testo con il modello.

#### Scenario: Tutto disponibile
- **WHEN** i server MCP sono aperti, LM Studio risponde con il modello configurato tra i modelli disponibili e il catalogo è completo
- **THEN** `GET /health` restituisce HTTP 200 con `stato` = `ok` e l'elenco degli strumenti

#### Scenario: LM Studio spento
- **WHEN** il server del modello non risponde entro il tempo del controllo
- **THEN** `GET /health` restituisce HTTP 200 con `stato` = `degradato` e `modello` non disponibile con un messaggio in italiano, entro pochi secondi

#### Scenario: Modello non caricato
- **WHEN** LM Studio risponde ma il modello configurato non compare tra i modelli disponibili
- **THEN** `GET /health` restituisce `stato` = `degradato` e un messaggio che nomina il modello atteso

#### Scenario: Catalogo mancante
- **WHEN** il database del catalogo non esiste o ha meno prodotti del minimo richiesto
- **THEN** `GET /health` restituisce `stato` = `degradato` e `catalogo` con il numero di prodotti presenti

### Requirement: Documentazione OpenAPI
Il servizio SHALL generare e pubblicare la documentazione OpenAPI di `POST /chat` e `GET /health`, con gli schemi del corpo di richiesta e di risposta del contratto 2.

#### Scenario: Schema consultabile
- **WHEN** si richiede `GET /openapi.json`
- **THEN** il documento descrive `POST /chat` con lo schema di `messaggi` (ruolo e contenuto) e lo schema della risposta (`risposta`, `fonti`, `strumenti`, `errore`)

### Requirement: Log delle richieste
Per ogni richiesta a `POST /chat` il servizio SHALL scrivere nel log una riga con il numero di messaggi ricevuti, il codice di errore (o l'esito riuscito) e la durata. Il contenuto dei messaggi MUST NOT comparire per intero nel log.

#### Scenario: Riga di log per turno
- **WHEN** si completa una richiesta a `POST /chat`
- **THEN** il log contiene una riga con numero di messaggi, esito e durata in millisecondi
