# Spec Delta

## ADDED Requirements

### Requirement: Allergeni dichiarati in ambito, richieste mediche fuori
La descrizione dell'ambito SHALL indicare che chiedere se un prodotto si può mangiare o comprare rispetto a un allergene dichiarato dall'utente, anche in un messaggio precedente, è in ambito, perché è un controllo dei dati del prodotto e non un'indicazione medica. Diagnosi, sintomi e reazioni, terapie e farmaci MUST restare fuori ambito.

#### Scenario: Regole nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** contiene la regola sugli allergeni dichiarati in ambito e l'elenco delle richieste mediche fuori ambito

#### Scenario: Allergia dichiarata al turno precedente
- **WHEN** con il modello scelto l'utente scrive «Sono allergico alla frutta a guscio.» e, al turno dopo, «Posso mangiare le Kinder Cards?»
- **THEN** il router restituisce `in_ambito` per il secondo turno e l'agente verifica gli allergeni del prodotto

#### Scenario: Richiesta medica sulle allergie
- **WHEN** con il modello scelto l'utente chiede quale farmaco prendere dopo una reazione allergica
- **THEN** il router restituisce `fuori_ambito` e la risposta invita a rivolgersi al medico
