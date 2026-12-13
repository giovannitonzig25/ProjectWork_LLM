# scheda-alimentare Specification

## Purpose

Preparare, nella stessa conversazione dell'assistente, una bozza di piano alimentare (fabbisogno, pasti e frequenze settimanali delle fonti proteiche) per un adulto sano, a partire dai dati che l'utente dichiara, con tutti i numeri calcolati dal codice e il rinvio al medico nei casi esclusi.

## Requirements

### Requirement: Procedura fissa del ramo scheda
Un turno classificato `scheda` SHALL seguire una procedura fissa nel codice: estrazione dei dati, controlli, calcolo, composizione del piano, redazione, controllo finale e, se il piano è stato composto, generazione del PDF. Il modello MUST NOT scegliere gli strumenti in questo ramo. Il numero di chiamate agli strumenti MUST avere un massimo configurato: superato il massimo, la composizione si ferma e il piano lo dichiara.

#### Scenario: Strumenti chiamati dal codice
- **WHEN** l'utente chiede una scheda e fornisce tutti i dati
- **THEN** il codice chiama gli strumenti del turno in ordine fisso, a partire da `calcola_fabbisogno`, e gli strumenti compaiono in `strumenti` del risultato

#### Scenario: Limite di chiamate
- **WHEN** la composizione richiederebbe più chiamate del massimo configurato
- **THEN** le chiamate si fermano al massimo e la scheda indica che è incompleta, senza errore

### Requirement: Dati personali dalla conversazione
Il modello SHALL estrarre dall'intera cronologia, con output strutturato: età, sesso, peso, altezza, attività, alimenti da evitare, patologie o condizioni, gravidanza o allattamento, se l'utente si allena regolarmente e, se la indica, la composizione corporea (massa grassa in % o in kg, oppure massa magra in kg). Dati forniti in turni diversi MUST sommarsi, anche quando l'allergia è dichiarata prima della richiesta del piano. L'agente resta senza stato.

#### Scenario: Dati in due turni
- **WHEN** l'utente scrive «Vorrei una scheda alimentare, ho 30 anni e sono maschio» e, al turno dopo, «75 kg, 178 cm, attività moderata»
- **THEN** al secondo turno il profilo contiene tutti e cinque i dati e la scheda viene composta

#### Scenario: Allergia dichiarata in un turno precedente
- **WHEN** l'utente scrive «Sono allergico ai fagioli», riceve una risposta e in un turno successivo chiede il piano alimentare con tutti i dati
- **THEN** il profilo estratto contiene i fagioli tra gli alimenti da escludere e nessun alimento del piano li contiene

#### Scenario: Allenamento e massa grassa
- **WHEN** l'utente scrive «mi alleno in palestra e ho circa il 14% di massa grassa»
- **THEN** il profilo indica che l'utente si allena e contiene 14 come percentuale di massa grassa, e questi dati arrivano a `calcola_fabbisogno`

### Requirement: Richiesta dei dati mancanti
Se manca uno dei dati obbligatori (età, sesso, peso, altezza, attività), il turno SHALL rispondere con un testo fisso, generato dal codice, che inizia con una frase riconoscibile. Il testo elenca solo i dati mancanti e i livelli di attività ammessi. Aggiunge una riga facoltativa che invita chi si allena a indicare la massa grassa, se la conosce. In quel turno MUST NOT essere chiamato alcuno strumento.

#### Scenario: Solo la richiesta
- **WHEN** l'utente scrive «Mi prepari una scheda alimentare?»
- **THEN** la risposta inizia con la frase fissa ed elenca età, sesso, peso, altezza e attività, e nessuno strumento viene chiamato

#### Scenario: Invito facoltativo sulla massa grassa
- **WHEN** l'utente chiede un piano senza dare i dati
- **THEN** il testo fisso contiene anche l'invito facoltativo a indicare la massa grassa per chi si allena, e non la elenca tra i dati obbligatori

