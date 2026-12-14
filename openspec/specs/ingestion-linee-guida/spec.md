# ingestion-linee-guida Specification

## Purpose

Trasformare il PDF delle *Linee guida per una sana alimentazione* (CREA, revisione 2018) in una collezione Qdrant di chunk con metadati verificabili nel PDF, rieseguibile senza duplicati e senza mescolare embedding incompatibili (Spec §4.2, Lez. 7).

## Requirements

### Requirement: Comando di ingestion separato
L'ingestion SHALL essere eseguibile con un comando dedicato, lanciato a mano, che legge il PDF dal percorso configurato. Non MUST essere uno strumento dell'agente né essere eseguita a ogni domanda. Se il PDF manca o non è leggibile, il comando MUST terminare con un messaggio che indica il percorso atteso, senza traceback.

#### Scenario: PDF mancante
- **GIVEN** un percorso del PDF configurato che non esiste
- **WHEN** si esegue il comando di ingestion
- **THEN** il comando termina con codice diverso da zero e un messaggio che indica il percorso e come procurarsi il documento

#### Scenario: Analisi senza servizi
- **GIVEN** il PDF presente, con LM Studio e Qdrant spenti
- **WHEN** si esegue il comando in modalità di sola analisi
- **THEN** il comando produce il file ispezionabile dei chunk e un riepilogo (pagine lette ed escluse, direttive, sezioni e chunk per direttiva) senza contattare alcun servizio

### Requirement: Riconoscimento delle 13 direttive
Il parser SHALL riconoscere le 13 direttive del documento, ciascuna con numero e titolo e con l'intervallo di pagine che la contiene. Se non trova esattamente 13 direttive, distinte e in ordine da 1 a 13, l'ingestion MUST fermarsi prima di calcolare gli embedding e riportare quelle trovate.

#### Scenario: Struttura completa
- **WHEN** si analizza il PDF CREA
- **THEN** il riepilogo elenca le direttive da 1 a 13 con i titoli dell'indice del documento; per esempio la 7 è «Il sale? Meno è meglio» e inizia a pagina stampata 101 (pagina fisica 102)

#### Scenario: Titolo con glifi anomali
- **GIVEN** un titolo estratto con un carattere anomalo al posto della cifra (es. `ϰ. BEVI OGNI GIORNO ACQUA IN ABBONDANZA`)
- **WHEN** il parser cerca l'inizio delle direttive
- **THEN** riconosce la direttiva 4

#### Scenario: Numerazione interna non confusa con le direttive
- **GIVEN** la direttiva 10, che contiene parti numerate come «2. LE ETA' DELLA CRESCITA»
- **WHEN** il parser assegna le pagine alle direttive
- **THEN** quelle pagine restano nella direttiva 10 e non vengono attribuite alla direttiva 2

### Requirement: Sezioni delle direttive
Ogni direttiva SHALL essere divisa in sezioni secondo i titoli del documento: il riquadro «COME COMPORTARSI», i paragrafi numerati, i riquadri con titolo in maiuscolo (es. «FALSE CREDENZE…») e le parti della direttiva 10. Ogni chunk MUST appartenere a una sola sezione, con titolo e numero d'ordine nella direttiva.

#### Scenario: Sezioni della direttiva 7
- **WHEN** si analizza la direttiva 7
- **THEN** le sezioni comprendono «COME COMPORTARSI», le sezioni numerate da «1. Abbiamo bisogno del sale?» a «9. Le strategie di popolazione per ridurre il consumo di sale» e i riquadri con titolo in maiuscolo, nell'ordine del documento

### Requirement: Pulizia del testo
Il testo indicizzato SHALL essere privo di numeri di pagina a piè di pagina, pagine vuote, pagine separatrici dei gruppi di direttive (es. «Più è meglio») e caratteri anomali noti (punti elenco e glifi sostituiti). Le parole spezzate a fine riga, anche a cavallo di due pagine, MUST essere ricomposte. Il contenuto informativo SHALL restare quello del PDF, senza riformulazioni.

