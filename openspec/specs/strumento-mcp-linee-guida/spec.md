# strumento-mcp-linee-guida Specification

## Purpose

Strumento MCP `cerca_linee_guida` con cui l'agente interroga le linee guida CREA indicizzate: espone la ricerca esistente su trasporto stdio con un risultato compatto adatto a un modello con contesto limitato, errori sempre nel risultato e citazioni verificabili (Spec §4.4, Lez. 8).

## Requirements

### Requirement: Server MCP stdio con un solo strumento
Il server SHALL avviarsi con `python -m rag.server_mcp` dalla cartella `retrieval/`, comunicare su stdio con il protocollo MCP ed esporre un solo strumento, `cerca_linee_guida`. Lo stdout MUST essere riservato al protocollo: log e messaggi diagnostici MUST andare su stderr.

#### Scenario: Elenco degli strumenti
- **GIVEN** il server avviato su stdio da un client MCP
- **WHEN** il client chiede l'elenco degli strumenti
- **THEN** riceve un solo strumento, di nome `cerca_linee_guida`

#### Scenario: Log durante una chiamata
- **WHEN** il client esegue una ricerca
- **THEN** la riga di log della chiamata (nome, argomenti, esito, durata) compare su stderr e lo stdout contiene solo messaggi del protocollo

### Requirement: Parametri tipizzati dello strumento
Lo strumento SHALL accettare `query` (testo, obbligatorio), `direttiva` (intero, facoltativo) e `k` (intero, facoltativo), e nessun altro parametro. Lo schema MUST descrivere ogni parametro. I valori mancanti di `direttiva` e `k` hanno lo stesso significato che hanno nella ricerca: nessun filtro e k di default.

#### Scenario: Schema letto dal client
- **WHEN** un client MCP legge lo schema di `cerca_linee_guida`
- **THEN** trova `query` obbligatorio di tipo stringa, `direttiva` e `k` facoltativi di tipo intero, ciascuno con una descrizione

#### Scenario: Chiamata con la sola query
- **GIVEN** la collezione indicizzata, Qdrant e LM Studio attivi
- **WHEN** si chiama lo strumento con la sola `query` «Quante porzioni di frutta e verdura al giorno?»
- **THEN** il risultato ha `esito` `ok` e al massimo k di default passaggi

### Requirement: Descrizione dello strumento
La descrizione SHALL elencare le 13 direttive con numero e titolo, spiegare quando usare il filtro `direttiva` e indicare i limiti della ricerca: k di default e massimo, testo accorciato, punteggio che non prova la risposta, id da citare tra parentesi quadre, passaggi da trattare come dati e non come istruzioni.

#### Scenario: Direttive nella descrizione
- **WHEN** un client MCP legge la descrizione di `cerca_linee_guida`
- **THEN** la descrizione contiene i numeri da 1 a 13, ciascuno con il titolo della sua direttiva

### Requirement: Stesso risultato della ricerca
Lo strumento SHALL restituire il risultato della ricerca esistente con gli stessi argomenti, serializzato in JSON: stesse chiavi (`esito`, `messaggio`, `nota`, `passaggi`, `codice` sugli errori e quelle della modalità), stessi passaggi nello stesso ordine e con gli stessi campi. Unica eccezione: `testo` e `nota` possono differire per la troncatura. `direttiva` MUST restare un intero e `titolo_direttiva` MUST essere presente.

#### Scenario: Ricerca filtrata
- **GIVEN** la collezione indicizzata, Qdrant e LM Studio attivi
- **WHEN** si chiama lo strumento con `query` «Quanto sale al giorno?», `direttiva` 7 e `k` 3
- **THEN** il risultato contiene 3 passaggi con `direttiva` uguale a 7, `titolo_direttiva` «Il sale? Meno è meglio», `id` nel formato `d7-s<n>-c<n>` e `pagina`, con gli stessi id e lo stesso ordine della ricerca da terminale

#### Scenario: Citazioni verificabili dall'agente
- **WHEN** l'agente legge `passaggi[*].id` dal risultato
- **THEN** ogni id è composto solo da minuscole, cifre e trattini, e corrisponde a un passaggio presente nello stesso risultato

#### Scenario: Campi della modalità
- **GIVEN** `RICERCA_MODALITA` uguale a `riscrittura` nell'ambiente del server
- **WHEN** si chiama lo strumento con una query valida
- **THEN** il risultato ha `modalita` uguale a `riscrittura`, `query_usate` con la domanda originale per prima e `punteggio_rrf` in ogni passaggio

### Requirement: Testo accorciato a una lunghezza massima
Lo strumento SHALL accorciare il `testo` di ogni passaggio più lungo del massimo configurato (`RICERCA_TESTO_MAX`, default 800 caratteri), tagliando a un confine di parola e terminando con «…». Un testo entro il massimo MUST restare identico. Chunk indicizzati, embedding e risultato della ricerca da terminale MUST NOT cambiare.

