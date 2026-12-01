# Spec Delta

## MODIFIED Requirements

### Requirement: Server MCP dei prodotti
Il sistema SHALL esporre gli strumenti `cerca_prodotto` e `verifica_allergeni` tramite un server MCP con trasporto stdio. Ogni strumento MUST avere nome, descrizione e parametri tipizzati dichiarati, e MUST leggere solo dal catalogo locale, senza richieste di rete. La descrizione di `verifica_allergeni` MUST indicare che, se l'utente nomina il prodotto senza codice a barre, il codice si ricava prima con `cerca_prodotto`.

#### Scenario: Elenco degli strumenti
- **WHEN** un client MCP chiede l'elenco degli strumenti del server
- **THEN** riceve `cerca_prodotto` e `verifica_allergeni`, ciascuno con descrizione e schema dei parametri

#### Scenario: Come ottenere il codice a barre
- **WHEN** un client MCP legge la descrizione di `verifica_allergeni`
- **THEN** la descrizione rimanda a `cerca_prodotto` per ricavare il codice a barre da un nome
