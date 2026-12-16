# interfaccia-chat Specification

## Purpose

Interfaccia web con cui l'utente gestisce le conversazioni e dialoga con l'assistente. Comunica solo con il backend e soddisfa i requisiti minimi della Spec §5.1.

## Requirements

### Requirement: Solo il backend come interlocutore
Il frontend SHALL comunicare esclusivamente con il backend, all'indirizzo letto dalla configurazione. MUST NOT contattare direttamente l'agente o il database.

#### Scenario: Indirizzo da configurazione
- **GIVEN** l'indirizzo del backend è configurato come `http://localhost:8080`
- **WHEN** il frontend carica l'elenco delle conversazioni
- **THEN** la richiesta va a `http://localhost:8080/conversazioni`

### Requirement: Elenco delle conversazioni
La barra laterale SHALL mostrare tutte le conversazioni nell'ordine restituito dal backend (dalla più recente), ciascuna con il suo titolo. La conversazione aperta MUST essere evidenziata.

#### Scenario: Conversazione aperta evidenziata
- **GIVEN** il backend restituisce due conversazioni e l'utente ha aperto la seconda
- **WHEN** la pagina viene mostrata
- **THEN** la barra laterale elenca entrambe nell'ordine del backend e solo la seconda è evidenziata

### Requirement: Nuova conversazione
Un pulsante "Nuova conversazione" SHALL creare una conversazione vuota tramite il backend e aprirla.

#### Scenario: Creazione
- **WHEN** l'utente preme "Nuova conversazione"
- **THEN** il frontend chiede al backend di creare una conversazione, la apre e mostra un'area dei messaggi vuota

### Requirement: Apertura di una conversazione
Selezionando una conversazione dall'elenco, il frontend SHALL mostrarne l'intero contenuto letto dal backend, con i messaggi in ordine cronologico.

#### Scenario: Apertura
- **GIVEN** una conversazione con una domanda e una risposta
- **WHEN** l'utente la seleziona nell'elenco
- **THEN** l'area dei messaggi mostra la domanda e poi la risposta

### Requirement: Eliminazione di una conversazione
Ogni conversazione dell'elenco SHALL avere un comando per eliminarla tramite il backend. Se la conversazione eliminata era aperta, l'area dei messaggi MUST tornare allo stato senza conversazione aperta.

#### Scenario: Eliminazione della conversazione aperta
- **GIVEN** la conversazione aperta è quella che l'utente elimina
- **WHEN** l'utente preme il comando di eliminazione
- **THEN** la conversazione sparisce dall'elenco e nessuna conversazione risulta aperta

### Requirement: Messaggi distinguibili
I messaggi dell'utente e quelli dell'agente SHALL essere visivamente distinguibili, per esempio con icone diverse. I messaggi con ruolo `errore` MUST essere mostrati come errore, con il loro testo.

#### Scenario: Messaggio di errore
- **GIVEN** una conversazione con una domanda seguita da un messaggio `errore` "Il modello non risponde"
- **WHEN** la conversazione è aperta
- **THEN** il testo "Il modello non risponde" compare evidenziato come errore, distinto da una risposta dell'agente

### Requirement: Risposte in Markdown
Il contenuto delle risposte dell'agente SHALL essere mostrato come Markdown (elenchi, grassetto, tabelle). Codice HTML presente nel testo MUST NOT essere eseguito.

#### Scenario: Grassetto e tabella
- **WHEN** una risposta contiene `**Baiocchi**` e una tabella Markdown
- **THEN** la parola è mostrata in grassetto e la tabella come tabella

#### Scenario: HTML non eseguito
- **WHEN** una risposta contiene `<script>alert(1)</script>`
- **THEN** il codice non viene eseguito dal browser

### Requirement: Fonti sotto la risposta
Sotto ogni risposta dell'agente che ha fonti, il frontend SHALL elencarle con id, documento (se presente), direttiva, sezione e pagina. Le risposte senza fonti MUST NOT mostrare la sezione delle fonti.

#### Scenario: Risposta con una fonte
- **GIVEN** una risposta con la fonte `{"id": "lg-2-1", "documento": "Linee guida CREA 2018", "direttiva": "2", "sezione": "Grassi", "pagina": 31}`
- **WHEN** la conversazione è aperta
- **THEN** sotto la risposta compaiono `lg-2-1`, "Linee guida CREA 2018", la direttiva 2, la sezione "Grassi" e la pagina 31

### Requirement: Strumenti utilizzati
Sotto ogni risposta dell'agente che ha usato strumenti, il frontend SHALL offrire un riquadro espandibile con nome, argomenti, esito e durata di ciascuno strumento.

#### Scenario: Riquadro degli strumenti
- **GIVEN** una risposta che ha usato `cerca_prodotto` con esito `ok` in 12 ms
- **WHEN** l'utente espande il riquadro "Strumenti usati"
- **THEN** compaiono il nome `cerca_prodotto`, i suoi argomenti, l'esito `ok` e la durata 12 ms

### Requirement: Invio di un messaggio
Un campo di testo SHALL permettere di inviare un messaggio con il tasto Invio. Se nessuna conversazione è aperta, il frontend MUST prima crearne una e poi inviarvi il messaggio. A invio concluso, la conversazione mostra la domanda e la risposta (o l'errore) restituite dal backend.

#### Scenario: Primo messaggio senza conversazione aperta
- **GIVEN** nessuna conversazione è aperta
- **WHEN** l'utente scrive "Quante porzioni di frutta al giorno?" e preme Invio
- **THEN** viene creata una conversazione, che risulta aperta e contiene la domanda seguita dalla risposta

### Requirement: Attesa bloccante
Mentre il backend elabora un invio, il frontend SHALL mostrare un indicatore di attesa e la domanda appena inviata. Il campo di testo e tutti i comandi della barra laterale MUST essere disattivati fino alla fine dell'elaborazione. L'attesa SHALL durare fino a un timeout configurabile, superiore a quello del backend verso l'agente.

#### Scenario: Comandi disattivati durante l'attesa
- **WHEN** l'utente ha inviato un messaggio e il backend non ha ancora risposto
- **THEN** sono visibili la domanda e un indicatore di attesa, e campo di testo, "Nuova conversazione", elenco ed eliminazione non sono utilizzabili

#### Scenario: Fine dell'attesa
- **WHEN** il backend restituisce la risposta
- **THEN** la risposta compare nella conversazione e i comandi tornano utilizzabili

### Requirement: Backend non disponibile
Se il backend non è raggiungibile, risponde con un errore (per esempio database spento) o non risponde entro il timeout, il frontend SHALL mostrare un avviso comprensibile in italiano, senza traceback, e restare utilizzabile.

#### Scenario: Backend spento
- **WHEN** il backend è spento e l'utente apre la pagina
- **THEN** compare un avviso che il backend non è raggiungibile e la pagina non si blocca

#### Scenario: Database spento durante l'invio
- **WHEN** l'utente invia un messaggio e il backend risponde HTTP 503 con un messaggio in italiano
- **THEN** quel messaggio compare come avviso e il campo di testo torna utilizzabile
