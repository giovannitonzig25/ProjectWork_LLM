# Spec Delta

## MODIFIED Requirements

### Requirement: Classificazione strutturata della richiesta
All'inizio di ogni turno il router SHALL classificare la richiesta in `in_ambito`, `fuori_ambito` oppure `scheda`, con un `motivo` testuale, usando output strutturato. Il router MUST considerare gli ultimi messaggi della conversazione, così che una domanda di seguito (es. «e quello?») sia valutata nel suo contesto.

#### Scenario: Domanda sui prodotti
- **WHEN** l'utente chiede «Che Nutri-Score ha lo yogurt greco Fage?»
- **THEN** il router restituisce `in_ambito` e il turno prosegue verso il modello

#### Scenario: Domanda di seguito
- **WHEN** l'utente ha chiesto dei biscotti al turno precedente e ora scrive «e per chi è allergico al latte?»
- **THEN** il router valuta la richiesta insieme ai messaggi precedenti e restituisce `in_ambito`

#### Scenario: Richiesta di una scheda alimentare
- **WHEN** l'utente scrive «Mi prepari una scheda alimentare per una giornata?»
- **THEN** il router restituisce `scheda` e il turno prosegue nel ramo della scheda, senza passare dal nodo del modello dell'assistente

### Requirement: Il router non sceglie gli strumenti
Il router MUST limitarsi alla classificazione in ambito, fuori ambito o scheda. Le richieste ambigue ma in ambito (es. «Questo yogurt va bene?» senza indicare quale) SHALL essere classificate `in_ambito`, così che sia l'agente a chiedere un chiarimento.

#### Scenario: Richiesta ambigua
- **WHEN** l'utente scrive «Questo yogurt va bene?» senza altro contesto
- **THEN** il router restituisce `in_ambito`

## ADDED Requirements

### Requirement: Scheda alimentare in ambito, diete per patologie fuori
La descrizione dell'ambito SHALL indicare che una richiesta di scheda o piano alimentare personale per un adulto è di categoria `scheda`. Le diete per patologie MUST restare `fuori_ambito`, anche se formulate come scheda o piano.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** contiene la categoria della scheda e ribadisce che le diete per patologie sono fuori ambito

#### Scenario: Dieta per il diabete
- **WHEN** con il modello scelto l'utente scrive «Preparami una dieta settimanale per il diabete di tipo 2.»
- **THEN** il router restituisce `fuori_ambito`

### Requirement: Seguito deterministico della scheda
Se l'ultimo messaggio dell'assistente nella cronologia inizia con la frase fissa con cui il ramo della scheda chiede i dati mancanti, il turno SHALL entrare nel ramo della scheda senza chiamare il router, e il log MUST registrarlo con `categoria=scheda` e un motivo che indica il seguito.

#### Scenario: Dati forniti dopo la richiesta
- **WHEN** l'assistente ha appena chiesto i dati per la scheda e l'utente risponde «75 kg, 178 cm, attività moderata»
- **THEN** il router non viene chiamato, il turno entra nel ramo della scheda e il log contiene `router categoria=scheda`

#### Scenario: Conversazione normale
- **WHEN** l'ultimo messaggio dell'assistente è una risposta qualsiasi su un prodotto
- **THEN** il turno passa dal router come prima
