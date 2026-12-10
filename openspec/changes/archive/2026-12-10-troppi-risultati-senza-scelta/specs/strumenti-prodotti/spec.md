# Spec Delta

## MODIFIED Requirements

### Requirement: Troppe corrispondenze
Se una ricerca per nome trova più prodotti della soglia configurata, `cerca_prodotto` SHALL restituire `esito` = `troppi_risultati`, il numero totale di corrispondenze e un elenco ridotto di candidati (codice a barre, nome, marca), senza valori nutrizionali, con un messaggio che invita a precisare. Il messaggio MUST indicare di non scegliere un candidato e di non riportare valori, ma di elencare i candidati e chiedere all'utente quale intende.

#### Scenario: Ricerca generica
- **WHEN** la soglia è 5 e si chiama `cerca_prodotto` con un nome che corrisponde a 12 prodotti
- **THEN** il risultato ha `esito` = `troppi_risultati`, totale 12 e al massimo 5 candidati senza valori nutrizionali

#### Scenario: Messaggio senza scelta autonoma
- **WHEN** `cerca_prodotto` restituisce `troppi_risultati`
- **THEN** il messaggio dice di non scegliere un candidato e di non riportare valori, e di chiedere all'utente quale prodotto intende
