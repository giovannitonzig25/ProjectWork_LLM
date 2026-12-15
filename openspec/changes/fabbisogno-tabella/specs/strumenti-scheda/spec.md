## ADDED Requirements

### Requirement: Fabbisogno dalla tabella di riferimento
`calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso, allenamenti_settimana, obiettivo, lavoro_fisico?)` SHALL calcolare il fabbisogno con la tabella di riferimento, in quest'ordine:
1. valore centrale della cella per sesso, peso e altezza, più la correzione per età;
2. correzione percentuale per lo stile di vita;
3. correzione percentuale per l'obiettivo.

Il risultato si arrotonda all'intero, con la metà per eccesso. Ogni intervallo vale il suo centro. I valori MUST stare in configurazione.

#### Scenario: Uomo che si allena 4 volte, mantenimento
- **WHEN** si chiama con 95 kg, 176 cm, 30 anni, sesso `m`, 4 allenamenti a settimana, obiettivo `mantenimento`
- **THEN** l'esito è `ok`, la cella è 86–95 kg × 171–180 cm (2400–2600 kcal), il valore base è 2500, il livello è «moderatamente attivo» con correzione 0% e il fabbisogno è 2700 kcal

#### Scenario: Correzione per l'obiettivo
- **WHEN** si chiama con gli stessi dati e obiettivo `perdere_peso`
- **THEN** il fabbisogno è 2500 × (1 − 0,125) = 2188 kcal

#### Scenario: Correzione per età
- **WHEN** si chiama con 80 kg, 175 cm, 55 anni, sesso `m`, 3 allenamenti a settimana, obiettivo `mantenimento`
- **THEN** il valore base è 2325 (cella 2250–2400), la correzione per età vale −175 e il fabbisogno è 2150 kcal

#### Scenario: Donna sedentaria
- **WHEN** si chiama con 62 kg, 165 cm, 45 anni, sesso `f`, 0 allenamenti a settimana, obiettivo `mantenimento`
- **THEN** il valore base è 1775 (cella 1700–1850), il livello è «sedentario» con correzione −17,5% e il fabbisogno è 1464 kcal

### Requirement: Risultato del calcolo
Con esito `ok`, il risultato di `calcola_fabbisogno` SHALL contenere:
- il BMI;
- la cella usata, il suo intervallo e il valore base;
- la correzione per età, il livello di attività e l'obiettivo, ciascuno con la sua correzione;
- il fabbisogno;
- i grammi di proteine, grassi e carboidrati;
- le kcal di ogni pasto;
- gli avvisi;
- la fonte.

Le kcal dei pasti MUST sommare al fabbisogno.

#### Scenario: Ripartizione coerente
- **WHEN** il calcolo ha esito `ok`
- **THEN** la somma delle kcal dei pasti è uguale al fabbisogno giornaliero, con la tolleranza dell'arrotondamento, e le kcal dei macronutrienti (4/4/9 kcal per grammo) sommano al fabbisogno

#### Scenario: Dati del calcolo verificabili
- **WHEN** il calcolo ha esito `ok`
- **THEN** il risultato riporta cella, intervallo, valore base, correzioni, livello di attività, obiettivo e fonte della tabella

### Requirement: Esclusioni per età, BMI e tabella
`calcola_fabbisogno` SHALL restituire `escluso` nei casi seguenti, con il motivo e l'invito a rivolgersi a un medico o a un dietista, e senza fabbisogno né ripartizione:
- età sotto il minimo configurato;
- BMI sotto 17 oppure da 35 in su (soglie configurate);
- cella della tabella senza valore («—»).

#### Scenario: Minorenne
- **WHEN** si chiama con età 16
- **THEN** l'esito è `escluso`, il messaggio rinvia al medico e il risultato non contiene il fabbisogno

#### Scenario: BMI estremo
- **WHEN** si chiama con 110 kg e 170 cm (BMI circa 38)
- **THEN** l'esito è `escluso` e il motivo nomina il BMI

#### Scenario: BMI 30,7 non escluso
- **WHEN** si chiama con 95 kg, 176 cm (BMI 30,7), 4 allenamenti a settimana e obiettivo `mantenimento`
- **THEN** l'esito è `ok`

#### Scenario: Cella senza valore
- **WHEN** si chiama con sesso `m`, 64 kg e 192 cm
- **THEN** l'esito è `escluso` e il motivo dice che peso e altezza sono fuori dalla tabella di riferimento

### Requirement: Esclusioni per obiettivo non adatto
`calcola_fabbisogno` SHALL restituire `escluso` nei casi seguenti, con un motivo che nomina l'obiettivo e invita a sceglierne un altro o a rivolgersi a un dietista:
- obiettivo `perdere_peso` con BMI sotto 18,5;
- obiettivo `massa` o `ricomposizione` con 0 allenamenti a settimana;
- obiettivo `massa` con BMI da 30 in su.

