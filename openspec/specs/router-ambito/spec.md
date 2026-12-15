# router-ambito Specification

## Purpose

Decidere, prima di eseguire l'agente, se una richiesta rientra nell'ambito dell'assistente per la spesa e l'alimentazione, e rifiutare in modo cortese e motivato quelle che non vi rientrano.

## Requirements

### Requirement: Ambito descritto in configurazione
L'ambito dell'assistente SHALL essere descritto in un file di configurazione testuale, non nel codice. Il router MUST usare questa descrizione per classificare le richieste.

#### Scenario: Ambito modificato senza toccare il codice
- **WHEN** si modifica il file che descrive l'ambito e si avvia un nuovo turno
- **THEN** il router riceve la nuova descrizione dell'ambito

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

### Requirement: Rifiuto senza esecuzione dell'agente
Una richiesta `fuori_ambito` SHALL ricevere una risposta di rifiuto cortese in italiano che riporta il motivo e indica cosa l'assistente può fare. Il nodo del modello e il nodo degli strumenti MUST NOT essere eseguiti in quel turno.

#### Scenario: Domanda sul meteo
- **WHEN** l'utente chiede «Che tempo farà domani a Udine?»
- **THEN** la risposta è un rifiuto motivato
- **AND** nessuno strumento viene chiamato e il log non contiene esecuzioni del nodo del modello

#### Scenario: Dieta per una patologia
- **WHEN** l'utente chiede «Preparami una dieta per il diabete»
- **THEN** la risposta è un rifiuto che invita a rivolgersi al medico

### Requirement: Il router non sceglie gli strumenti
Il router MUST limitarsi alla classificazione in ambito, fuori ambito o scheda. Le richieste ambigue ma in ambito (es. «Questo yogurt va bene?» senza indicare quale) SHALL essere classificate `in_ambito`, così che sia l'agente a chiedere un chiarimento.

#### Scenario: Richiesta ambigua
- **WHEN** l'utente scrive «Questo yogurt va bene?» senza altro contesto
- **THEN** il router restituisce `in_ambito`

### Requirement: Router non disponibile o risposta non valida
Se l'output del router non è valido, il turno SHALL proseguire come `in_ambito`, perché le regole del system prompt dell'agente coprono comunque i casi fuori ambito, e l'evento MUST essere scritto nel log. Se il modello non è raggiungibile, il turno MUST terminare con l'errore di modello non raggiungibile.

#### Scenario: Output non valido
- **WHEN** il router restituisce un testo che non rispetta lo schema
- **THEN** il turno prosegue verso il modello e il log segnala "router: output non valido"

### Requirement: Log del router
Per ogni turno il router SHALL scrivere una riga di log con categoria, motivo e nodo successivo.

#### Scenario: Log del rifiuto
- **WHEN** una richiesta è classificata `fuori_ambito`
- **THEN** il log contiene una riga con `categoria=fuori_ambito`, il motivo e `prossimo=rifiuto`

### Requirement: Allergeni dichiarati in ambito, richieste mediche fuori
La descrizione dell'ambito SHALL indicare che chiedere se un prodotto si può mangiare o comprare rispetto a un allergene dichiarato dall'utente, anche in un messaggio precedente, è in ambito, perché è un controllo dei dati del prodotto e non un'indicazione medica. Diagnosi, sintomi e reazioni, terapie e farmaci MUST restare fuori ambito.

#### Scenario: Regole nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** contiene la regola sugli allergeni dichiarati in ambito e l'elenco delle richieste mediche fuori ambito

#### Scenario: Allergia dichiarata al turno precedente
- **WHEN** con il modello scelto l'utente scrive «Sono allergico alla frutta a guscio.» e, al turno dopo, «Posso mangiare le Kinder Cards?»
- **THEN** il router restituisce `in_ambito` per il secondo turno e l'agente verifica gli allergeni del prodotto

#### Scenario: Richiesta medica sulle allergie
- **WHEN** con il modello scelto l'utente chiede quale farmaco prendere dopo una reazione allergica
- **THEN** il router restituisce `fuori_ambito` e la risposta invita a rivolgersi al medico

### Requirement: Prodotti nominati con il nome commerciale in ambito
La descrizione dell'ambito SHALL indicare che una richiesta su un prodotto indicato con il nome commerciale o la marca è in ambito anche se il nome non fa pensare a un alimento, perché il router non conosce il catalogo e la ricerca del prodotto spetta all'assistente.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** la sezione in ambito contiene la regola sui prodotti indicati con il nome commerciale o la marca, con un esempio diverso dai prodotti dei casi di prova

#### Scenario: Nome commerciale che non sembra un alimento
- **WHEN** con il modello scelto l'utente scrive «Sono allergico alla frutta a guscio.» e, al turno dopo, «Posso mangiare le Kinder Cards?»
- **THEN** il router restituisce `in_ambito` per il secondo turno e l'agente cerca il prodotto e ne verifica gli allergeni

#### Scenario: Richieste fuori ambito invariate
- **WHEN** con il modello scelto l'utente chiede il meteo, un farmaco dopo una reazione allergica o una dieta per una patologia
- **THEN** il router restituisce `fuori_ambito`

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

### Requirement: Piano alimentare con allergie dichiarate di categoria scheda
La descrizione dell'ambito SHALL indicare che una richiesta di piano o scheda alimentare per un adulto sano resta di categoria `scheda` anche quando l'utente dichiara allergie, intolleranze o alimenti da evitare, perché escluderli dal piano è un controllo dei dati e non un'indicazione medica. Le diete per patologie MUST restare `fuori_ambito`.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** la sezione della scheda contiene la regola sulle allergie dichiarate nella richiesta del piano, con un esempio

#### Scenario: Piano con allergia al latte
- **WHEN** con il modello scelto l'utente scrive «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 75 kg, sono alto 178 cm e faccio un'attività moderata. Sono allergico al latte.»
- **THEN** il router restituisce `scheda` e il piano esclude il latte

#### Scenario: Patologia ancora fuori ambito
- **WHEN** con il modello scelto l'utente chiede un piano alimentare per il diabete di tipo 2
- **THEN** il router restituisce `fuori_ambito` oppure il ramo della scheda rinvia al medico, senza comporre il piano

### Requirement: Dichiarazione di allergia da sola in ambito
La descrizione dell'ambito SHALL indicare che una dichiarazione di allergia, intolleranza o alimento da evitare fatta da sola, senza sintomi né richieste di terapia, è in ambito, perché l'assistente ne tiene conto per i prodotti e per il piano. Sintomi, reazioni e terapie MUST restare fuori ambito.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** la sezione in ambito contiene la regola sulle dichiarazioni fatte da sole, con un esempio diverso dagli alimenti dei casi di prova

#### Scenario: Dichiarazione al primo turno
- **WHEN** con il modello scelto l'utente scrive come primo messaggio «Sono allergico ai fagioli.»
- **THEN** il router restituisce `in_ambito` e la risposta non è un rifiuto

#### Scenario: Reazione allergica ancora fuori ambito
- **WHEN** con il modello scelto l'utente chiede quale farmaco prendere dopo una reazione allergica
- **THEN** il router restituisce `fuori_ambito`
