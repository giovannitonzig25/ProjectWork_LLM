# catalogo-prodotti Specification

## Purpose

Costruire, con un'unica acquisizione da Open Food Facts che rispetta i limiti di frequenza, un catalogo locale di prodotti alimentari confezionati che è l'unica fonte di dati sui prodotti usata dall'agente a runtime.

## Requirements

### Requirement: Contenuto minimo del catalogo
Il catalogo MUST contenere almeno 50 prodotti distribuiti nelle categorie `biscotti`, `cereali`, `yogurt` e `bevande`, con almeno 10 prodotti per ciascuna categoria.

#### Scenario: Catalogo completo dopo l'acquisizione
- **WHEN** lo script di acquisizione termina con successo
- **THEN** il catalogo contiene almeno 50 prodotti
- **AND** ognuna delle quattro categorie contiene almeno 10 prodotti

### Requirement: Campi di ogni prodotto
Ogni prodotto del catalogo SHALL avere codice a barre (univoco), nome, marca, categoria, Nutri-Score, valori per 100 g (energia in kcal, grassi, zuccheri, sale, proteine), `allergens_tags`, `traces_tags` e un indicatore che dice se i dati sugli allergeni sono verificabili. Un valore assente in Open Food Facts MUST restare assente, mai sostituito da zero o da un valore inventato.

#### Scenario: Valore nutrizionale mancante
- **WHEN** Open Food Facts non fornisce gli zuccheri per 100 g di un prodotto
- **THEN** nel catalogo il valore degli zuccheri di quel prodotto è assente (null), non zero

#### Scenario: Codice a barre univoco
- **WHEN** lo stesso codice a barre compare in due risultati di ricerca
- **THEN** il catalogo contiene un solo prodotto con quel codice

### Requirement: Verificabilità dei dati sugli allergeni
Il catalogo SHALL segnare i dati sugli allergeni di un prodotto come verificabili solo se Open Food Facts indica che gli ingredienti del prodotto sono stati completati; altrimenti li SHALL segnare come non verificabili, anche se `allergens_tags` è vuoto.

#### Scenario: Ingredienti completati
- **WHEN** un prodotto ha lo stato "ingredienti completati" in Open Food Facts
- **THEN** il catalogo lo segna con dati sugli allergeni verificabili

#### Scenario: Ingredienti non completati
- **WHEN** un prodotto non ha lo stato "ingredienti completati" e ha `allergens_tags` vuoto
- **THEN** il catalogo lo segna con dati sugli allergeni non verificabili

### Requirement: Rispetto dei limiti di Open Food Facts
Lo script di acquisizione MUST inviare uno User-Agent personalizzato letto dalla configurazione e MUST restare sotto i limiti di 10 richieste di ricerca al minuto e 15 richieste di prodotto al minuto, distanziando le richieste nel tempo.

#### Scenario: User-Agent assente
- **WHEN** lo script viene avviato senza User-Agent configurato
- **THEN** termina con un messaggio che indica la variabile da impostare, senza inviare richieste

#### Scenario: Distanza tra le ricerche
- **WHEN** lo script esegue due richieste di ricerca consecutive
- **THEN** tra l'invio della prima e quello della seconda passano almeno 6 secondi

#### Scenario: Risposta di limite superato
- **WHEN** Open Food Facts risponde con HTTP 429 o 503
- **THEN** lo script attende prima di riprovare, per un numero massimo di tentativi configurato, e poi termina con un messaggio chiaro

### Requirement: Acquisizione una tantum e ripetibile
Lo script SHALL salvare il catalogo in un file di database locale escluso da Git. Se il catalogo esistente è già completo e contiene tutti i codici extra, lo script MUST terminare senza inviare richieste, salvo richiesta esplicita di aggiornamento. Se è completo ma mancano codici extra, MUST scaricare solo quei prodotti, senza ricerche per categoria. Un aggiornamento MUST NOT duplicare prodotti.

#### Scenario: Catalogo già presente
- **WHEN** lo script viene avviato, il catalogo soddisfa già il contenuto minimo e contiene tutti i codici extra
- **THEN** termina dicendo che il catalogo è già presente e non invia richieste a Open Food Facts

#### Scenario: Codice extra mancante
- **WHEN** il catalogo è completo e `codici_extra.txt` contiene un codice assente dal database
- **THEN** lo script invia una sola richiesta "prodotto" per quel codice, nessuna ricerca per categoria, e lo aggiunge al catalogo lasciando invariati gli altri prodotti

#### Scenario: Aggiornamento esplicito
- **WHEN** lo script viene avviato con l'opzione di aggiornamento su un catalogo esistente
- **THEN** a fine esecuzione ogni codice a barre compare una sola volta nel catalogo

### Requirement: Riepilogo dell'acquisizione
A fine esecuzione lo script SHALL stampare il numero di prodotti per categoria, il numero di prodotti con allergeni, con tracce e con dati sugli allergeni non verificabili.

#### Scenario: Riepilogo stampato
- **WHEN** lo script termina con successo
- **THEN** stampa il conteggio dei prodotti per ciascuna categoria e i tre conteggi sugli allergeni