#### Scenario: Parola spezzata tra due pagine
- **GIVEN** una parola divisa con trattino a fine pagina e il numero di pagina in mezzo (es. «fun-», «21», «zione»)
- **WHEN** il testo viene pulito
- **THEN** il chunk contiene «funzione» e non contiene il numero di pagina

#### Scenario: Punti elenco anomali
- **GIVEN** un riquadro «COME COMPORTARSI» i cui punti elenco sono estratti come caratteri non stampabili
- **WHEN** il testo viene pulito
- **THEN** il chunk non contiene quei caratteri e le singole raccomandazioni restano separate

### Requirement: Esclusioni motivate
Presentazione, Preface, Introduzione, pagine iniziali (frontespizio, autori, indice) e pagine separatrici SHALL essere esclusi dal corpus indicizzato. Il contenuto tabellare dichiarato compromesso (associazioni tra righe, colonne e valori perse) MUST essere escluso. Il testo leggibile della stessa pagina MUST essere indicizzato. Ogni esclusione SHALL comparire nel riepilogo dell'ingestion, con pagina e motivo.

#### Scenario: Tabella compromessa su una pagina con testo leggibile
- **GIVEN** una pagina con un'area tabellare dichiarata compromessa e un paragrafo di testo leggibile
- **WHEN** si esegue l'ingestion
- **THEN** il paragrafo è presente in un chunk, il testo dell'area tabellare non compare in nessun chunk e il riepilogo riporta l'esclusione con pagina e motivo

#### Scenario: Introduzione esclusa
- **WHEN** si esegue l'ingestion
- **THEN** nessun chunk proviene dalle pagine stampate precedenti l'inizio della direttiva 1 (pagina stampata 21)

### Requirement: Chunking gerarchico configurabile
I chunk SHALL seguire la gerarchia direttiva → sezione → chunk. Una sezione che rientra nella dimensione massima diventa un solo chunk. Una sezione più lunga si divide su confini di paragrafo o di frase, con overlap tra chunk consecutivi. Un chunk MUST NOT contenere testo di due direttive. Strategia, dimensione massima (base 1200 caratteri) e overlap (base 200 caratteri) SHALL essere letti dalla configurazione.

#### Scenario: Sezione breve
- **GIVEN** una sezione di 800 caratteri, con dimensione massima 1200
- **WHEN** si esegue il chunking
- **THEN** la sezione produce un solo chunk

#### Scenario: Sezione lunga
- **GIVEN** una sezione di 3000 caratteri, con dimensione massima 1200 e overlap 200
- **WHEN** si esegue il chunking
- **THEN** ogni chunk è lungo al massimo 1200 caratteri, salvo una singola frase più lunga che resta intera; termina su un confine di frase o di paragrafo; ripete all'inizio fino a 200 caratteri di frasi intere del chunk precedente

#### Scenario: Confine di direttiva
- **WHEN** si esegue il chunking dell'intero documento
- **THEN** nessun chunk contiene testo di due direttive diverse

### Requirement: Metadati verificabili nel PDF
Ogni chunk SHALL avere almeno: `id` citabile nel formato `d<direttiva>-s<sezione>-c<chunk>`, `documento`, `versione_documento`, `direttiva` (numero 1–13), `titolo_direttiva`, `sezione`, `numero_sezione`, `pagina` e `pagina_fine` (pagine stampate), `pagina_pdf` e `pagina_pdf_fine` (pagine fisiche), `posizione` (ordine nel documento), `testo` (testo pulito, senza aggiunte), `contiene_tabella` (booleano) e `qualita_estrazione` (`buona` o `degradata`).

#### Scenario: Chunk a cavallo di due pagine
- **GIVEN** un chunk che inizia a pagina stampata 102 e termina a pagina stampata 103
- **WHEN** si leggono i suoi metadati
- **THEN** `pagina` è 102, `pagina_fine` è 103, `pagina_pdf` è 103 e `pagina_pdf_fine` è 104

