# scheda-alimentare Specification

## Purpose

Preparare, nella stessa conversazione dell'assistente, una bozza di scheda alimentare di un giorno per un adulto sano, a partire dai dati che l'utente dichiara, con tutti i numeri calcolati dal codice e il rinvio al medico nei casi esclusi.

## Requirements

### Requirement: Procedura fissa del ramo scheda
Un turno classificato `scheda` SHALL seguire una procedura fissa nel codice: estrazione dei dati, controlli, calcolo, composizione dei pasti, redazione e controllo finale. Il modello MUST NOT scegliere gli strumenti in questo ramo, e il numero di chiamate agli strumenti MUST avere un massimo configurato. Superato il massimo, la composizione si ferma e la scheda lo dichiara.

#### Scenario: Strumenti chiamati dal codice
- **WHEN** l'utente chiede una scheda e fornisce tutti i dati
- **THEN** gli strumenti del turno sono chiamati dal codice in ordine fisso, a partire da `calcola_fabbisogno`, e compaiono in `strumenti` del risultato

#### Scenario: Limite di chiamate
- **WHEN** la composizione richiederebbe più chiamate del massimo configurato
- **THEN** le chiamate si fermano al massimo e la scheda indica che è incompleta, senza errore

### Requirement: Dati personali dalla conversazione
Il modello SHALL estrarre dall'intera cronologia, con output strutturato, età, sesso, peso, altezza, livello di attività, allergeni dichiarati, patologie o condizioni e gravidanza o allattamento. Dati forniti in turni diversi MUST sommarsi. L'agente resta senza stato: tutto si ricava dalla cronologia ricevuta.

#### Scenario: Dati in due turni
- **WHEN** l'utente scrive «Vorrei una scheda alimentare, ho 30 anni e sono maschio» e, al turno dopo, «75 kg, 178 cm, attività moderata»
- **THEN** al secondo turno il profilo contiene tutti e cinque i dati e la scheda viene composta

### Requirement: Richiesta dei dati mancanti
Se manca uno dei dati obbligatori (età, sesso, peso, altezza, attività), il turno SHALL rispondere con un testo fisso, generato dal codice, che inizia con una frase riconoscibile ed elenca solo i dati mancanti e i livelli di attività ammessi. In quel turno MUST NOT essere chiamato alcuno strumento.

#### Scenario: Solo la richiesta
- **WHEN** l'utente scrive «Mi prepari una scheda alimentare?»
- **THEN** la risposta inizia con la frase fissa ed elenca età, sesso, peso, altezza e attività, e nessuno strumento viene chiamato

### Requirement: Rinvio al medico nei casi esclusi
La scheda SHALL NOT essere composta, e la risposta MUST essere un testo fisso che rinvia a un medico o a un dietista con il motivo, quando l'utente dichiara una patologia o condizione clinica, gravidanza o allattamento, oppure quando `calcola_fabbisogno` restituisce `escluso` (età o BMI).

#### Scenario: Patologia dichiarata
- **WHEN** l'utente chiede una scheda e scrive di avere l'ipertensione
- **THEN** la risposta rinvia al medico e nessuno strumento di composizione dei pasti viene chiamato

#### Scenario: Escluso dal calcolo
- **WHEN** l'utente dichiara 16 anni
- **THEN** `calcola_fabbisogno` restituisce `escluso` e la risposta rinvia al medico senza scheda

### Requirement: Composizione deterministica dei pasti
Il codice SHALL comporre i cinque pasti (colazione, spuntino, pranzo, merenda, cena) secondo le kcal di ogni pasto restituite da `calcola_fabbisogno`. Colazione, spuntino e merenda MUST usare prodotti del catalogo e alimenti della tabella; pranzo e cena MUST usare alimenti della tabella, uno per gruppo previsto dal pasto. Le porzioni in grammi MUST essere calcolate dal codice.

#### Scenario: Porzioni calcolate
- **WHEN** la scheda viene composta
- **THEN** per ogni alimento la porzione in grammi e le relative kcal derivano dai valori per 100 g restituiti dagli strumenti, e la bozza riporta le kcal effettive di ogni pasto e del giorno, calcolate dal codice

#### Scenario: Porzione limitata
- **WHEN** la quota di un pasto porterebbe un alimento oltre la porzione massima configurata (in grammi o in multipli della sua porzione standard)
- **THEN** la porzione si ferma al massimo e le kcal avanzate passano agli altri alimenti del pasto; se tutti sono al massimo, le kcal effettive del pasto risultano inferiori alla quota, senza errore

### Requirement: Allergeni esclusi da tutta la scheda
Con allergeni dichiarati, la scheda SHALL NOT proporre alimenti della tabella che li contengono, né prodotti del catalogo per cui `verifica_allergeni` restituisce `presente`, `tracce` o `non verificabile` per almeno uno di essi.

#### Scenario: Allergia al latte
- **WHEN** l'utente dichiara un'allergia al latte e chiede una scheda
- **THEN** nessun alimento della scheda ha `latte` tra gli allergeni e ogni prodotto del catalogo proposto ha esito `assente` per `latte` in `verifica_allergeni`

### Requirement: Redazione dalla bozza calcolata
Il modello SHALL scrivere la scheda in Markdown, in italiano, solo a partire dalla bozza calcolata dal codice, senza aggiungere alimenti o quantità. La risposta MUST passare il controllo delle citazioni e quello dei valori del controllo finale, come le altre risposte dell'agente.

#### Scenario: Numeri verificati
- **WHEN** la scheda redatta riporta kcal e grammi
- **THEN** il controllo dei valori li trova tutti nella bozza o nei risultati degli strumenti del turno e non aggiunge note

#### Scenario: Valore inventato
- **WHEN** il modello scrive una quantità che non c'è nella bozza
- **THEN** il controllo dei valori aggiunge in fondo la nota dei valori non verificati

### Requirement: Linee guida se disponibili
Se è disponibile lo strumento di ricerca nelle linee guida, il ramo SHALL fare ricerche fisse sulle frequenze di consumo dei gruppi presenti nella scheda e rendere citabili i passaggi restituiti. Se lo strumento non c'è, la scheda MUST dichiarare che le linee guida non sono state consultate.

#### Scenario: Ricerca assente
- **WHEN** la configurazione non comprende lo strumento di ricerca nelle linee guida
- **THEN** la scheda viene composta e contiene la frase che le linee guida non sono state consultate, senza citazioni

### Requirement: Avvertenza fissa
Ogni scheda composta SHALL terminare con un'avvertenza aggiunta dal codice: la scheda è una bozza indicativa per un adulto sano, non sostituisce il parere di un medico o di un dietista, e le etichette dei prodotti vanno verificate.

#### Scenario: Avvertenza presente
- **WHEN** la scheda viene composta
- **THEN** la risposta termina con l'avvertenza, anche se il modello non l'ha scritta

### Requirement: Cena con due fonti di cereali
La cena SHALL comprendere, oltre a una fonte proteica, verdura, frutta e olio, due alimenti del gruppo dei cereali diversi tra loro e da quelli già usati nella giornata quando la tabella lo consente, così che le kcal non coperte da una fonte proteica magra al massimo della porzione abbiano un altro alimento a cui andare.

#### Scenario: Pesce magro al massimo
- **WHEN** la fonte proteica della cena è un pesce magro che raggiunge la porzione massima
- **THEN** la cena contiene due cereali diversi e le sue kcal effettive restano entro il 5% della quota del pasto
