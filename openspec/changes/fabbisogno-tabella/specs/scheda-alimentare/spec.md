## ADDED Requirements

### Requirement: Dati del profilo dalla conversazione
Il modello SHALL estrarre dall'intera cronologia, con output strutturato:
- età, sesso, peso, altezza;
- allenamenti a settimana (0 se l'utente dice di non allenarsi);
- se il lavoro è fisicamente impegnativo;
- obiettivo;
- alimenti da evitare, patologie, gravidanza o allattamento.

I dati di turni diversi MUST sommarsi. Per l'obiettivo vale l'ultimo dichiarato. La massa grassa non si estrae. L'agente resta senza stato.

#### Scenario: Dati in due turni
- **WHEN** l'utente scrive «Vorrei una scheda alimentare, ho 30 anni e sono maschio» e, al turno dopo, «75 kg, 178 cm, mi alleno 3 volte a settimana, voglio mantenere il peso»
- **THEN** al secondo turno il profilo contiene tutti i dati obbligatori e la scheda viene composta

#### Scenario: Allergia dichiarata in un turno precedente
- **WHEN** l'utente scrive «Sono allergico ai fagioli», riceve una risposta e in un turno successivo chiede il piano alimentare con tutti i dati
- **THEN** il profilo estratto contiene i fagioli tra gli alimenti da escludere e nessun alimento del piano li contiene

#### Scenario: Allenamenti e lavoro fisico
- **WHEN** l'utente scrive «mi alleno in palestra 4 volte a settimana e faccio il muratore»
- **THEN** il profilo contiene 4 allenamenti a settimana e il lavoro fisicamente impegnativo, e questi dati arrivano a `calcola_fabbisogno`

#### Scenario: Obiettivo cambiato
- **WHEN** dopo un piano di mantenimento l'utente scrive «e se volessi perdere peso?»
- **THEN** il profilo ha obiettivo `perdere_peso` e il nuovo piano usa la correzione di quell'obiettivo

### Requirement: Domanda dei dati mancanti
Se manca un dato obbligatorio (età, sesso, peso, altezza, allenamenti a settimana, obiettivo), il turno SHALL rispondere con un testo fisso del codice, che inizia con una frase riconoscibile ed elenca solo i dati mancanti. Il testo contiene anche:
- le quattro scelte, se manca l'obiettivo;
- la domanda sul lavoro fisico: dentro la voce dell'attività, o in una riga facoltativa se l'attività c'è;
- la riga sulle allergie.

In quel turno MUST NOT essere chiamato alcuno strumento.

#### Scenario: Solo la richiesta
- **WHEN** l'utente scrive «Mi prepari una scheda alimentare?»
- **THEN** la risposta inizia con la frase fissa, elenca età, sesso, peso, altezza, attività fisica (allenamenti a settimana e lavoro fisico) e obiettivo, e nessuno strumento viene chiamato

#### Scenario: Manca solo l'obiettivo
- **WHEN** l'utente scrive «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 95 kg, sono alto 176 cm e mi alleno in palestra 4 volte a settimana»
- **THEN** la risposta inizia con la frase fissa, elenca solo l'obiettivo con le quattro scelte (mantenere il peso, perdere peso, ricomposizione corporea, aumentare la massa muscolare), contiene la riga facoltativa sul lavoro fisicamente impegnativo e nessuno strumento viene chiamato

#### Scenario: Niente massa grassa
- **WHEN** l'utente chiede un piano senza dare i dati
- **THEN** il testo fisso non chiede la massa grassa

### Requirement: Fabbisogno e obiettivo nel piano
La riga del fabbisogno scritta dal codice SHALL riportare le kcal al giorno, l'obiettivo e il livello di attività. Gli avvisi del calcolo (fascia più vicina, valore minimo, invito al medico, consiglio per la massa) MUST comparire tra gli avvisi del piano. La fonte del fabbisogno MUST essere la tabella di riferimento.

#### Scenario: Piano per perdere peso
- **WHEN** l'utente (uomo, 30 anni, 95 kg, 176 cm, 4 allenamenti a settimana) chiede un piano per perdere peso
- **THEN** il piano riporta 2188 kcal al giorno, l'obiettivo «perdere peso», il livello «moderatamente attivo», e tra gli avvisi l'invito a sentire un medico (BMI 30,7)

## MODIFIED Requirements

### Requirement: Rinvio al medico nei casi esclusi
La scheda SHALL NOT essere composta, e la risposta MUST essere un testo fisso che rinvia a un medico o a un dietista indicando il motivo, nei casi seguenti:
- l'utente dichiara una patologia o una condizione clinica;
- l'utente dichiara gravidanza o allattamento;
- `calcola_fabbisogno` restituisce `escluso`, per età, BMI, peso e altezza fuori dalla tabella o per un obiettivo non adatto.

#### Scenario: Patologia dichiarata
- **WHEN** l'utente chiede una scheda e scrive di avere l'ipertensione
- **THEN** la risposta rinvia al medico e nessuno strumento di composizione dei pasti viene chiamato

#### Scenario: Escluso dal calcolo
- **WHEN** l'utente dichiara 16 anni
- **THEN** `calcola_fabbisogno` restituisce `escluso` e la risposta rinvia al medico senza scheda

#### Scenario: Obiettivo non adatto
- **WHEN** l'utente dichiara di non allenarsi e chiede un piano per aumentare la massa muscolare
- **THEN** la risposta rinvia senza scheda e spiega che l'aumento della massa muscolare richiede un allenamento regolare

### Requirement: Avvertenza fissa
Ogni piano composto SHALL terminare con un'avvertenza aggiunta dal codice. L'avvertenza dice che:
- il piano è indicativo, per un adulto sano, e il fabbisogno viene dalla tabella di riferimento;
- non sostituisce il parere di un medico o di un dietista;
- le etichette dei prodotti vanno verificate.

#### Scenario: Avvertenza presente
- **WHEN** il piano viene composto
- **THEN** la risposta termina con l'avvertenza, anche se il modello non l'ha scritta, e l'avvertenza non parla del solo mantenimento del peso

## REMOVED Requirements

### Requirement: Dati personali dalla conversazione
**Reason**: Il campo `attivita` a tre livelli e la composizione corporea sono sostituiti da allenamenti a settimana, lavoro fisico e obiettivo (decisione del 15/12/2026).
**Migration**: Si veda «Dati del profilo dalla conversazione».

### Requirement: Richiesta dei dati mancanti
**Reason**: Cambiano i dati obbligatori (si aggiungono allenamenti a settimana e obiettivo) e sparisce l'invito sulla massa grassa.
**Migration**: Si veda «Domanda dei dati mancanti». La frase iniziale fissa resta la stessa, così il seguito deterministico del router continua a funzionare.

### Requirement: Composizione corporea nel piano
**Reason**: La massa grassa non entra più nel calcolo (decisione del 15/12/2026): il fabbisogno segue la tabella di riferimento. È messa da parte come estensione futura.
**Migration**: Il piano non riporta più la massa grassa né l'avviso sulla misurazione. Al loro posto riporta obiettivo e livello di attività (requisito «Fabbisogno e obiettivo nel piano»).
