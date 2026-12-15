# Spec Delta

## MODIFIED Requirements

### Requirement: Contratto di uscita
Il risultato SHALL contenere `esito` (`ok`, `nessun_risultato` o `errore`), `messaggio` (testo in italiano), `passaggi` (lista) e `nota` (testo o null). Ogni passaggio SHALL contenere `id`, `testo`, `documento`, `direttiva`, `titolo_direttiva`, `sezione`, `pagina`, `pagina_fine`, `pagina_pdf`, `punteggio`, `contiene_tabella` e `qualita_estrazione`. L'ordine dei passaggi dipende dalla modalità di ricerca.

#### Scenario: Risultato con passaggi
- **WHEN** una ricerca valida trova dei punti
- **THEN** ogni passaggio ha tutti i campi del contratto, il `testo` è quello originale del chunk (senza prefissi per l'embedding) e, in modalità `base`, i punteggi non crescono scorrendo la lista

#### Scenario: Compatibilità con l'agente
- **GIVEN** il risultato serializzato in JSON
- **WHEN** lo si legge come fa l'agente (lista `passaggi`, ogni elemento con `id`)
- **THEN** ogni `id` restituito è riconosciuto come citazione verificata se compare nella risposta tra parentesi quadre

#### Scenario: Ordine per modalità
- **WHEN** una ricerca valida restituisce dei passaggi
- **THEN** in modalità `base` sono ordinati per `punteggio` decrescente, in `riscrittura` per `punteggio_rrf` decrescente, in `reranking` ed `entrambe` nell'ordine del reranker oppure, se il reranking ripiega, nell'ordine della fase precedente

### Requirement: Stesso embedding dell'ingestion
La domanda SHALL essere trasformata in vettore senza riscritture, con lo stesso modello e lo stesso prefisso per le domande registrati nella collezione. Se il modello configurato è diverso da quello della collezione, o la dimensione del vettore non coincide, la ricerca MUST restituire un errore che chiede di reindicizzare o di correggere la configurazione.

#### Scenario: Modello diverso da quello della collezione
- **GIVEN** una collezione creata con un modello diverso da quello configurato
- **WHEN** si esegue una ricerca
- **THEN** `esito` è `errore` e il messaggio nomina il modello della collezione e quello configurato

#### Scenario: Query aggiuntive con lo stesso prefisso
- **GIVEN** `RICERCA_MODALITA` uguale a `riscrittura` e un modello che genera due query aggiuntive
- **WHEN** si esegue la ricerca
- **THEN** le tre query sono trasformate in vettore con lo stesso modello e lo stesso prefisso per le domande, e la prima è la domanda originale senza modifiche

### Requirement: Nessun giudizio sul punteggio
La ricerca SHALL restituire i passaggi senza soglie sul punteggio; in modalità `base` MUST NOT usare un modello generativo. Il `punteggio` è sempre la similarità coseno restituita da Qdrant e MUST NOT essere presentato come prova che il passaggio contenga la risposta.

#### Scenario: Domanda senza risposta nel corpus
- **GIVEN** la modalità `base`
- **WHEN** si cerca una domanda non trattata dalle linee guida (es. una ricetta)
- **THEN** la ricerca restituisce comunque fino a k passaggi con il loro punteggio, senza esito diverso da `ok`

#### Scenario: Nessuna soglia nelle modalità avanzate
- **GIVEN** una modalità avanzata e passaggi con punteggio basso
- **WHEN** la ricerca termina senza che il reranker restituisca una lista vuota
- **THEN** nessun passaggio è escluso a causa del suo punteggio

## ADDED Requirements

### Requirement: Campi della modalità nel risultato
Un risultato con `esito` `ok` o `nessun_risultato` SHALL contenere `modalita` (la modalità configurata) e `query_usate` (le query cercate, la domanda originale per prima). Nelle modalità `riscrittura` ed `entrambe` ogni passaggio SHALL contenere anche `punteggio_rrf`. I risultati con `esito` `errore` MUST restare invariati.

#### Scenario: Campi aggiunti
- **WHEN** una ricerca valida termina con `esito` `ok` o `nessun_risultato`
- **THEN** il risultato ha `modalita` con la modalità configurata e `query_usate` con la lista delle query cercate, la domanda originale per prima; `punteggio_rrf` compare solo nei passaggi delle modalità `riscrittura` ed `entrambe`

#### Scenario: Errori invariati
- **WHEN** una ricerca termina con `esito` `errore`
- **THEN** il risultato ha `esito`, `codice`, `messaggio`, `passaggi` vuota e `nota`, come prima del change

### Requirement: Valutazione per modalità
Il comando di valutazione SHALL accettare la modalità (`base`, `riscrittura`, `reranking`, `entrambe` o `tutte`) e un file di domande facoltativo. Per ogni modalità MUST scrivere un file di risultati con la modalità nell'intestazione e nel nome, senza sovrascrivere quelli delle altre. Ogni riga MUST riportare modalità, query usate, chiamate al modello, durata e ripieghi.

#### Scenario: Modalità nel nome del file
- **WHEN** si esegue la valutazione in modalità `reranking` con k 5
- **THEN** il file scritto ha `mod-reranking` nel nome e la modalità nell'intestazione, e i file delle altre modalità restano intatti

#### Scenario: Non regressione della base
- **GIVEN** la collezione arricchita usata per la valutazione ufficiale del 13/12/2026
- **WHEN** si esegue la valutazione in modalità `base` e la si confronta con quella valutazione
- **THEN** il confronto dichiara le esecuzioni equivalenti

#### Scenario: Astensione nelle metriche
- **WHEN** una modalità restituisce `nessun_risultato`
- **THEN** il caso è contato come lista vuota corretta se la domanda è senza risposta nel corpus, come lista vuota errata se ha una fonte attesa

### Requirement: Domande composte con copertura delle fonti
Un file versionato separato da quello delle domande esistenti SHALL contenere almeno 3 domande composte, ciascuna con almeno due fonti attese (direttiva e pagine lette nel PDF prima di qualsiasi ricerca) in direttive diverse. Per queste domande la valutazione MUST riportare la copertura: quante fonti attese compaiono nei primi k. Il file delle domande esistenti MUST NOT cambiare.

#### Scenario: Copertura parziale
- **GIVEN** una domanda composta con fonti attese nelle direttive 3 e 9
- **WHEN** i primi k passaggi contengono una fonte pertinente della direttiva 3 e nessuna della direttiva 9
- **THEN** la copertura della domanda è 1 su 2

#### Scenario: Metriche separate
- **WHEN** si valutano insieme domande esistenti e composte
- **THEN** Hit@k e MRR@k sono calcolati sulle domande esistenti con fonte attesa, la copertura sulle composte

### Requirement: Confronto delle quattro modalità
Con la modalità `tutte` la valutazione SHALL eseguire le quattro modalità sulle stesse domande e scrivere un confronto con, per modalità: Hit@k, MRR@k, copertura delle composte, liste vuote corrette ed errate, chiamate al modello, latenza media e massima, ripieghi e domande migliorate o peggiorate rispetto a `base`. Il confronto MUST accettare più di due file e i file prodotti prima del change.

#### Scenario: Comando unico
- **GIVEN** la collezione indicizzata, Qdrant e LM Studio con il modello generativo caricato
- **WHEN** si esegue la valutazione con modalità `tutte` e k 5
- **THEN** vengono scritti quattro file di risultati e un documento di confronto con una colonna per modalità

#### Scenario: File precedenti al change
- **GIVEN** un file di risultati scritto prima del change, senza modalità né chiamate al modello
- **WHEN** lo si confronta con un file nuovo
- **THEN** il confronto lo tratta come modalità `base` senza chiamate al modello e produce le metriche senza errori

#### Scenario: Domanda peggiorata
- **GIVEN** una domanda con la fonte attesa in posizione 1 in `base` e assente nei primi k in `reranking`
- **WHEN** si esegue il confronto
- **THEN** la domanda è elencata tra le peggiorate della modalità `reranking`
