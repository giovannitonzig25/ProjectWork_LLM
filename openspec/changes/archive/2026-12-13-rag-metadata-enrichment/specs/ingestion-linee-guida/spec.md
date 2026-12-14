## ADDED Requirements

### Requirement: Testo arricchito per l'embedding
Con l'arricchimento attivo, il testo inviato al modello di embedding per ogni chunk SHALL contenere, dopo il prefisso per i documenti e prima del testo del chunk, il numero e il titolo della direttiva e il titolo della sezione. L'arricchimento SHALL essere attivo per default. Disattivato esplicitamente, il testo SHALL essere il prefisso seguito dal solo testo del chunk, come nella baseline. L'arricchimento MUST NOT cambiare `testo`, gli altri campi del payload, gli ID o il chunking.

#### Scenario: Testo inviato con arricchimento
- **GIVEN** l'arricchimento attivo, il prefisso `search_document: ` e un chunk della direttiva 7 «Il sale? Meno è meglio», sezione «1. Abbiamo bisogno del sale?»
- **WHEN** si calcolano gli embedding
- **THEN** il testo ricevuto dal modello inizia con `search_document: `, contiene «7», «Il sale? Meno è meglio» e «1. Abbiamo bisogno del sale?» e termina con il testo originale del chunk

#### Scenario: Arricchimento attivo per default
- **GIVEN** nessuna configurazione esplicita dell'arricchimento
- **WHEN** si calcolano gli embedding
- **THEN** il testo ricevuto dal modello contiene i titoli di direttiva e sezione prima del testo del chunk

#### Scenario: Testo inviato senza arricchimento
- **GIVEN** l'arricchimento disattivato esplicitamente, per riprodurre la baseline
- **WHEN** si calcolano gli embedding
- **THEN** il testo ricevuto dal modello è esattamente il prefisso seguito dal testo del chunk

#### Scenario: Payload invariato
- **GIVEN** la stessa analisi del PDF eseguita con e senza arricchimento
- **WHEN** si confrontano i chunk prodotti
- **THEN** `id`, UUID, `testo` e gli altri metadati del payload coincidono, tranne l'impronta

#### Scenario: Valore di configurazione non valido
- **WHEN** l'arricchimento è configurato con un valore non previsto
- **THEN** il comando termina con un messaggio che nomina la variabile e i valori ammessi, senza contattare alcun servizio

### Requirement: Cambio di arricchimento con upsert
Un cambio di arricchimento SHALL cambiare l'impronta dell'ingestion e ricalcolare gli embedding di tutti i chunk, aggiornando i punti esistenti con upsert senza ricreare la collezione. La collezione MUST registrare il nuovo arricchimento solo dopo che upsert e rimozione degli obsoleti sono riusciti. Una collezione senza arricchimento registrato MUST essere trattata come non arricchita.

#### Scenario: Da baseline a testo arricchito
- **GIVEN** la collezione della baseline con 811 punti e nessun arricchimento registrato
- **WHEN** si esegue l'ingestion con l'arricchimento attivo e senza l'opzione di ricreazione
- **THEN** la collezione non viene ricreata, ha ancora 811 punti con gli stessi ID, tutti con la nuova impronta, e registra l'arricchimento attivo

#### Scenario: Ritorno alla baseline
- **GIVEN** la collezione arricchita
- **WHEN** si esegue l'ingestion con l'arricchimento disattivato
- **THEN** la collezione ha gli stessi punti con l'impronta della baseline, registra l'arricchimento disattivato e i testi inviati al modello coincidono con quelli della baseline

#### Scenario: Errore durante il cambio
- **GIVEN** la collezione della baseline
- **WHEN** l'ingestion con arricchimento attivo si interrompe per un errore di embedding prima dell'upsert
- **THEN** la collezione non è modificata e continua a registrare la configurazione precedente

### Requirement: Collezione in aggiornamento non coerente
Prima di scrivere il primo punto, l'ingestion SHALL segnare nei metadati della collezione che è in aggiornamento. Solo dopo upsert e rimozione degli obsoleti riusciti MUST segnarla come completa. Una collezione rimasta in aggiornamento MUST essere rifiutata dalla ricerca e dalla valutazione, finché un'ingestion non termina con successo. Una collezione senza questo stato registrato vale come completa.

#### Scenario: Upsert interrotto
- **GIVEN** la collezione completa della baseline
- **WHEN** l'ingestion con arricchimento attivo si interrompe per un errore di Qdrant durante l'upsert
- **THEN** la collezione resta segnata come in aggiornamento e una ricerca successiva restituisce `esito` uguale a `errore`, con un messaggio che chiede di rieseguire l'ingestion

#### Scenario: Riesecuzione dopo l'interruzione
- **GIVEN** una collezione rimasta in aggiornamento
- **WHEN** si riesegue l'ingestion fino in fondo
- **THEN** la collezione è segnata come completa, ha 811 punti con la stessa impronta e la ricerca torna a funzionare

### Requirement: Indici di payload senza reindicizzare
Un comando SHALL creare gli indici di payload mancanti su una collezione esistente senza calcolare embedding né modificare i punti. Se la collezione non esiste, MUST indicare di eseguire l'ingestion.

#### Scenario: Indice aggiunto alla collezione esistente
- **GIVEN** la collezione della baseline con indice solo su `direttiva`
- **WHEN** si esegue il comando dei soli indici con LM Studio spento
- **THEN** la collezione ha un indice booleano su `contiene_tabella`, il numero di punti e i vettori non cambiano e il servizio di embedding non viene contattato

## MODIFIED Requirements

### Requirement: Collezione Qdrant dedicata
L'ingestion SHALL scrivere in una collezione dedicata alle linee guida CREA, con distanza coseno e dimensione dei vettori pari a quella del modello. La collezione MUST registrare il modello di embedding, la dimensione, i prefissi e l'arricchimento del testo usati, e MUST avere un indice sul campo di payload `direttiva` (intero) e uno su `contiene_tabella` (booleano). Ogni chunk diventa un solo punto, con il vettore e un payload che contiene tutti i metadati del chunk.

#### Scenario: Prima ingestion
- **GIVEN** Qdrant raggiungibile e la collezione assente
- **WHEN** si esegue l'ingestion completa
- **THEN** la collezione esiste con distanza coseno, dimensione 768, modello e arricchimento registrati e indici su `direttiva` e `contiene_tabella`, e il numero di punti è uguale al numero di chunk del riepilogo
