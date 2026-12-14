## MODIFIED Requirements

### Requirement: Conversazioni persistenti
Conversazioni e messaggi SHALL restare disponibili dopo il riavvio del backend e del database. Lo schema del database SHALL essere creato all'avvio del backend se non esiste, senza cancellare i dati già presenti. Se le tabelle esistono ma manca una colonna aggiunta in seguito, l'avvio SHALL aggiungerla senza modificare i messaggi già salvati.

#### Scenario: Riavvio
- **GIVEN** una conversazione con alcuni messaggi
- **WHEN** backend e database vengono riavviati
- **THEN** `GET /conversazioni/{id}` restituisce gli stessi messaggi di prima

#### Scenario: Avvio ripetuto
- **WHEN** il backend si avvia su un database che contiene già le tabelle e dei dati
- **THEN** i dati restano invariati

#### Scenario: Database creato prima della colonna `allegato`
- **GIVEN** un database con la tabella `messaggi` senza la colonna `allegato` e alcuni messaggi
- **WHEN** il backend si avvia
- **THEN** la colonna esiste, i messaggi già presenti hanno `allegato` uguale a `null` e il resto è invariato
