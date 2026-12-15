# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
