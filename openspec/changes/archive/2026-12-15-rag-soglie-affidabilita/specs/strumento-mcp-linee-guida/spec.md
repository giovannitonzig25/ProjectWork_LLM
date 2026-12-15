# Spec Delta

## ADDED Requirements

### Requirement: Affidabilità e lista vuota per soglia nello strumento
Lo strumento SHALL restituire `affidabilita` in ogni passaggio e la lista vuota per soglia come `nessun_risultato`, con lo stesso messaggio della ricerca. La parte della `nota` sull'affidabilità MUST precedere quelle sul testo accorciato e sull'estrazione degradata. Lo schema dei parametri MUST NOT cambiare. La descrizione MUST spiegare `affidabilita` e la lista vuota per soglia.

#### Scenario: Passaggio media dallo strumento
- **GIVEN** la soglia bassa 0.70, la soglia alta 0.74 e una ricerca con un passaggio di punteggio 0.72 il cui testo supera il massimo
- **WHEN** si chiama lo strumento
- **THEN** il passaggio ha `affidabilita` `media` e la `nota` riporta prima l'affidabilità media e poi la troncatura

#### Scenario: Lista vuota per soglia dallo strumento
- **GIVEN** tutti i candidati sotto la soglia bassa
- **WHEN** si chiama lo strumento
- **THEN** il risultato ha `esito` `nessun_risultato`, nessun `codice`, `passaggi` vuota e il server resta attivo

#### Scenario: Affidabilità nella descrizione
- **WHEN** un client MCP legge la descrizione di `cerca_linee_guida`
- **THEN** la descrizione nomina `affidabilita` con i valori `alta` e `media` e dice che con una lista vuota bisogna dichiarare che l'informazione manca

#### Scenario: Schema invariato
- **WHEN** un client MCP elenca gli strumenti con soglie a 0 e con soglie calibrate
- **THEN** lo schema dei parametri di `cerca_linee_guida` è identico nei due casi