#### Scenario: Riferimento verificabile
- **GIVEN** un chunk qualsiasi dell'ingestion
- **WHEN** si apre il PDF alla pagina fisica `pagina_pdf`
- **THEN** l'inizio del `testo` del chunk si trova in quella pagina, nella direttiva e nella sezione indicate

#### Scenario: Formato dell'ID compatibile con le citazioni
- **WHEN** si genera l'ID di un chunk
- **THEN** l'ID contiene solo lettere minuscole, cifre e trattini (es. `d7-s3-c2`), quindi può essere citato come `[d7-s3-c2]` senza spazi, virgole o parentesi

### Requirement: Segnalazione delle tabelle e della qualità di estrazione
Un chunk che contiene una tabella o la sua didascalia («Tabella N.M») SHALL avere `contiene_tabella` vero. Un chunk che contiene testo di un'area dichiarata degradata ma mantenuta, o testo riconosciuto come estratto male (es. caratteri raddoppiati), SHALL avere `qualita_estrazione` uguale a `degradata`. Tutti gli altri chunk SHALL avere `buona`.

#### Scenario: Tabella leggibile
- **GIVEN** la Tabella 7.1 «Le fonti "nascoste" di sale», estratta in modo leggibile
- **WHEN** si esegue l'ingestion
- **THEN** il chunk che la contiene ha `contiene_tabella` vero e `qualita_estrazione` uguale a `buona`

### Requirement: Embedding coerenti e a lotti
I vettori SHALL essere calcolati a lotti con il modello di embedding configurato, tramite l'API compatibile OpenAI di LM Studio. URL, modello, dimensione del lotto ed eventuali prefissi per documenti e domande sono letti dalla configurazione. La dimensione dei vettori MUST essere letta dalla risposta del modello. Un vettore di dimensione diversa dagli altri MUST interrompere l'ingestion.

#### Scenario: Lotti
- **GIVEN** 450 chunk e una dimensione del lotto di 32
- **WHEN** si calcolano gli embedding
- **THEN** il modello riceve 15 richieste e ogni chunk ha un vettore

#### Scenario: LM Studio spento
- **GIVEN** LM Studio non raggiungibile all'URL configurato
- **WHEN** si esegue l'ingestion completa
- **THEN** il comando termina con un messaggio che indica l'URL e il modello attesi, e la collezione non viene modificata

### Requirement: Collezione Qdrant dedicata
L'ingestion SHALL scrivere in una collezione dedicata alle linee guida CREA, con distanza coseno e dimensione dei vettori pari a quella del modello. La collezione MUST registrare il modello di embedding, la dimensione, i prefissi e l'arricchimento del testo usati, e MUST avere un indice sul campo di payload `direttiva` (intero) e uno su `contiene_tabella` (booleano). Ogni chunk diventa un solo punto, con il vettore e un payload che contiene tutti i metadati del chunk.

#### Scenario: Prima ingestion
- **GIVEN** Qdrant raggiungibile e la collezione assente
- **WHEN** si esegue l'ingestion completa
- **THEN** la collezione esiste con distanza coseno, dimensione 768, modello e arricchimento registrati e indici su `direttiva` e `contiene_tabella`, e il numero di punti è uguale al numero di chunk del riepilogo

### Requirement: Ingestion idempotente
L'ID di ogni punto SHALL essere un UUID deterministico derivato da documento, versione e ID citabile del chunk, scritto con upsert. A parità di PDF e di configurazione, due ingestion consecutive MUST produrre gli stessi ID e lo stesso numero di punti.

#### Scenario: Due ingestion consecutive
- **GIVEN** una prima ingestion completata con N punti
- **WHEN** si riesegue l'ingestion con lo stesso PDF e la stessa configurazione
- **THEN** la collezione ha ancora N punti, con gli stessi ID, e nessun testo compare in due punti

