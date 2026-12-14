# strumenti-scheda Specification

## Purpose

Esporre, tramite un server MCP dedicato, i calcoli deterministici e la tabella degli alimenti generici che servono a comporre la scheda alimentare, così che nessun numero della scheda venga calcolato dal modello.

## Requirements

### Requirement: Server MCP della scheda
Un server MCP `scheda`, con trasporto stdio e avviato nel container dell'agente, SHALL esporre gli strumenti `calcola_fabbisogno` e `cerca_alimento`. Ogni risultato MUST essere un oggetto JSON con `esito` (`ok`, `nessun_risultato`, `escluso` o `errore`) e `messaggio` in italiano. Ogni chiamata MUST produrre una riga di log con nome, argomenti, esito e durata.

#### Scenario: Strumenti esposti
- **WHEN** un client MCP si collega al server `scheda`
- **THEN** riceve `calcola_fabbisogno` e `cerca_alimento`, con descrizione e parametri tipizzati

#### Scenario: Log della chiamata
- **WHEN** si chiama `cerca_alimento` con `gruppo` = `legumi`
- **THEN** il log contiene una riga con il nome dello strumento, gli argomenti, l'esito e la durata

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

### Requirement: Ricerca nella tabella degli alimenti
`cerca_alimento(nome?, gruppo?, allergeni_da_escludere?)` SHALL restituire gli alimenti della tabella che corrispondono al nome (senza distinzione tra maiuscole, minuscole e accenti) o al gruppo. Per ciascuno MUST restituire: nome, gruppo, valori per 100 g (energia, proteine, carboidrati, grassi, fibre), porzione standard, frequenza settimanale, allergeni e fonte.

#### Scenario: Ricerca per gruppo
- **WHEN** si chiama con `gruppo` = `legumi`
- **THEN** l'esito è `ok` e ogni alimento restituito ha gruppo `legumi`, valori per 100 g e fonte

#### Scenario: Nessuna corrispondenza
- **WHEN** si chiama con `nome` = `caviale`
- **THEN** l'esito è `nessun_risultato` con un elenco vuoto esplicito

#### Scenario: Parametri mancanti o gruppo sconosciuto
- **WHEN** si chiama senza `nome` né `gruppo`, oppure con un gruppo che non esiste
- **THEN** l'esito è `errore` e il messaggio elenca i gruppi validi

### Requirement: Esclusione deterministica degli allergeni
Con `allergeni_da_escludere`, `cerca_alimento` SHALL scartare ogni alimento il cui campo `allergeni` contiene uno degli allergeni indicati. Gli allergeni MUST essere uno dei 14 nomi italiani UE già accettati da `verifica_allergeni`; un nome sconosciuto dà esito `errore` con l'elenco dei nomi validi.

#### Scenario: Allergia al latte
- **WHEN** si chiama con `gruppo` = `latticini` e `allergeni_da_escludere` = [`latte`]
- **THEN** nessun alimento restituito contiene `latte` tra gli allergeni

#### Scenario: Allergene sconosciuto
- **WHEN** si chiama con `allergeni_da_escludere` = [`fragole`]
- **THEN** l'esito è `errore` e il messaggio elenca i 14 allergeni validi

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

### Requirement: Tabella non valida senza bloccare l'agente
Se la tabella degli alimenti non si carica, il server `scheda` SHALL avviarsi e rispondere lo stesso, così gli altri strumenti dell'agente continuano a funzionare. `cerca_alimento` MUST restituire `errore` con il motivo, e `calcola_fabbisogno` MUST continuare a funzionare.

#### Scenario: Server avviato con la tabella non valida
- **WHEN** la tabella contiene una voce con i valori mancanti e si chiama `cerca_alimento`
- **THEN** il server risponde, l'esito è `errore` e il messaggio nomina la voce, mentre `calcola_fabbisogno` continua a funzionare

### Requirement: Proteine come quota dell'energia
`calcola_fabbisogno` SHALL calcolare i grammi di proteine come la quota configurata dell'energia (4 kcal per grammo), senza scendere sotto il minimo configurato in grammi per kg di peso. Con i parametri predefiniti, per un adulto sano i carboidrati, calcolati per differenza, MUST restare nell'intervallo configurato.

#### Scenario: Quota dell'energia
- **WHEN** si chiama con 70 kg, 175 cm, 28 anni, sesso `m`, attività `moderata`
- **THEN** le proteine valgono il 15% del fabbisogno diviso 4, arrotondato al grammo, e nessun avviso segnala i carboidrati fuori intervallo

#### Scenario: Minimo per kg
- **WHEN** la quota dell'energia darebbe meno grammi del minimo per kg
- **THEN** le proteine valgono il minimo per kg moltiplicato per il peso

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
