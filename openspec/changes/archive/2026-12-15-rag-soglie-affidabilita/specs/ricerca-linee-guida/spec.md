# Spec Delta

<!-- Testo di partenza: le versioni di «Contratto di uscita», «Nessun giudizio sul punteggio» e «Valutazione per modalità»
     del change rag-advanced-retrieval. Questo change si archivia dopo di lui. -->

## MODIFIED Requirements

### Requirement: Contratto di uscita
Il risultato SHALL contenere `esito` (`ok`, `nessun_risultato` o `errore`), `messaggio` (testo in italiano), `passaggi` (lista) e `nota` (testo o null). Ogni passaggio SHALL contenere `id`, `testo`, `documento`, `direttiva`, `titolo_direttiva`, `sezione`, `pagina`, `pagina_fine`, `pagina_pdf`, `punteggio`, `affidabilita`, `contiene_tabella` e `qualita_estrazione`. L'ordine dei passaggi dipende dalla modalità di ricerca.

#### Scenario: Risultato con passaggi
- **WHEN** una ricerca valida trova dei punti che raggiungono la soglia bassa
- **THEN** ogni passaggio ha tutti i campi del contratto, il `testo` è quello originale del chunk (senza prefissi per l'embedding), `affidabilita` vale `alta` o `media` e, in modalità `base`, i punteggi non crescono scorrendo la lista

#### Scenario: Compatibilità con l'agente
- **GIVEN** il risultato serializzato in JSON
- **WHEN** lo si legge come fa l'agente (lista `passaggi`, ogni elemento con `id`)
- **THEN** ogni `id` restituito è riconosciuto come citazione verificata se compare nella risposta tra parentesi quadre

#### Scenario: Ordine per modalità
- **WHEN** una ricerca valida restituisce dei passaggi
- **THEN** in modalità `base` sono ordinati per `punteggio` decrescente, in `riscrittura` per `punteggio_rrf` decrescente, in `reranking` ed `entrambe` nell'ordine del reranker oppure, se il reranking ripiega, nell'ordine della fase precedente

### Requirement: Valutazione per modalità
Il comando di valutazione SHALL accettare la modalità (`base`, `riscrittura`, `reranking`, `entrambe` o `tutte`) e un file di domande facoltativo. Per ogni modalità MUST scrivere un file di risultati con la modalità nell'intestazione e nel nome, senza sovrascrivere quelli delle altre. Ogni riga MUST riportare modalità, query usate, chiamate al modello, durata e ripieghi.

#### Scenario: Modalità nel nome del file
- **WHEN** si esegue la valutazione in modalità `reranking` con k 5
- **THEN** il file scritto ha `mod-reranking` nel nome e la modalità nell'intestazione, e i file delle altre modalità restano intatti

#### Scenario: Non regressione della base
- **GIVEN** la collezione arricchita usata per la valutazione ufficiale del 13/12/2026 e le due soglie a 0
- **WHEN** si esegue la valutazione in modalità `base` e la si confronta con quella valutazione
- **THEN** il confronto dichiara le esecuzioni equivalenti

#### Scenario: Astensione nelle metriche
- **WHEN** una modalità restituisce `nessun_risultato`
- **THEN** il caso è contato come lista vuota corretta se la domanda è senza risposta nel corpus, come lista vuota errata se ha una fonte attesa

## REMOVED Requirements

### Requirement: Nessun giudizio sul punteggio
**Reason**: le soglie sullo score (Lez. 8, esercizio 4) escludono i passaggi sotto la soglia bassa e assegnano l'affidabilità, quindi la ricerca non restituisce più i passaggi «senza soglie». La parte che resta valida (il punteggio è la similarità coseno e non prova la risposta) passa al requisito «Il punteggio non prova la risposta». Il divieto del modello generativo in `base` è già nel requisito «Modalità base senza modello generativo» di `ricerca-avanzata-linee-guida`.
**Migration**: per il comportamento di prima si impostano `RICERCA_SOGLIA_BASSA=0` e `RICERCA_SOGLIA_ALTA=0` (requisito «Soglie disattivabili» di `soglie-affidabilita-linee-guida`).

## ADDED Requirements

### Requirement: Il punteggio non prova la risposta
Il `punteggio` SHALL essere sempre la similarità coseno restituita da Qdrant e MUST NOT essere presentato come prova che il passaggio contenga la risposta, nemmeno con `affidabilita` `alta`. Le soglie decidono solo quali passaggi escludere e quale affidabilità assegnare.

#### Scenario: Domanda senza risposta sopra la soglia bassa
- **GIVEN** la soglia bassa 0.70, la soglia alta 0.74 e una domanda senza risposta nel corpus con punteggio migliore 0.719
- **WHEN** si esegue la ricerca in modalità `base`
- **THEN** il risultato ha `esito` `ok`, i passaggi con punteggio almeno 0.70 hanno `affidabilita` `media` e la `nota` invita a verificarli sulla fonte

### Requirement: Soglie e affidabilità nella valutazione
La valutazione SHALL riportare nell'intestazione e nel file dei risultati le soglie usate, e per ogni passaggio la sua `affidabilita`. Una domanda del file può indicare un filtro per direttiva: la valutazione MUST usarlo nella ricerca e riportarlo nella riga. Il nome del file MUST distinguere le valutazioni con soglie diverse.

#### Scenario: Soglie nell'intestazione
- **GIVEN** la soglia bassa 0.70 e la soglia alta 0.74
- **WHEN** si esegue la valutazione con k 5
- **THEN** l'intestazione della tabella riporta le due soglie e ogni passaggio nel JSONL ha la sua `affidabilita`

#### Scenario: Valutazioni con e senza soglie
- **WHEN** si esegue la valutazione prima con le soglie a 0 e poi con le soglie calibrate, nello stesso minuto
- **THEN** i due file hanno nomi diversi e nessuno sovrascrive l'altro

#### Scenario: Filtro per direttiva di una domanda
- **GIVEN** una domanda con filtro sulla direttiva 6
- **WHEN** la valutazione la esegue
- **THEN** ogni passaggio restituito ha `direttiva` 6 e la riga riporta il filtro