#### Scenario: Sottopeso che vuole perdere peso
- **WHEN** si chiama con 52 kg, 170 cm (BMI 18,0), sesso `f` e obiettivo `perdere_peso`
- **THEN** l'esito è `escluso` e il motivo nomina l'obiettivo e il BMI

#### Scenario: Massa senza allenamento
- **WHEN** si chiama con 0 allenamenti a settimana e obiettivo `massa`
- **THEN** l'esito è `escluso` e il motivo dice che l'aumento della massa muscolare richiede un allenamento regolare

#### Scenario: Massa con BMI da obesità
- **WHEN** si chiama con 100 kg, 178 cm (BMI 31,6), 4 allenamenti a settimana e obiettivo `massa`
- **THEN** l'esito è `escluso` e il motivo nomina il BMI e l'obiettivo

### Requirement: Valori del profilo non validi
`calcola_fabbisogno` SHALL restituire esito `errore`, con un messaggio che nomina il campo, nei casi seguenti:
- peso, altezza o età fuori dall'intervallo plausibile configurato;
- `sesso` diverso da `m` o `f`;
- `allenamenti_settimana` non intero oppure fuori da 0–massimo configurato;
- `obiettivo` non tra quelli configurati: il messaggio elenca i valori ammessi.

#### Scenario: Obiettivo sconosciuto
- **WHEN** si chiama con `obiettivo` = `dimagrimento_rapido`
- **THEN** l'esito è `errore` e il messaggio elenca gli obiettivi ammessi

#### Scenario: Peso non plausibile
- **WHEN** si chiama con `peso_kg` = 5
- **THEN** l'esito è `errore` e il messaggio nomina il peso

#### Scenario: Allenamenti non validi
- **WHEN** si chiama con `allenamenti_settimana` = -1
- **THEN** l'esito è `errore` e il messaggio nomina gli allenamenti a settimana

### Requirement: Macronutrienti per obiettivo
`calcola_fabbisogno` SHALL ripartire i macronutrienti con i valori centrali della tabella per l'obiettivo, letti dalla configurazione:
- mantenimento: proteine 22,5% dell'energia, grassi 27,5%;
- perdere peso: proteine 2,0 g/kg, grassi 20%;
- ricomposizione: proteine 2,0 g/kg, grassi 25%;
- massa: proteine 1,8 g/kg, grassi 25%.

I carboidrati vanno per differenza. Le proteine MUST NOT scendere sotto il minimo configurato in g/kg.

#### Scenario: Mantenimento
- **WHEN** si chiama con obiettivo `mantenimento`
- **THEN** le proteine valgono il 22,5% del fabbisogno diviso 4, arrotondato al grammo, e i grassi il 27,5% del fabbisogno diviso 9

#### Scenario: Perdere peso
- **WHEN** si chiama con 95 kg, 176 cm, 30 anni, sesso `m`, 4 allenamenti a settimana e obiettivo `perdere_peso`
- **THEN** le proteine valgono 190 g (2,0 × 95) e i grassi il 20% di 2188 kcal diviso 9

#### Scenario: Massa
- **WHEN** si chiama con 75 kg e obiettivo `massa`
- **THEN** le proteine valgono 135 g (1,8 × 75)

### Requirement: Livello di attività deciso dal codice
Il livello di attività SHALL essere calcolato dal codice da `allenamenti_settimana` e `lavoro_fisico`, con le soglie in configurazione. Se `lavoro_fisico` manca, vale falso.
- **Senza lavoro fisico**: 0 sedentario (−17,5%), 1–2 leggermente attivo (−7,5%), 3–4 moderatamente attivo (0%), 5–6 molto attivo (+17,5%), 7 o più estremamente attivo (+27,5%).
- **Con lavoro fisico**: 0–2 moderatamente, 3–4 molto, 5 o più estremamente attivo.

#### Scenario: Senza lavoro fisico
- **WHEN** si chiama con 1 allenamento a settimana e senza `lavoro_fisico`
- **THEN** il livello è «leggermente attivo» con correzione −7,5%

#### Scenario: Con lavoro fisico
- **WHEN** si chiama con 3 allenamenti a settimana e `lavoro_fisico` vero
- **THEN** il livello è «molto attivo» con correzione +17,5%

### Requirement: Obiettivi del piano
`obiettivo` SHALL essere uno tra questi, con le correzioni lette dalla configurazione:
- `mantenimento` (0%);
- `perdere_peso` (−12,5%, riga «Dimagrimento / Definizione»);
- `ricomposizione` (−2,5%);
- `massa` (+12,5%).

