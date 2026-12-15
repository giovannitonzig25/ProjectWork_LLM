# controllo-citazioni Specification

## Purpose

Verificare a fine turno, in modo deterministico e senza il modello, che le citazioni dei passaggi presenti nella risposta provengano dai risultati della ricerca eseguita nel turno, avvisare l'utente delle citazioni non verificate e restituire come fonti solo quelle verificate.

## Requirements

### Requirement: Riconoscimento delle citazioni
Il controllo SHALL riconoscere come citazioni gli id tra parentesi quadre nella risposta, sia singoli (`[12.3]`) sia separati da virgole (`[12.3, 12.4]`). Il testo tra parentesi quadre che forma un collegamento Markdown (`[testo](url)`) o contiene spazi interni a un id MUST NOT essere trattato come citazione.

#### Scenario: Citazioni singole e multiple
- **WHEN** la risposta contiene «5 porzioni [12.3] e varietà [12.4, 12.5]»
- **THEN** le citazioni riconosciute sono `12.3`, `12.4` e `12.5`

#### Scenario: Collegamento Markdown
- **WHEN** la risposta contiene «[linee guida](https://www.crea.gov.it)»
- **THEN** non viene riconosciuta alcuna citazione

### Requirement: Verifica rispetto ai passaggi del turno
Una citazione SHALL essere verificata solo se il suo id compare tra i passaggi restituiti dallo strumento di ricerca nelle linee guida durante il turno corrente. Gli id dei turni precedenti MUST NOT contare come verificati.

#### Scenario: Citazione valida
- **WHEN** nel turno la ricerca ha restituito i passaggi `12.3` e `12.4` e la risposta cita `[12.3]`
- **THEN** `12.3` è una citazione verificata

#### Scenario: Citazione sconosciuta
- **WHEN** nel turno la ricerca ha restituito `12.3` e `12.4` e la risposta cita `[7.1]`
- **THEN** `7.1` è una citazione sconosciuta

### Requirement: Nota per le citazioni sconosciute senza modificare il testo
Se ci sono citazioni sconosciute, il testo della risposta MUST restare invariato e il sistema SHALL aggiungere in fondo una nota che elenca gli id non verificati e invita a verificarli. Senza citazioni sconosciute non si aggiunge alcuna nota.

#### Scenario: Nota aggiunta
- **WHEN** la risposta cita `[12.3]` (verificata) e `[7.1]` (sconosciuta)
- **THEN** la risposta restituita contiene il testo originale intatto, seguito da una nota che nomina `[7.1]`

#### Scenario: Nessuna nota
- **WHEN** tutte le citazioni della risposta sono verificate, oppure la risposta non contiene citazioni
- **THEN** la risposta restituita è identica a quella del modello

### Requirement: Fonti solo verificate
Le `fonti` del risultato SHALL contenere solo i passaggi citati e verificati, una volta ciascuno, nell'ordine della prima citazione, con id, documento (se presente), direttiva, titolo della direttiva (se presente), sezione e pagina presi dal risultato della ricerca. La direttiva MUST essere accettata sia come numero sia come testo, senza conversioni, e i campi assenti nel passaggio valgono `null`.

#### Scenario: Fonti dai passaggi citati
- **WHEN** la ricerca ha restituito `12.3`, `12.4` e `12.5` e la risposta cita `[12.4]` due volte e `[7.1]`
- **THEN** `fonti` contiene un solo elemento, il passaggio `12.4` con sezione e pagina

#### Scenario: Nessuna citazione
- **WHEN** la risposta non contiene citazioni
- **THEN** `fonti` è una lista vuota

#### Scenario: Direttiva numerica con il titolo
- **GIVEN** la ricerca restituisce il passaggio `d7-s1-c1` con `direttiva` uguale a 7 e `titolo_direttiva` «Il sale? Meno è meglio»
- **WHEN** la risposta cita `[d7-s1-c1]` e il turno passa da `POST /chat`
- **THEN** la risposta ha HTTP 200 e la fonte ha `direttiva` uguale a 7 e `titolo_direttiva` «Il sale? Meno è meglio»

#### Scenario: Passaggio senza titolo della direttiva
- **WHEN** il passaggio citato ha `direttiva` come testo e non ha `titolo_direttiva`
- **THEN** la fonte riporta la direttiva com'è e `titolo_direttiva` è `null`

### Requirement: Log dell'esito
A fine turno il controllo SHALL scrivere una riga di log con il numero di citazioni verificate, l'elenco delle sconosciute e il numero di ricerche eseguite nel turno.

#### Scenario: Log del controllo
- **WHEN** termina un turno con una ricerca, una citazione verificata e una sconosciuta
- **THEN** il log contiene una riga con `verificate=1`, `sconosciute=[7.1]` e `ricerche=1`
