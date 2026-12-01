# Spec Delta

## ADDED Requirements

### Requirement: Chiarimento solo per richieste davvero ambigue
Il system prompt SHALL definire ambigua una richiesta solo quando nessun prodotto è identificabile dalla conversazione oppure quando la ricerca trova troppi candidati. Un prodotto nominato senza codice a barre MUST NOT essere trattato come richiesta ambigua.

#### Scenario: Definizione presente
- **WHEN** si costruisce il system prompt
- **THEN** la regola sul chiarimento indica che un prodotto nominato senza codice a barre non è una richiesta ambigua

#### Scenario: Richiesta ambigua con il modello reale
- **WHEN** con il modello scelto l'utente scrive «Questo yogurt va bene?» senza aver nominato prodotti
- **THEN** l'agente chiede un chiarimento senza inventare un prodotto

### Requirement: Procedura per i prodotti nominati senza codice
Il system prompt SHALL istruire il modello a: quando l'utente nomina un prodotto senza codice a barre, cercarlo prima con `cerca_prodotto` per nome e usare poi il codice trovato con gli altri strumenti, anche nello stesso turno. Il codice MUST NOT essere chiesto all'utente né inventato. Se la ricerca trova pochi prodotti (esito `ok`), il modello usa gli altri strumenti su ciascuno; chiede di scegliere solo con `troppi_risultati`.

#### Scenario: Istruzione presente
- **WHEN** si costruisce il system prompt
- **THEN** contiene la procedura "prima `cerca_prodotto` per nome, poi il codice trovato" e il divieto di chiedere o inventare il codice a barre

#### Scenario: Catena di strumenti con il modello reale
- **WHEN** con il modello scelto (Gemma 4 E4B) l'utente scrive «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi?»
- **THEN** il turno chiama `cerca_prodotto` con il nome e poi `verifica_allergeni` con il codice trovato, senza chiedere il codice all'utente

#### Scenario: Pochi prodotti trovati
- **WHEN** `cerca_prodotto` per nome restituisce 3 prodotti con esito `ok` e l'utente ha dichiarato un allergene
- **THEN** l'agente verifica l'allergene su ciascuno dei 3 prodotti e riporta l'esito prodotto per prodotto, con nome e codice a barre