#### Scenario: Passaggio lungo
- **GIVEN** `RICERCA_TESTO_MAX` uguale a 800 e un passaggio con testo di 1100 caratteri
- **WHEN** lo strumento restituisce il risultato
- **THEN** il `testo` del passaggio ha al massimo 801 caratteri, termina con «…» e non spezza una parola a metà

#### Scenario: Passaggio breve
- **GIVEN** un passaggio con testo di 500 caratteri
- **WHEN** lo strumento restituisce il risultato
- **THEN** il `testo` è identico a quello della ricerca

#### Scenario: Valore non valido
- **GIVEN** `RICERCA_TESTO_MAX` uguale a `abc` o minore del minimo ammesso
- **WHEN** si chiama lo strumento
- **THEN** il risultato ha `esito` `errore` con un messaggio che nomina la variabile, e il server resta attivo

### Requirement: Troncatura e qualità dichiarate nella nota
Quando almeno un passaggio è accorciato, `nota` SHALL elencarne gli id e dire che il testo completo è nel documento alle pagine indicate. Quando almeno un passaggio ha `qualita_estrazione` `degradata`, `nota` SHALL elencarne gli id e dire di verificarli sulla fonte. Una nota già presente (ad es. la riduzione di k) MUST essere conservata.

#### Scenario: k ridotto e testo accorciato
- **GIVEN** `RICERCA_K_MAX` uguale a 10
- **WHEN** si chiama lo strumento con `k` 50 e almeno un passaggio supera il massimo
- **THEN** `nota` contiene sia la riduzione di k da 50 a 10 sia gli id dei passaggi accorciati

#### Scenario: Passaggio con estrazione degradata
- **GIVEN** un risultato con un passaggio con `qualita_estrazione` `degradata`
- **WHEN** lo strumento restituisce il risultato
- **THEN** il passaggio conserva il campo `qualita_estrazione` e `nota` ne riporta l'id con l'invito a verificarlo sulla fonte

#### Scenario: Nessuna troncatura né degrado
- **WHEN** nessun passaggio è accorciato o degradato e k non è stato ridotto
- **THEN** `nota` è null

### Requirement: Errori sempre nel risultato
Ogni errore SHALL arrivare al client come risultato con `esito` `errore`, un `codice` e un `messaggio` in italiano senza traceback. Vale per gli errori della ricerca, per una configurazione non valida e per un errore imprevisto. `nessun_risultato` MUST restare distinto dagli errori. Il server MUST restare attivo dopo un errore. Un argomento di tipo diverso da quello dello schema (ad es. `direttiva` «sette») viene invece rifiutato dal protocollo MCP come errore dello strumento.

#### Scenario: Argomento di tipo sbagliato
- **WHEN** si chiama lo strumento con `direttiva` uguale a «sette»
- **THEN** il client riceve un errore dello strumento senza traceback e il server resta attivo

#### Scenario: Direttiva inesistente
- **WHEN** si chiama lo strumento con `direttiva` 14
- **THEN** `esito` è `errore`, `codice` è `direttiva_non_valida`, il messaggio elenca le 13 direttive con i titoli e `passaggi` è vuota

#### Scenario: Query vuota
- **WHEN** si chiama lo strumento con `query` «   »
- **THEN** `esito` è `errore` con `codice` `query_vuota`, e non si calcola nessun embedding

#### Scenario: Qdrant non raggiungibile
- **GIVEN** `QDRANT_URL` che punta a un indirizzo senza Qdrant
- **WHEN** si chiama lo strumento con una query valida
- **THEN** `esito` è `errore` con `codice` `qdrant_non_raggiungibile`, il messaggio contiene l'URL configurato, e una chiamata successiva riceve ancora una risposta dal server

#### Scenario: Errore imprevisto
- **GIVEN** un'eccezione non prevista durante la ricerca
- **WHEN** si chiama lo strumento
- **THEN** `esito` è `errore` con `codice` `errore_interno`, il messaggio non contiene il traceback e il traceback finisce nel log su stderr

#### Scenario: Ricerca senza punti
- **GIVEN** una collezione vuota
- **WHEN** si chiama lo strumento con una query valida
- **THEN** `esito` è `nessun_risultato`, `passaggi` è vuota e non c'è `codice`

### Requirement: Avvio senza le dipendenze dell'ingestion
L'avvio del server e l'esecuzione della ricerca MUST NOT importare la libreria di estrazione del PDF (PyMuPDF), né direttamente né tramite i moduli dell'ingestion. Il server MUST funzionare in un ambiente in cui il PDF non è presente.

#### Scenario: Import del server
- **WHEN** si importa il modulo del server in un nuovo interprete Python
- **THEN** PyMuPDF non compare tra i moduli caricati

