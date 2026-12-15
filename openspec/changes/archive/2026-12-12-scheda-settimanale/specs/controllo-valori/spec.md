# Spec Delta

## MODIFIED Requirements

### Requirement: Abbinamento della quantità al nutriente
Una quantità abbinata a un nutriente (energia, grassi, zuccheri, sale, proteine, carboidrati, fibre) SHALL essere confrontata solo con i valori di quel nutriente nei risultati degli strumenti, più i numeri scritti nei testi e nei messaggi. È abbinata se è seguita da «di <nutriente>», se è in `kcal` o `kJ` (energia), oppure se il nutriente la precede sulla stessa riga senza altre quantità in mezzo. Altrimenti valgono tutti i riferimenti.

#### Scenario: Zero preso dalla memoria (caso del 01/12/2026)
- **WHEN** nel turno `cerca_prodotto` ha restituito un prodotto con `"zuccheri": 10.6` e `"grassi": 0.0`, e la risposta scrive «contengono **0 g** di zuccheri»
- **THEN** il valore non è verificato

#### Scenario: Nutriente che precede sulla stessa riga
- **WHEN** il risultato ha `"zuccheri": 42.9` e `"grassi": 26.3`, e la risposta scrive «| Grassi | 26.3 g |» e «Zuccheri: 42,9 g»
- **THEN** entrambi i valori sono verificati

#### Scenario: Unità dell'energia
- **WHEN** il risultato ha `"energia_kcal": 510.0` e `"grassi": 26.3`, e la risposta scrive «Grassi 26,3 g e 510 kcal»
- **THEN** entrambi i valori sono verificati

#### Scenario: Altra quantità in mezzo
- **WHEN** il risultato ha `"zuccheri": 42.9` e `"grassi": 26.3`, e la risposta scrive «Zuccheri 42,9 g, 26,3 g»
- **THEN** 26,3 g non è abbinato a un nutriente e risulta verificato tra tutti i riferimenti

#### Scenario: Valore citato da un testo
- **WHEN** un passaggio restituito nel turno contiene «non superare 5 g di sale al giorno» e la risposta scrive «al massimo 5 g di sale»
- **THEN** il valore è verificato

#### Scenario: Carboidrati dopo un altro nutriente (caso del 12/12/2026)
- **WHEN** nel turno `calcola_fabbisogno` ha restituito i macronutrienti con `"grassi": 61` e `"carboidrati": 252`, e la risposta scrive «61 g di grassi e 252 g di carboidrati»
- **THEN** entrambi i valori sono verificati: 252 g è abbinato ai carboidrati che lo seguono, non ai grassi che lo precedono

#### Scenario: Fibre di un alimento
- **WHEN** nel turno `cerca_alimento` ha restituito un alimento con `"fibre": 2.4` e `"grassi": 0.3`, e la risposta scrive «2,4 g di fibre»
- **THEN** il valore è verificato, mentre «0,3 g di fibre» non lo è