### Requirement: Rimozione dei chunk obsoleti
Quando cambiano il PDF, il parser, le esclusioni o la configurazione del chunking, l'ingestion SHALL lasciare nella collezione solo i punti dell'esecuzione corrente, rimuovendo quelli che non sono più prodotti. La rimozione MUST avvenire solo dopo che tutti i nuovi punti sono stati scritti con successo. In caso di errore l'ingestion MUST NOT cancellare né ricreare la collezione.

#### Scenario: Errore durante l'indicizzazione
- **GIVEN** una collezione già indicizzata
- **WHEN** l'ingestion si interrompe per un errore durante l'embedding o l'upsert
- **THEN** i punti preesistenti restano nella collezione e nessuna collezione viene cancellata o ricreata

#### Scenario: Cambio della dimensione dei chunk
- **GIVEN** una collezione indicizzata con chunk di 1200 caratteri
- **WHEN** si riesegue l'ingestion con chunk di 800 caratteri
- **THEN** il numero di punti è uguale al numero di nuovi chunk e nessun punto ha la configurazione precedente

### Requirement: Cambio del modello di embedding bloccato
Se il modello o la dimensione configurati sono diversi da quelli registrati nella collezione, l'ingestion MUST fermarsi senza modificare la collezione. MUST spiegare la differenza e indicare l'opzione esplicita che ricrea la collezione da zero.

#### Scenario: Modello diverso
- **GIVEN** una collezione creata con `text-embedding-nomic-embed-text-v1.5`
- **WHEN** si esegue l'ingestion con un altro modello configurato e senza l'opzione di ricreazione
- **THEN** il comando termina con un messaggio che nomina i due modelli e l'opzione, e la collezione resta invariata

#### Scenario: Ricreazione esplicita
- **GIVEN** la stessa situazione
- **WHEN** si esegue l'ingestion con l'opzione di ricreazione
- **THEN** la collezione viene ricreata con il nuovo modello registrato e contiene solo i nuovi punti

### Requirement: Persistenza della collezione
La collezione SHALL stare sul volume persistente del servizio Qdrant e MUST sopravvivere al riavvio del container.

#### Scenario: Riavvio del container
- **GIVEN** una collezione con N punti
- **WHEN** si arresta e si riavvia il container di Qdrant
- **THEN** la collezione esiste ancora con N punti e la ricerca restituisce gli stessi risultati di prima

### Requirement: Testo arricchito per l'embedding
Con l'arricchimento attivo, il testo inviato al modello di embedding per ogni chunk SHALL contenere, dopo il prefisso per i documenti e prima del testo del chunk, il numero e il titolo della direttiva e il titolo della sezione. L'arricchimento SHALL essere attivo per default. Disattivato esplicitamente, il testo SHALL essere il prefisso seguito dal solo testo del chunk, come nella baseline. L'arricchimento MUST NOT cambiare `testo`, gli altri campi del payload, gli ID o il chunking.

#### Scenario: Testo inviato con arricchimento
- **GIVEN** l'arricchimento attivo, il prefisso `search_document: ` e un chunk della direttiva 7 «Il sale? Meno è meglio», sezione «1. Abbiamo bisogno del sale?»
- **WHEN** si calcolano gli embedding
- **THEN** il testo ricevuto dal modello inizia con `search_document: `, contiene «7», «Il sale? Meno è meglio» e «1. Abbiamo bisogno del sale?» e termina con il testo originale del chunk

#### Scenario: Arricchimento attivo per default
- **GIVEN** nessuna configurazione esplicita dell'arricchimento
- **WHEN** si calcolano gli embedding
- **THEN** il testo ricevuto dal modello contiene i titoli di direttiva e sezione prima del testo del chunk