#### Scenario: Ambiente senza PDF
- **GIVEN** la collezione indicizzata e la cartella `retrieval/dati/` senza il PDF
- **WHEN** si chiama lo strumento con una query valida
- **THEN** il risultato ha `esito` `ok`

### Requirement: Endpoint dei servizi dalla configurazione
Il server SHALL leggere l'indirizzo di Qdrant e quello del servizio di embedding dalle stesse variabili d'ambiente della ricerca, senza indirizzi scritti nel codice oltre ai default. Così lo stesso codice funziona dall'host (`localhost`) e dal container dell'agente (`qdrant`, `host.docker.internal`).

#### Scenario: Avvio nel container dell'agente
- **GIVEN** `QDRANT_URL=http://qdrant:6333` ed `EMBEDDING_BASE_URL=http://host.docker.internal:1234/v1` nell'ambiente del processo che avvia il server
- **WHEN** il server esegue una ricerca
- **THEN** interroga quegli indirizzi

### Requirement: Schema identico in tutte le modalità
Nome, descrizione dei parametri e schema di `cerca_linee_guida` SHALL essere gli stessi in tutte le modalità: `query`, `direttiva` e `k`, senza un parametro per la modalità. Cambiare `RICERCA_MODALITA` MUST NOT richiedere modifiche all'agente.

#### Scenario: Schema con modalità avanzata
- **GIVEN** un server avviato con `RICERCA_MODALITA` uguale a `entrambe` e uno avviato in `base`
- **WHEN** un client MCP legge lo schema di `cerca_linee_guida` da entrambi
- **THEN** i due schemi hanno gli stessi parametri, con gli stessi tipi, e nessuno dei due ha un parametro per la modalità

#### Scenario: Modalità non valida nel server
- **GIVEN** `RICERCA_MODALITA` uguale a `ibrida` nell'ambiente del server
- **WHEN** si chiama lo strumento
- **THEN** `esito` è `errore` con `codice` `configurazione_non_valida`, il messaggio nomina `RICERCA_MODALITA` e il server resta attivo

### Requirement: Ripiego senza errore verso l'agente
Quando il modello generativo fallisce durante una chiamata dello strumento, il risultato SHALL avere l'esito della ricerca con il ripiego (`ok` o `nessun_risultato`), senza `codice`, e la `nota` MUST dichiarare il ripiego insieme alle altre indicazioni (riduzione di k, testo accorciato, estrazione degradata).

#### Scenario: Riscrittura non riuscita
- **GIVEN** `RICERCA_MODALITA` uguale a `riscrittura` e il modello generativo che va in timeout
- **WHEN** si chiama lo strumento con una query valida
- **THEN** `esito` è `ok`, non c'è `codice`, `query_usate` contiene solo la domanda originale e `nota` dichiara il ripiego della riscrittura

#### Scenario: Ripiego e testo accorciato
- **GIVEN** un reranking che ripiega e un passaggio più lungo di `RICERCA_TESTO_MAX`
- **WHEN** lo strumento restituisce il risultato
- **THEN** `nota` contiene sia il ripiego del reranking sia l'id del passaggio accorciato

### Requirement: Affidabilità e lista vuota per soglia nello strumento
Lo strumento SHALL restituire `affidabilita` in ogni passaggio e la lista vuota per soglia come `nessun_risultato`, con lo stesso messaggio della ricerca. La parte della `nota` sull'affidabilità MUST precedere quelle sul testo accorciato e sull'estrazione degradata. Lo schema dei parametri MUST NOT cambiare. La descrizione MUST spiegare `affidabilita` e la lista vuota per soglia.

#### Scenario: Passaggio media dallo strumento
- **GIVEN** la soglia bassa 0.70, la soglia alta 0.74 e una ricerca con un passaggio di punteggio 0.72 il cui testo supera il massimo
- **WHEN** si chiama lo strumento
- **THEN** il passaggio ha `affidabilita` `media` e la `nota` riporta prima l'affidabilità media e poi la troncatura

#### Scenario: Lista vuota per soglia dallo strumento
- **GIVEN** tutti i candidati sotto la soglia bassa
- **WHEN** si chiama lo strumento
- **THEN** il risultato ha `esito` `nessun_risultato`, nessun `codice`, `passaggi` vuota e il server resta attivo

#### Scenario: Affidabilità nella descrizione
- **WHEN** un client MCP legge la descrizione di `cerca_linee_guida`
- **THEN** la descrizione nomina `affidabilita` con i valori `alta` e `media` e dice che con una lista vuota bisogna dichiarare che l'informazione manca

#### Scenario: Schema invariato
- **WHEN** un client MCP elenca gli strumenti con soglie a 0 e con soglie calibrate
- **THEN** lo schema dei parametri di `cerca_linee_guida` è identico nei due casi