### Requirement: Rinvio al medico nei casi esclusi
La scheda SHALL NOT essere composta, e la risposta MUST essere un testo fisso che rinvia a un medico o a un dietista indicando il motivo, nei casi seguenti:
- l'utente dichiara una patologia o una condizione clinica;
- l'utente dichiara gravidanza o allattamento;
- `calcola_fabbisogno` restituisce `escluso`, per età, BMI o massa grassa.

#### Scenario: Patologia dichiarata
- **WHEN** l'utente chiede una scheda e scrive di avere l'ipertensione
- **THEN** la risposta rinvia al medico e nessuno strumento di composizione dei pasti viene chiamato

#### Scenario: Escluso dal calcolo
- **WHEN** l'utente dichiara 16 anni
- **THEN** `calcola_fabbisogno` restituisce `escluso` e la risposta rinvia al medico senza scheda

### Requirement: Allergeni esclusi da tutta la scheda
Con allergeni dichiarati, il piano SHALL NOT proporre, in nessuna alternativa e in nessun elenco «a scelta tra», alimenti della tabella che li contengono. Allo stesso modo MUST NOT proporre prodotti del catalogo per cui `verifica_allergeni` restituisce `presente`, `tracce` o `non verificabile` per almeno uno degli allergeni dichiarati.

#### Scenario: Allergia al latte
- **WHEN** l'utente dichiara un'allergia al latte e chiede un piano
- **THEN** nessun alimento del piano ha `latte` tra gli allergeni e ogni prodotto del catalogo proposto ha esito `assente` per `latte` in `verifica_allergeni`

### Requirement: Redazione dalla bozza calcolata
Tutta la parte del piano con alimenti e numeri (pasti, alternative, grammi, kcal, settimana tipo, consigli, esclusi) SHALL essere scritta dal codice in Markdown a partire dalla bozza. Il modello MUST scrivere solo una breve introduzione in italiano, in paragrafi semplici, da un riepilogo senza i pasti, e MUST NOT aggiungere alimenti o quantità. La risposta completa MUST passare il controllo delle citazioni e quello dei valori, come le altre risposte.

#### Scenario: Numeri verificati
- **WHEN** la risposta riporta il piano con kcal e grammi
- **THEN** il controllo dei valori li trova tutti nella bozza o nei risultati degli strumenti del turno e non aggiunge note

#### Scenario: Valore inventato
- **WHEN** il modello scrive nell'introduzione una quantità che non c'è nella bozza
- **THEN** il controllo dei valori aggiunge in fondo la nota dei valori non verificati

#### Scenario: Tabelle dal codice
- **WHEN** il piano viene composto e il modello scrive solo un'introduzione
- **THEN** la risposta contiene l'introduzione del modello seguita dal piano scritto dal codice (consigli, pasti con le alternative, settimana tipo)

### Requirement: Linee guida se disponibili
Se è disponibile lo strumento di ricerca nelle linee guida, il ramo SHALL fare ricerche fisse sulle frequenze di consumo dei gruppi presenti nella scheda e rendere citabili i passaggi restituiti. Se lo strumento non c'è, la scheda MUST dichiarare che le linee guida non sono state consultate.

#### Scenario: Ricerca assente
- **WHEN** la configurazione non comprende lo strumento di ricerca nelle linee guida
- **THEN** la scheda viene composta e contiene la frase che le linee guida non sono state consultate, senza citazioni

### Requirement: Avvertenza fissa
Ogni piano composto SHALL terminare con un'avvertenza aggiunta dal codice. L'avvertenza dice che:
- il piano è indicativo, per un adulto sano e per il mantenimento del peso;
- non sostituisce il parere di un medico o di un dietista;
- le etichette dei prodotti vanno verificate.

#### Scenario: Avvertenza presente
- **WHEN** il piano viene composto
- **THEN** la risposta termina con l'avvertenza, anche se il modello non l'ha scritta

