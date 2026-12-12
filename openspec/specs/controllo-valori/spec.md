# controllo-valori Specification

## Purpose

Verificare a fine turno, in modo deterministico e senza il modello, che le quantità con unità di misura scritte nella risposta (grammi, milligrammi, chilocalorie, kilojoule) provengano dai risultati degli strumenti del turno o dalla conversazione, e avvisare l'utente dei valori non verificati senza modificare il testo del modello (Spec §4.5).

## Requirements

### Requirement: Riconoscimento delle quantità nella risposta
Il controllo SHALL riconoscere come quantità un numero seguito da un'unità tra `g`, `mg`, `kcal` e `kJ`, con o senza spazio, con la virgola o il punto come separatore decimale, senza distinguere maiuscole e minuscole. La base di riferimento «per 100 g» (anche «/100 g» o «100g» dopo «per») MUST NOT essere trattata come quantità.

#### Scenario: Quantità in formati diversi
- **WHEN** la risposta contiene «Zuccheri: 42,9 g, sale 0.445g, energia 510 kcal»
- **THEN** le quantità riconosciute sono 42,9 g, 0,445 g e 510 kcal

#### Scenario: Base per 100 g
- **WHEN** la risposta contiene «Valori nutrizionali (per 100 g)»
- **THEN** non viene riconosciuta alcuna quantità

#### Scenario: Numeri senza unità
- **WHEN** la risposta contiene «5 porzioni al giorno» o il codice a barre «8000500269169»
- **THEN** non viene riconosciuta alcuna quantità

### Requirement: Valori di riferimento del turno
I valori di riferimento SHALL essere tutti i numeri presenti nei risultati degli strumenti eseguiti nel turno corrente, sia come campi numerici sia dentro i testi, e tutti i numeri presenti nei messaggi precedenti della conversazione, sia dell'utente sia dell'assistente.

#### Scenario: Valore da un risultato di strumento
- **WHEN** nel turno `cerca_prodotto` ha restituito `"zuccheri": 42.9` e la risposta scrive «42,9 g di zuccheri»
- **THEN** il valore è verificato

#### Scenario: Valore dal testo di un passaggio
- **WHEN** un passaggio restituito nel turno contiene «circa 400 g di frutta e verdura» e la risposta scrive «400 g»
- **THEN** il valore è verificato

#### Scenario: Valore da un messaggio precedente
- **WHEN** l'utente ha scritto in un messaggio precedente «ne mangio 30 g al giorno» e la risposta scrive «30 g»
- **THEN** il valore è verificato

#### Scenario: Valore inventato
- **WHEN** nel turno nessuno strumento ha restituito lo 0 e nessun messaggio lo contiene, e la risposta scrive «0 g di zuccheri»
- **THEN** il valore non è verificato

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

### Requirement: Tolleranza di arrotondamento
Una quantità scritta con `d` cifre decimali SHALL essere verificata se differisce da un valore di riferimento al più di mezza unità della sua ultima cifra (0,5 per un intero, 0,05 con un decimale, 0,005 con due). L'unità di misura scritta non viene confrontata.

#### Scenario: Valore arrotondato
- **WHEN** il valore di riferimento è 0.445 e la risposta scrive «0,45 g» oppure «0,4 g»
- **THEN** il valore è verificato

#### Scenario: Arrotondamento oltre la tolleranza
- **WHEN** l'unico valore di riferimento è 26.3 e la risposta scrive «27 g»
- **THEN** il valore non è verificato

### Requirement: Nota per i valori non verificati senza modificare il testo
Se ci sono quantità non verificate, il testo del modello MUST restare invariato e il sistema SHALL aggiungere in fondo alla risposta una nota che le elenca, una volta ciascuna, e invita a verificarle sull'etichetta. Senza valori non verificati non si aggiunge alcuna nota. La nota delle citazioni e quella dei valori MUST poter comparire insieme.

#### Scenario: Nota aggiunta
- **WHEN** la risposta contiene «42,9 g» (verificato) e «0 g» due volte (non verificato)
- **THEN** la risposta restituita contiene il testo originale intatto, seguito da una nota che nomina «0 g» una sola volta

#### Scenario: Nessuna nota
- **WHEN** tutte le quantità della risposta sono verificate, oppure la risposta non contiene quantità
- **THEN** la risposta restituita non ha la nota dei valori

### Requirement: Log dell'esito dei valori
A fine turno il controllo SHALL scrivere una riga di log con il numero di quantità verificate e l'elenco di quelle non verificate, anche quando sono zero.

#### Scenario: Log del controllo
- **WHEN** termina un turno la cui risposta ha due quantità verificate e la quantità non verificata «0 g»
- **THEN** il log contiene una riga con `verificati=2` e l'elenco `sconosciuti` che nomina «0 g»

### Requirement: Ambito del controllo
Il controllo SHALL applicarsi a ogni turno che arriva al controllo finale, compreso quello terminato per il limite di passi. Le risposte di rifiuto del router MUST NOT essere controllate, perché non contengono dati del modello.

#### Scenario: Rifiuto del router
- **WHEN** il router classifica la richiesta come fuori ambito
- **THEN** non si scrive la riga di log dei valori e la risposta è il rifiuto senza note
