# scheda-alimentare Specification

## Purpose

Preparare, nella stessa conversazione dell'assistente, una bozza di piano alimentare (fabbisogno, pasti e frequenze settimanali delle fonti proteiche) per un adulto sano, a partire dai dati che l'utente dichiara, con tutti i numeri calcolati dal codice e il rinvio al medico nei casi esclusi.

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
Il modello SHALL estrarre dall'intera cronologia, con output strutturato, età, sesso, peso, altezza, livello di attività, allergie, intolleranze o alimenti che l'utente dice di non poter mangiare, patologie o condizioni e gravidanza o allattamento. Dati forniti in turni diversi MUST sommarsi, anche quando l'allergia è dichiarata prima della richiesta del piano. L'agente resta senza stato: tutto si ricava dalla cronologia ricevuta.

#### Scenario: Dati in due turni
- **WHEN** l'utente scrive «Vorrei una scheda alimentare, ho 30 anni e sono maschio» e, al turno dopo, «75 kg, 178 cm, attività moderata»
- **THEN** al secondo turno il profilo contiene tutti e cinque i dati e la scheda viene composta

#### Scenario: Allergia dichiarata in un turno precedente
- **WHEN** l'utente scrive «Sono allergico ai fagioli», riceve una risposta e in un turno successivo chiede il piano alimentare con tutti i dati
- **THEN** il profilo estratto contiene i fagioli tra gli alimenti da escludere e nessun alimento del piano li contiene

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
Il codice SHALL comporre un piano di sette giorni, ciascuno con i cinque pasti (colazione, spuntino, pranzo, merenda, cena) secondo le kcal di ogni pasto restituite da `calcola_fabbisogno`. Colazione, spuntino e merenda MUST usare prodotti del catalogo e alimenti della tabella; pranzo e cena MUST usare alimenti della tabella. Le porzioni in grammi MUST essere calcolate dal codice.

#### Scenario: Porzioni calcolate
- **WHEN** il piano viene composto
- **THEN** per ogni alimento di ogni giorno la porzione in grammi e le relative kcal derivano dai valori per 100 g restituiti dagli strumenti, e la bozza riporta le kcal effettive di ogni pasto e di ogni giorno, calcolate dal codice

#### Scenario: Sette giorni
- **WHEN** il piano viene composto
- **THEN** la bozza contiene sette giorni, ognuno con i cinque pasti nell'ordine configurato

#### Scenario: Porzione limitata
- **WHEN** la quota di un pasto porterebbe un alimento oltre la porzione massima configurata (in grammi o in multipli della sua porzione standard)
- **THEN** la porzione si ferma al massimo e le kcal avanzate passano agli altri alimenti del pasto; se tutti sono al massimo, le kcal effettive del pasto risultano inferiori alla quota, senza errore

### Requirement: Allergeni esclusi da tutta la scheda
Con allergeni dichiarati, il piano SHALL NOT proporre in nessun giorno alimenti della tabella che li contengono, né prodotti del catalogo per cui `verifica_allergeni` restituisce `presente`, `tracce` o `non verificabile` per almeno uno di essi.

#### Scenario: Allergia al latte
- **WHEN** l'utente dichiara un'allergia al latte e chiede un piano
- **THEN** nessun alimento del piano ha `latte` tra gli allergeni e ogni prodotto del catalogo proposto ha esito `assente` per `latte` in `verifica_allergeni`

### Requirement: Redazione dalla bozza calcolata
Le tabelle del piano (giorni, pasti, alimenti, grammi e kcal) e quella delle frequenze settimanali SHALL essere scritte dal codice, in Markdown, a partire dalla bozza. Il modello MUST scrivere in italiano solo l'introduzione e i consigli generali, ricevendo un riepilogo senza i pasti, e MUST NOT aggiungere alimenti o quantità. La risposta completa MUST passare il controllo delle citazioni e quello dei valori del controllo finale, come le altre risposte dell'agente.

#### Scenario: Numeri verificati
- **WHEN** la risposta riporta le tabelle del piano con kcal e grammi
- **THEN** il controllo dei valori li trova tutti nella bozza o nei risultati degli strumenti del turno e non aggiunge note

#### Scenario: Valore inventato
- **WHEN** il modello scrive nell'introduzione una quantità che non c'è nella bozza
- **THEN** il controllo dei valori aggiunge in fondo la nota dei valori non verificati

#### Scenario: Tabelle dal codice
- **WHEN** il piano viene composto e il modello scrive solo un'introduzione
- **THEN** la risposta contiene l'introduzione del modello seguita dalle tabelle dei sette giorni scritte dal codice

### Requirement: Linee guida se disponibili
Se è disponibile lo strumento di ricerca nelle linee guida, il ramo SHALL fare ricerche fisse sulle frequenze di consumo dei gruppi presenti nella scheda e rendere citabili i passaggi restituiti. Se lo strumento non c'è, la scheda MUST dichiarare che le linee guida non sono state consultate.

