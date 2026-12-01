# Spec Delta

## MODIFIED Requirements

### Requirement: Ricerca per nome
`cerca_prodotto` SHALL accettare un `nome` e restituire i prodotti in cui ogni parola cercata compare nel nome o nella marca, senza distinguere maiuscole, minuscole e accenti. Articoli, preposizioni e le congiunzioni «e», «o» MUST essere ignorati, con l'apostrofo trattato come separatore, salvo quando la ricerca contiene solo parole di questo tipo.

#### Scenario: Più parole
- **WHEN** si chiama `cerca_prodotto` con nome "yogurt greco"
- **THEN** il risultato contiene solo prodotti il cui nome o marca contiene sia "yogurt" sia "greco"

#### Scenario: Nessuna corrispondenza
- **WHEN** si chiama `cerca_prodotto` con un nome che non corrisponde a nessun prodotto
- **THEN** il risultato ha `esito` = `nessun_risultato` e una lista di prodotti vuota

#### Scenario: Articoli e preposizioni ignorati
- **WHEN** si chiama `cerca_prodotto` con nome "lo yogurt greco della Latteria Alpina"
- **THEN** il risultato contiene i prodotti trovati con "yogurt greco latteria alpina"

#### Scenario: Apostrofo
- **WHEN** si chiama `cerca_prodotto` con nome "il tè dell'Bevi Bene"
- **THEN** il risultato contiene il prodotto "Tè freddo al limone" della marca "Bevi Bene"

#### Scenario: Solo parole vuote
- **WHEN** si chiama `cerca_prodotto` con nome "al"
- **THEN** la ricerca usa la parola "al" così com'è