### Requirement: Alimenti da evitare fuori dai 14 allergeni UE
Gli alimenti dichiarati che non sono tra i 14 allergeni UE SHALL escludere dal piano gli alimenti della tabella che li nominano. Poiché sui prodotti del catalogo non si possono verificare, in quel caso il piano MUST NOT proporre prodotti del catalogo e MUST dirlo in un avviso.

#### Scenario: Allergia ai fagioli
- **WHEN** l'utente dichiara un'allergia ai fagioli e chiede un piano
- **THEN** nessun alimento della tabella con «fagioli» nel nome compare nel piano, nessun prodotto del catalogo viene proposto e gli avvisi spiegano che i prodotti confezionati non sono stati proposti perché non verificabili

### Requirement: Frequenze settimanali delle fonti proteiche
Il piano SHALL indicare le volte a settimana di ogni fonte proteica secondo la Tabella 9.1 delle Linee guida CREA 2018 (in configurazione, con la fonte), con la colonna (1500, 2000 o 2500 kcal/die) più vicina al fabbisogno. Le volte MUST comparire accanto alle fonti proteiche del pasto principale e nella settimana tipo, che assegna una fonte ai 14 pranzi e cene; per le uova vale la regola dei due per pasto.

#### Scenario: Conteggi uguali alle frequenze
- **WHEN** il fabbisogno è più vicino a 2000 kcal e non ci sono esclusioni
- **THEN** nella settimana tipo ogni tipo di fonte proteica diverso dalle uova compare in tanti pasti quante sono le volte della colonna 2000 della configurazione, e le uova (3 volte) compaiono in 2 pasti da 2 uova

#### Scenario: Colonna più vicina
- **WHEN** il fabbisogno calcolato è di 2700 kcal
- **THEN** il piano usa la colonna 2500 e lo indica accanto alla settimana tipo

#### Scenario: Tipo escluso per allergia
- **WHEN** l'utente è allergico al pesce
- **THEN** pesce e pesce conservato non compaiono nel piano, le loro volte passano ad altri tipi senza superare per nessuno il valore più alto della Tabella 9.1, e quelle che non trovano posto sono dichiarate in un avviso

### Requirement: Esclusioni visibili nel piano
Il piano SHALL iniziare, prima dei consigli e dei pasti, con una riga scritta dal codice che elenca gli allergeni e gli alimenti esclusi ricavati dalla conversazione, oppure dice che non ne sono stati indicati. Così l'utente può correggere un'estrazione sbagliata.

#### Scenario: Esclusioni elencate
- **WHEN** il profilo contiene l'allergia al latte e ai fagioli
- **THEN** la parte scritta dal codice contiene «Esclusi dal piano» con latte e fagioli

#### Scenario: Nessuna esclusione
- **WHEN** l'utente non ha dichiarato allergie né alimenti da evitare
- **THEN** la riga dice che non sono stati indicati allergeni o alimenti da evitare

### Requirement: Piano a scelta libera
Il codice SHALL comporre, dalle kcal dei pasti di `calcola_fabbisogno`, un piano a scelta libera e non un menù giorno per giorno: colazione con fino a sei alternative numerate, spuntino e merenda con opzioni «a scelta tra», pasto principale valido per pranzo e cena, settimana tipo e consigli generali. Le porzioni MUST essere calcolate dal codice dai valori per 100 g degli strumenti e, a parità di profilo e di dati, il piano MUST essere identico.

#### Scenario: Struttura del piano
- **WHEN** il piano viene composto per un adulto sano senza esclusioni
- **THEN** la bozza contiene almeno tre alternative di colazione, almeno tre opzioni per lo spuntino e per la merenda, il pasto principale, la settimana tipo e i consigli

#### Scenario: Stesso profilo, stesso piano
- **WHEN** si compone due volte il piano con lo stesso profilo e gli stessi dati
- **THEN** le due bozze sono identiche

