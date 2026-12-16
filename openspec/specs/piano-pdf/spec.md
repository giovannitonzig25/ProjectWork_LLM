# piano-pdf Specification

## Purpose

Consegnare il piano alimentare anche come documento PDF scaricabile, impaginato come un piano preparato da un professionista, con gli stessi contenuti e gli stessi numeri del piano mostrato in chat, e solo quando l'utente chiede un piano alimentare.

## Requirements

### Requirement: PDF solo per i piani composti
Il PDF del piano SHALL essere generato solo nei turni del ramo `scheda` che compongono un piano, e MUST essere restituito nel campo `allegato` della risposta. Negli altri turni MUST NOT esserci alcun PDF: quesiti sui prodotti o sulle linee guida, rifiuti, richieste di chiarimento, richiesta dei dati mancanti, rinvio al medico, errori. In quei turni `allegato` MUST essere nullo.

#### Scenario: Piano composto
- **WHEN** l'utente chiede un piano alimentare e fornisce tutti i dati
- **THEN** la risposta contiene il piano in Markdown e `allegato` con nome `piano-alimentare.pdf`, tipo `application/pdf` e il contenuto in base64 di un file che inizia con `%PDF-`

#### Scenario: Domanda su un prodotto
- **WHEN** l'utente chiede il Nutri-Score di un prodotto
- **THEN** `allegato` è nullo

#### Scenario: Dati mancanti o rinvio al medico
- **WHEN** l'utente chiede un piano senza indicare l'età, oppure dichiara una patologia
- **THEN** la risposta è il testo fisso di richiesta dati o di rinvio, e `allegato` è nullo

### Requirement: Stessi contenuti della chat
Il PDF SHALL essere generato dallo stesso modello del piano da cui nasce il Markdown della chat. MUST quindi riportare gli stessi alimenti, gli stessi grammi, le stesse kcal, le stesse frequenze, gli stessi esclusi e gli stessi avvisi. L'introduzione scritta dal modello MUST entrare nel PDF come testo semplice, senza i simboli del Markdown.

#### Scenario: Numeri coincidenti
- **WHEN** viene generato un piano con il fabbisogno di 2748 kcal
- **THEN** il fabbisogno, le kcal di ogni pasto e i grammi di ogni alternativa sono uguali nel PDF e nel Markdown della risposta

### Requirement: Impaginazione del piano professionale
Il PDF SHALL seguire l'impostazione del piano di una dietista: copertina con forme geometriche verdi, titolo e data; consigli con la data in alto a destra e i punti chiave evidenziati in giallo; pasti con titoli in maiuscolo, alternative numerate e sottolineate ed elenchi «a scelta tra»; settimana tipo in tabella; avvertenza; piè di pagina con nome dell'assistente e numero di pagina. MUST NOT contenere marchi, loghi, nomi di persone o di studi, né il nome dell'utente.

#### Scenario: Struttura del documento
- **WHEN** viene generato il PDF di un piano
- **THEN** il documento ha almeno tre pagine: la prima è la copertina, i consigli generali vengono prima dei pasti e l'ultima pagina contiene l'avvertenza

### Requirement: Caratteri e dimensione
Il PDF SHALL rappresentare correttamente le lettere accentate italiane. I caratteri tipografici che il font del documento non supporta (apostrofi e virgolette curve, trattini lunghi, puntini di sospensione, simboli come ⚠ o ≈) MUST essere sostituiti con equivalenti leggibili, senza far fallire la generazione. Il file MUST restare sotto i 300 KB.

#### Scenario: Testo con caratteri tipografici
- **WHEN** l'introduzione del modello contiene «’», «“», «–», «…» e «⚠»
- **THEN** il PDF viene generato, contiene i testi con i caratteri sostituiti e pesa meno di 300 KB

### Requirement: Riproducibilità
A parità di piano, introduzione e data, il PDF generato SHALL avere lo stesso contenuto. La data in copertina e nei metadati MUST essere quella passata alla generazione, non l'ora di sistema al momento della scrittura del file.

#### Scenario: Stessa data, stesso documento
- **WHEN** si genera due volte il PDF dello stesso piano con la stessa data
- **THEN** i due file hanno lo stesso numero di pagine e lo stesso testo

### Requirement: Errore nella generazione senza perdere il piano
Se la generazione del PDF fallisce, il turno SHALL restituire comunque il piano in Markdown, con `allegato` nullo e `errore` nullo. MUST scrivere nel log una riga di avviso con il motivo, senza traceback verso l'utente.

#### Scenario: Generazione fallita
- **WHEN** la generazione del PDF solleva un'eccezione durante un turno di piano
- **THEN** la risposta ha HTTP 200, `errore` nullo, il piano completo in `risposta`, `allegato` nullo, e il log contiene l'avviso
