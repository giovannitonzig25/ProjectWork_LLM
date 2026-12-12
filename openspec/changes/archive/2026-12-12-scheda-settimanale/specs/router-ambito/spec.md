# Spec Delta

## ADDED Requirements

### Requirement: Piano alimentare con allergie dichiarate di categoria scheda
La descrizione dell'ambito SHALL indicare che una richiesta di piano o scheda alimentare per un adulto sano resta di categoria `scheda` anche quando l'utente dichiara allergie, intolleranze o alimenti da evitare, perché escluderli dal piano è un controllo dei dati e non un'indicazione medica. Le diete per patologie MUST restare `fuori_ambito`.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** la sezione della scheda contiene la regola sulle allergie dichiarate nella richiesta del piano, con un esempio

#### Scenario: Piano con allergia al latte
- **WHEN** con il modello scelto l'utente scrive «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 75 kg, sono alto 178 cm e faccio un'attività moderata. Sono allergico al latte.»
- **THEN** il router restituisce `scheda` e il piano esclude il latte

#### Scenario: Patologia ancora fuori ambito
- **WHEN** con il modello scelto l'utente chiede un piano alimentare per il diabete di tipo 2
- **THEN** il router restituisce `fuori_ambito` oppure il ramo della scheda rinvia al medico, senza comporre il piano

### Requirement: Dichiarazione di allergia da sola in ambito
La descrizione dell'ambito SHALL indicare che una dichiarazione di allergia, intolleranza o alimento da evitare fatta da sola, senza sintomi né richieste di terapia, è in ambito, perché l'assistente ne tiene conto per i prodotti e per il piano. Sintomi, reazioni e terapie MUST restare fuori ambito.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** la sezione in ambito contiene la regola sulle dichiarazioni fatte da sole, con un esempio diverso dagli alimenti dei casi di prova

#### Scenario: Dichiarazione al primo turno
- **WHEN** con il modello scelto l'utente scrive come primo messaggio «Sono allergico ai fagioli.»
- **THEN** il router restituisce `in_ambito` e la risposta non è un rifiuto

#### Scenario: Reazione allergica ancora fuori ambito
- **WHEN** con il modello scelto l'utente chiede quale farmaco prendere dopo una reazione allergica
- **THEN** il router restituisce `fuori_ambito`
