# Spec Delta

## MODIFIED Requirements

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