#### Scenario: Testo inviato senza arricchimento
- **GIVEN** l'arricchimento disattivato esplicitamente, per riprodurre la baseline
- **WHEN** si calcolano gli embedding
- **THEN** il testo ricevuto dal modello è esattamente il prefisso seguito dal testo del chunk

#### Scenario: Payload invariato
- **GIVEN** la stessa analisi del PDF eseguita con e senza arricchimento
- **WHEN** si confrontano i chunk prodotti
- **THEN** `id`, UUID, `testo` e gli altri metadati del payload coincidono, tranne l'impronta

#### Scenario: Valore di configurazione non valido
- **WHEN** l'arricchimento è configurato con un valore non previsto
- **THEN** il comando termina con un messaggio che nomina la variabile e i valori ammessi, senza contattare alcun servizio

### Requirement: Cambio di arricchimento con upsert
Un cambio di arricchimento SHALL cambiare l'impronta dell'ingestion e ricalcolare gli embedding di tutti i chunk, aggiornando i punti esistenti con upsert senza ricreare la collezione. La collezione MUST registrare il nuovo arricchimento solo dopo che upsert e rimozione degli obsoleti sono riusciti. Una collezione senza arricchimento registrato MUST essere trattata come non arricchita.

#### Scenario: Da baseline a testo arricchito
- **GIVEN** la collezione della baseline con 811 punti e nessun arricchimento registrato
- **WHEN** si esegue l'ingestion con l'arricchimento attivo e senza l'opzione di ricreazione
- **THEN** la collezione non viene ricreata, ha ancora 811 punti con gli stessi ID, tutti con la nuova impronta, e registra l'arricchimento attivo

#### Scenario: Ritorno alla baseline
- **GIVEN** la collezione arricchita
- **WHEN** si esegue l'ingestion con l'arricchimento disattivato
- **THEN** la collezione ha gli stessi punti con l'impronta della baseline, registra l'arricchimento disattivato e i testi inviati al modello coincidono con quelli della baseline

#### Scenario: Errore durante il cambio
- **GIVEN** la collezione della baseline
- **WHEN** l'ingestion con arricchimento attivo si interrompe per un errore di embedding prima dell'upsert
- **THEN** la collezione non è modificata e continua a registrare la configurazione precedente

### Requirement: Collezione in aggiornamento non coerente
Prima di scrivere il primo punto, l'ingestion SHALL segnare nei metadati della collezione che è in aggiornamento. Solo dopo upsert e rimozione degli obsoleti riusciti MUST segnarla come completa. Una collezione rimasta in aggiornamento MUST essere rifiutata dalla ricerca e dalla valutazione, finché un'ingestion non termina con successo. Una collezione senza questo stato registrato vale come completa.

#### Scenario: Upsert interrotto
- **GIVEN** la collezione completa della baseline
- **WHEN** l'ingestion con arricchimento attivo si interrompe per un errore di Qdrant durante l'upsert
- **THEN** la collezione resta segnata come in aggiornamento e una ricerca successiva restituisce `esito` uguale a `errore`, con un messaggio che chiede di rieseguire l'ingestion

#### Scenario: Riesecuzione dopo l'interruzione
- **GIVEN** una collezione rimasta in aggiornamento
- **WHEN** si riesegue l'ingestion fino in fondo
- **THEN** la collezione è segnata come completa, ha 811 punti con la stessa impronta e la ricerca torna a funzionare

### Requirement: Indici di payload senza reindicizzare
Un comando SHALL creare gli indici di payload mancanti su una collezione esistente senza calcolare embedding né modificare i punti. Se la collezione non esiste, MUST indicare di eseguire l'ingestion.

#### Scenario: Indice aggiunto alla collezione esistente
- **GIVEN** la collezione della baseline con indice solo su `direttiva`
- **WHEN** si esegue il comando dei soli indici con LM Studio spento
- **THEN** la collezione ha un indice booleano su `contiene_tabella`, il numero di punti e i vettori non cambiano e il servizio di embedding non viene contattato