#### Scenario: Ricerca assente
- **WHEN** la configurazione non comprende lo strumento di ricerca nelle linee guida
- **THEN** la scheda viene composta e contiene la frase che le linee guida non sono state consultate, senza citazioni

### Requirement: Avvertenza fissa
Ogni piano composto SHALL terminare con un'avvertenza aggiunta dal codice: il piano settimanale è indicativo per un adulto sano e per il mantenimento del peso, non sostituisce il parere di un medico o di un dietista, e le etichette dei prodotti vanno verificate.

#### Scenario: Avvertenza presente
- **WHEN** il piano viene composto
- **THEN** la risposta termina con l'avvertenza, anche se il modello non l'ha scritta

### Requirement: Cena con due fonti di cereali
La cena SHALL comprendere, oltre alle fonti proteiche assegnate dal calendario settimanale, verdura, frutta e olio, due alimenti del gruppo dei cereali diversi tra loro e, quando la tabella lo consente, da quelli già usati nella giornata, così che le kcal non coperte da una fonte proteica magra al massimo della porzione abbiano un altro alimento a cui andare.

#### Scenario: Pesce magro al massimo
- **WHEN** l'unica fonte proteica di una cena è un pesce magro che raggiunge la porzione massima
- **THEN** quella cena contiene due cereali diversi e le sue kcal effettive restano entro il 5% della quota del pasto

### Requirement: Alimenti da evitare fuori dai 14 allergeni UE
Gli alimenti dichiarati che non sono tra i 14 allergeni UE SHALL escludere dal piano gli alimenti della tabella che li nominano. Poiché sui prodotti del catalogo non si possono verificare, in quel caso il piano MUST NOT proporre prodotti del catalogo e MUST dirlo in un avviso.

#### Scenario: Allergia ai fagioli
- **WHEN** l'utente dichiara un'allergia ai fagioli e chiede un piano
- **THEN** nessun alimento della tabella con «fagioli» nel nome compare nel piano, nessun prodotto del catalogo viene proposto e gli avvisi spiegano che i prodotti confezionati non sono stati proposti perché non verificabili

### Requirement: Frequenze settimanali delle fonti proteiche
Il piano SHALL distribuire le fonti proteiche sui pranzi e le cene della settimana secondo le frequenze della Tabella 9.1 delle Linee guida CREA 2018, scritte in configurazione con la fonte. La colonna (1500, 2000 o 2500 kcal/die) MUST essere quella più vicina al fabbisogno calcolato. Un pasto principale MUST avere zero, una o due fonti proteiche, mai due dello stesso tipo, e il piano MUST riportare la tabella delle volte a settimana con la fonte.

#### Scenario: Conteggi uguali alle frequenze
- **WHEN** il fabbisogno è più vicino a 2000 kcal e non ci sono esclusioni
- **THEN** nei 14 pranzi e cene ogni tipo di fonte proteica compare tante volte quante indicate nella colonna 2000 della configurazione

#### Scenario: Colonna più vicina
- **WHEN** il fabbisogno calcolato è di 2700 kcal
- **THEN** il piano usa la colonna 2500 e la tabella delle frequenze lo indica

#### Scenario: Tipo escluso per allergia
- **WHEN** l'utente è allergico al pesce
- **THEN** pesce e pesce conservato non compaiono nel piano, le loro volte passano ad altri tipi senza superare per nessuno il valore più alto della Tabella 9.1, e quelle che non trovano posto sono dichiarate in un avviso

### Requirement: Rotazione degli alimenti nella settimana
Il codice SHALL far ruotare in modo deterministico gli alimenti e i prodotti scelti per lo stesso componente di un pasto nei sette giorni, preferendo un alimento non ancora usato nella stessa giornata. A parità di profilo e di dati il piano MUST essere identico.

#### Scenario: Giorni diversi
- **WHEN** un componente ha almeno due alternative ammesse
- **THEN** lo stesso pasto non propone lo stesso alimento per quel componente in due giorni consecutivi

#### Scenario: Stesso profilo, stesso piano
- **WHEN** si compone due volte il piano con lo stesso profilo e gli stessi dati
- **THEN** le due bozze sono identiche

### Requirement: Esclusioni visibili nel piano
Il piano SHALL iniziare, prima delle tabelle, con una riga scritta dal codice che elenca gli allergeni e gli alimenti esclusi ricavati dalla conversazione, oppure dice che non ne sono stati indicati, così che l'utente possa correggere un'estrazione sbagliata.

#### Scenario: Esclusioni elencate
- **WHEN** il profilo contiene l'allergia al latte e ai fagioli
- **THEN** la parte scritta dal codice contiene «Esclusi dal piano» con latte e fagioli

#### Scenario: Nessuna esclusione
- **WHEN** l'utente non ha dichiarato allergie né alimenti da evitare
- **THEN** la riga dice che non sono stati indicati allergeni o alimenti da evitare
