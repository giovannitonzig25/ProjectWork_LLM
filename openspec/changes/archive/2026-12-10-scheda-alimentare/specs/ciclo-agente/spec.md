# Spec Delta

## MODIFIED Requirements

### Requirement: Strumenti caricati dai server MCP configurati
Gli strumenti SHALL essere caricati dai server MCP elencati in un file di configurazione, senza schemi scritti a mano nel codice. Aggiungere un server (es. quello del Retrieval) MUST richiedere solo una modifica della configurazione. Gli strumenti indicati in configurazione come strumenti della scheda MUST NOT essere passati al modello del ciclo dell'assistente: li usa solo il ramo della scheda.

#### Scenario: Server dei prodotti
- **WHEN** la configurazione elenca solo il server `prodotti`
- **THEN** il modello riceve gli strumenti `cerca_prodotto` e `verifica_allergeni` con le descrizioni esposte dal server

#### Scenario: Server aggiunto
- **WHEN** la configurazione elenca un secondo server che espone `cerca_linee_guida`
- **THEN** il modello riceve anche `cerca_linee_guida`, senza modifiche al codice

#### Scenario: Strumenti della scheda esclusi dal ciclo
- **WHEN** la configurazione elenca anche il server `scheda` e i suoi strumenti sono indicati come strumenti della scheda
- **THEN** il modello del ciclo dell'assistente riceve `cerca_prodotto`, `verifica_allergeni` ed eventualmente `cerca_linee_guida`, ma non `calcola_fabbisogno` né `cerca_alimento`