### Requirement: Alternative equivalenti
Ogni alternativa di colazione e ogni opzione di spuntino e merenda SHALL avere kcal, calcolate dal codice, entro il 15% della quota del pasto. Se le esclusioni lasciano meno di tre alternative di colazione, il piano MUST dirlo in un avviso.

#### Scenario: Alternative equivalenti
- **WHEN** il piano viene composto
- **THEN** le kcal di ogni alternativa di colazione e di ogni opzione di spuntino e merenda restano entro il 15% della quota del pasto

### Requirement: Pasto principale interscambiabile
Pranzo e cena SHALL avere un'unica quota, la media delle loro quote, così da essere interscambiabili. Il pasto principale contiene: verdure libere; carboidrati a scelta con grammi di pari kcal; fonti proteiche a scelta, con la porzione standard CREA per le porzioni per pasto configurate e le volte a settimana; il condimento. Le kcal dei carboidrati MUST essere la quota meno la media settimanale delle kcal proteiche, il condimento e la porzione di verdura considerata.

#### Scenario: Carboidrati equivalenti
- **WHEN** il pasto principale propone pasta, riso e patate
- **THEN** i grammi di ciascuno, arrotondati a 5 g, corrispondono alle stesse kcal entro l'arrotondamento

### Requirement: Due uova per pasto
Le uova SHALL essere servite a 2 per pasto (100 g), in tanti pasti quanti la metà delle porzioni della Tabella 9.1 arrotondata per eccesso, senza superare le 4 uova a settimana indicate dalle Linee guida (p. 75).

#### Scenario: Due uova per pasto
- **WHEN** le uova sono tra le fonti proteiche ammesse
- **THEN** il pasto principale le propone come 2 uova (100 g) e le volte a settimana sono contate a pasti

### Requirement: Consigli generali con la fonte
Il piano SHALL contenere consigli generali dalla configurazione: alcuni trascritti dai riquadri «Come comportarsi» delle Linee guida CREA 2018, con la pagina in testo semplice («Linee guida CREA 2018, p. N») e non tra parentesi quadre; poi le regole del piano (pesi a crudo e senza scarti, pranzo e cena interscambiabili, dimezzare le dosi con due carboidrati o due fonti proteiche nello stesso pasto). I consigli MUST NOT contenere grammi o kcal.

#### Scenario: Consigli con la pagina
- **WHEN** il piano viene composto
- **THEN** la sezione dei consigli contiene almeno un consiglio con «Linee guida CREA 2018, p.», la regola sui pesi a crudo e quella sul dimezzare le dosi, e il controllo delle citazioni non segnala citazioni sconosciute

### Requirement: Una quantità per riga
Nel piano scritto dal codice ogni riga con una quantità SHALL contenere una sola quantità, scritta prima del nome dell'alimento. Le intestazioni («Carboidrati, uno a scelta tra», «Proteine») MUST stare su righe senza quantità. Così il controllo dei valori non abbina un grammo a un nutriente nominato nella stessa riga.

#### Scenario: Profili tipo senza valori sconosciuti
- **WHEN** si compone il piano per profili con fabbisogno vicino a 1500, 2000 e 2500 kcal, con un'allergia e con un alimento da evitare fuori dai 14 allergeni UE
- **THEN** il controllo dei valori, applicato al Markdown scritto dal codice con i riferimenti della bozza, non trova quantità sconosciute

### Requirement: Composizione corporea nel piano
Quando `calcola_fabbisogno` restituisce la composizione corporea, il piano SHALL riportare accanto al fabbisogno la percentuale di massa grassa e se è dichiarata o stimata. Se è stimata, il piano MUST contenere l'avviso che invita a misurarla (bioimpedenza o plicometria) per un calcolo più preciso.

#### Scenario: Composizione stimata
- **WHEN** l'utente dice di allenarsi in palestra, pesa 95 kg, è alto 176 cm e non indica la massa grassa
- **THEN** il piano viene composto, riporta la massa grassa stimata e contiene l'avviso sulla misurazione
