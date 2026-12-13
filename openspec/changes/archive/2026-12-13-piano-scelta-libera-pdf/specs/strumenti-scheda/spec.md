# Spec Delta

## MODIFIED Requirements

### Requirement: Calcolo del fabbisogno
`calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso, attivita, si_allena?, massa_grassa_percentuale?, massa_grassa_kg?, massa_magra_kg?)` SHALL restituire, con esito `ok`: BMI, dispendio a riposo (Mifflin-St Jeor, oppure Katch-McArdle quando c'è la composizione corporea), fabbisogno giornaliero (dispendio a riposo × livello di attività), grammi di proteine, grassi e carboidrati e le kcal di ogni pasto. Tutti i parametri MUST essere letti dalla configurazione, non scritti nel codice.

#### Scenario: Adulto sano
- **WHEN** si chiama con 75 kg, 178 cm, 30 anni, sesso `m`, attività `moderata`
- **THEN** l'esito è `ok`, il dispendio a riposo vale 10·75 + 6,25·178 − 5·30 + 5 = 1717,5 kcal e il fabbisogno è il dispendio a riposo moltiplicato per il coefficiente configurato per `moderata`

#### Scenario: Ripartizione coerente
- **WHEN** il calcolo ha esito `ok`
- **THEN** la somma delle kcal dei pasti è uguale al fabbisogno giornaliero, con la tolleranza dell'arrotondamento, e le kcal dei macronutrienti (4/4/9 kcal per grammo) sommano al fabbisogno

#### Scenario: Senza allenamento né composizione
- **WHEN** si chiama senza `si_allena` e senza dati sulla composizione
- **THEN** il risultato è quello di Mifflin-St Jeor, senza `composizione`

### Requirement: Esclusioni nel calcolo
`calcola_fabbisogno` SHALL restituire `escluso`, con il motivo e l'invito a rivolgersi a un medico o a un dietista e senza fabbisogno né ripartizione, quando età o BMI sono sotto i minimi configurati, oppure quando il peso è eccessivo secondo il criterio applicabile: senza composizione, il BMI massimo; con composizione dichiarata, solo la soglia di massa grassa per sesso; con composizione stimata, la soglia di massa grassa e il tetto di BMI configurato per la stima.

#### Scenario: Minorenne
- **WHEN** si chiama con età 16
- **THEN** l'esito è `escluso`, il messaggio rinvia al medico e il risultato non contiene il fabbisogno

#### Scenario: BMI fuori intervallo
- **WHEN** si chiama con 110 kg e 170 cm (BMI circa 38)
- **THEN** l'esito è `escluso` e il motivo nomina il BMI

#### Scenario: Massa grassa dichiarata oltre la soglia
- **WHEN** si chiama con sesso `f` e `massa_grassa_percentuale` = 35
- **THEN** l'esito è `escluso` e il motivo nomina la massa grassa

#### Scenario: BMI alto con massa magra dichiarata
- **WHEN** si chiama con 100 kg, 180 cm (BMI 30,9), sesso `m` e `massa_grassa_percentuale` = 14
- **THEN** l'esito è `ok`

#### Scenario: Tetto con la composizione stimata
- **WHEN** si chiama con 115 kg, 178 cm (BMI 36,3), sesso `m`, `si_allena` vero e nessun dato sulla composizione
- **THEN** l'esito è `escluso` e il motivo nomina il BMI e invita a indicare la massa grassa misurata o a rivolgersi a un professionista

### Requirement: Valori non validi
`calcola_fabbisogno` SHALL restituire esito `errore`, con un messaggio che nomina il campo, nei casi seguenti:
- un valore è fuori dall'intervallo plausibile configurato, per esempio un peso di 5 kg;
- `sesso` non è `m` o `f`;
- `attivita` non è uno dei livelli configurati: il messaggio elenca i valori ammessi;
- la percentuale di massa grassa, dichiarata o ricavata dai kg, è fuori dall'intervallo plausibile configurato;
- la massa grassa o la massa magra in kg supera il peso.

#### Scenario: Livello di attività sconosciuto
- **WHEN** si chiama con `attivita` = `estrema`
- **THEN** l'esito è `errore` e il messaggio elenca i livelli ammessi

#### Scenario: Peso non plausibile
- **WHEN** si chiama con `peso_kg` = 5
- **THEN** l'esito è `errore` e il messaggio nomina il peso

#### Scenario: Massa grassa non plausibile
- **WHEN** si chiama con `massa_grassa_percentuale` = 80
- **THEN** l'esito è `errore` e il messaggio nomina la massa grassa e l'intervallo ammesso

### Requirement: Tabella degli alimenti in configurazione
La tabella degli alimenti generici SHALL essere un file di dati versionato, separato dal codice, con almeno carni, pesce, uova, latticini, legumi, cereali (pasta, riso, pane), tuberi, verdura, frutta, frutta secca, dolci da colazione e condimenti. Ogni voce MUST indicare la fonte dei valori (Tabelle di composizione degli alimenti CREA) con l'URL della pagina. Una voce incompleta o incoerente MUST far fallire il caricamento della tabella, con un messaggio che la nomina.

#### Scenario: Tabella completa
- **WHEN** si legge la tabella
- **THEN** ogni voce ha tutti i campi (solo `frequenza_settimanale` può essere null, perché viene dalle Linee guida e non dalle Tabelle CREA) e le kcal per 100 g differiscono da 4·proteine + 4·carboidrati + 9·grassi al massimo della tolleranza configurata

#### Scenario: Voce incoerente
- **WHEN** una voce ha le kcal molto diverse da quelle ricavate dai macronutrienti
- **THEN** il caricamento della tabella fallisce con un messaggio che nomina l'alimento

#### Scenario: Frutta a guscio
- **WHEN** si chiama `cerca_alimento` con `gruppo` = `frutta secca` e `allergeni_da_escludere` = [`frutta a guscio`]
- **THEN** l'esito è `nessun_risultato` con un elenco vuoto esplicito

## ADDED Requirements

### Requirement: Composizione corporea nel calcolo
La massa grassa in percentuale SHALL derivare, nell'ordine, dalla percentuale dichiarata, dai kg di massa grassa o da peso e massa magra (origine `dichiarata`); senza questi dati, se `si_allena` è vero, dal default configurato per sesso (origine `stimata`). Con la composizione il dispendio a riposo MUST valere 370 + 21,6 × massa magra in kg (Katch-McArdle) e il risultato MUST contenere `composizione` (percentuale, massa magra, origine) e, se stimata, un avviso che invita a misurarla.

#### Scenario: Massa grassa dichiarata
- **WHEN** si chiama con 90 kg, 180 cm, 30 anni, sesso `m`, attività `attiva` e `massa_grassa_percentuale` = 15
- **THEN** l'esito è `ok`, la massa magra vale 76,5 kg, il dispendio a riposo vale 370 + 21,6·76,5 = 2022,4 kcal e `composizione` ha origine `dichiarata`

#### Scenario: Massa magra in kg
- **WHEN** si chiama con 80 kg e `massa_magra_kg` = 68
- **THEN** la percentuale di massa grassa vale 15 e il dispendio a riposo usa i 68 kg di massa magra

#### Scenario: Default per chi si allena
- **WHEN** si chiama con 95 kg, 176 cm, 30 anni, sesso `m`, `si_allena` vero e nessun dato sulla composizione
- **THEN** l'esito è `ok` (BMI 30,7), la massa grassa è quella di default configurata per gli uomini, `composizione` ha origine `stimata` e gli avvisi invitano a misurare la massa grassa