Il dimagrimento rapido e l'aumento di peso rapido MUST NOT essere offerti.

#### Scenario: Ricomposizione
- **WHEN** si chiama con 95 kg, 176 cm, 30 anni, sesso `m`, 4 allenamenti a settimana e obiettivo `ricomposizione`
- **THEN** il fabbisogno è 2500 × (1 − 0,025) = 2438 kcal

#### Scenario: Massa
- **WHEN** si chiama con 75 kg, 178 cm, 30 anni, sesso `m`, 3 allenamenti a settimana e obiettivo `massa`
- **THEN** il valore base è 2175 (cella 2100–2250) e il fabbisogno è 2175 × (1 + 0,125) = 2447 kcal

### Requirement: Fuori tabella e righe aperte
Con peso o altezza sotto la prima fascia della tabella, `calcola_fabbisogno` SHALL usare la fascia più vicina e aggiungere un avviso che lo dice. Le righe e le colonne aperte («oltre 95 kg», «oltre 190 cm»…) danno un valore minimo («2.800+»): il calcolo MUST usare quel valore e aggiungere un avviso che si tratta di un minimo.

#### Scenario: Uomo sotto la prima fascia di altezza
- **WHEN** si chiama con sesso `m`, 58 kg, 158 cm (BMI 23,2)
- **THEN** l'esito è `ok`, la cella usata è quella della colonna 160–170 cm e gli avvisi dicono che l'altezza è sotto la tabella ed è stata usata la fascia più vicina

#### Scenario: Riga aperta
- **WHEN** si chiama con sesso `m`, 100 kg, 185 cm (BMI 29,2)
- **THEN** il valore base è 2750 (cella «2.750+») e gli avvisi dicono che la tabella indica un valore minimo

### Requirement: Invito al medico fuori dal normopeso
Quando il piano è calcolato con un BMI fuori da 18,5–25, gli avvisi del risultato SHALL contenere l'invito a sentire un medico. Con obiettivo `massa` e BMI tra 25 e 30, gli avvisi MUST contenere anche il consiglio di valutare prima una fase di perdita di peso.

#### Scenario: Sovrappeso in mantenimento
- **WHEN** si chiama con 95 kg, 176 cm (BMI 30,7), 4 allenamenti a settimana e obiettivo `mantenimento`
- **THEN** l'esito è `ok` e un avviso invita a sentire un medico

#### Scenario: Normopeso
- **WHEN** si chiama con 75 kg, 178 cm (BMI 23,7)
- **THEN** nessun avviso invita a sentire un medico

## REMOVED Requirements

### Requirement: Calcolo del fabbisogno
**Reason**: Il fabbisogno non usa più Mifflin-St Jeor, Katch-McArdle e i LAF LARN: segue la tabella di riferimento (decisione di Alberto, 15/12/2026), perché per chi si allena dava valori troppo alti (3315 kcal contro 2600–2800 della tabella).
**Migration**: Si vedano «Fabbisogno dalla tabella di riferimento» e «Risultato del calcolo». Il parametro `attivita` diventa `allenamenti_settimana` più `lavoro_fisico`, e si aggiunge `obiettivo`.

### Requirement: Esclusioni nel calcolo
**Reason**: Le esclusioni per massa grassa spariscono con la composizione corporea, e il BMI massimo passa da 30 a 35 con l'invito al medico tra 25 e 35 (matrice di D29).
**Migration**: Si vedano «Esclusioni per età, BMI e tabella», «Esclusioni per obiettivo non adatto» e «Invito al medico fuori dal normopeso».

### Requirement: Valori non validi
**Reason**: I campi `attivita` e massa grassa non esistono più.
**Migration**: Si veda «Valori del profilo non validi», che controlla `allenamenti_settimana` e `obiettivo`.

### Requirement: Proteine come quota dell'energia
**Reason**: La ripartizione dipende ora dall'obiettivo, secondo la tabella di riferimento: non è più 15% di proteine e 30% di grassi per tutti.
**Migration**: Si veda «Macronutrienti per obiettivo». Il minimo LARN in g/kg resta.

### Requirement: Composizione corporea nel calcolo
**Reason**: Per decisione di Alberto (15/12/2026) il fabbisogno segue la tabella di riferimento, che non usa la massa grassa. La massa grassa è messa da parte come possibile estensione: un piano più specifico nelle quantità e nell'obiettivo.
**Migration**: I parametri `si_allena`, `massa_grassa_percentuale`, `massa_grassa_kg` e `massa_magra_kg` spariscono da `calcola_fabbisogno`. Chi si allena lo dice con `allenamenti_settimana`.
