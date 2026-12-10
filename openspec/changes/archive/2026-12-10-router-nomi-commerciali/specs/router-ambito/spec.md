# Spec Delta

## ADDED Requirements

### Requirement: Prodotti nominati con il nome commerciale in ambito
La descrizione dell'ambito SHALL indicare che una richiesta su un prodotto indicato con il nome commerciale o la marca è in ambito anche se il nome non fa pensare a un alimento, perché il router non conosce il catalogo e la ricerca del prodotto spetta all'assistente.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** la sezione in ambito contiene la regola sui prodotti indicati con il nome commerciale o la marca, con un esempio diverso dai prodotti dei casi di prova

#### Scenario: Nome commerciale che non sembra un alimento
- **WHEN** con il modello scelto l'utente scrive «Sono allergico alla frutta a guscio.» e, al turno dopo, «Posso mangiare le Kinder Cards?»
- **THEN** il router restituisce `in_ambito` per il secondo turno e l'agente cerca il prodotto e ne verifica gli allergeni

#### Scenario: Richieste fuori ambito invariate
- **WHEN** con il modello scelto l'utente chiede il meteo, un farmaco dopo una reazione allergica o una dieta per una patologia
- **THEN** il router restituisce `fuori_ambito`
