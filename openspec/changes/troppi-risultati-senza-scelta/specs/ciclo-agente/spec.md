# Spec Delta

## ADDED Requirements

### Requirement: Nessuna scelta autonoma con troppi risultati
Quando `cerca_prodotto` restituisce `troppi_risultati`, il system prompt SHALL istruire il modello a elencare i candidati con nome e codice a barre e a chiedere all'utente quale intende. Nello stesso turno il modello MUST NOT scegliere un candidato, MUST NOT chiamare altri strumenti sui candidati e MUST NOT riportare valori nutrizionali o allergeni, nemmeno dalla propria conoscenza.

#### Scenario: Regola presente
- **WHEN** si costruisce il system prompt
- **THEN** contiene la regola su `troppi_risultati`, con il divieto di scegliere un candidato e di riportare valori, e l'istruzione di elencare i candidati e chiedere

#### Scenario: Troppe corrispondenze con il modello reale
- **WHEN** con il modello scelto (Gemma 4 E4B) l'utente scrive «Quanti zuccheri ha la Coca-Cola?» e `cerca_prodotto` restituisce `troppi_risultati`
- **THEN** il turno chiama `cerca_prodotto` una sola volta e la risposta elenca i candidati con il codice a barre e chiede quale, senza valori nutrizionali
