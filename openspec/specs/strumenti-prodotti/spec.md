# strumenti-prodotti Specification

## Purpose

Esporre all'agente, tramite un server MCP, gli strumenti per cercare prodotti nel catalogo locale e per verificare in modo deterministico gli allergeni dichiarati dall'utente.

## Requirements

### Requirement: Server MCP dei prodotti
Il sistema SHALL esporre gli strumenti `cerca_prodotto` e `verifica_allergeni` tramite un server MCP con trasporto stdio. Ogni strumento MUST avere nome, descrizione e parametri tipizzati dichiarati, e MUST leggere solo dal catalogo locale, senza richieste di rete. La descrizione di `verifica_allergeni` MUST indicare che, se l'utente nomina il prodotto senza codice a barre, il codice si ricava prima con `cerca_prodotto`.

#### Scenario: Elenco degli strumenti
- **WHEN** un client MCP chiede l'elenco degli strumenti del server
- **THEN** riceve `cerca_prodotto` e `verifica_allergeni`, ciascuno con descrizione e schema dei parametri

#### Scenario: Come ottenere il codice a barre
- **WHEN** un client MCP legge la descrizione di `verifica_allergeni`
- **THEN** la descrizione rimanda a `cerca_prodotto` per ricavare il codice a barre da un nome

### Requirement: Formato comune dei risultati
Ogni risultato SHALL essere un oggetto strutturato con un campo `esito` (`ok`, `nessun_risultato`, `troppi_risultati`, `errore`) e un `messaggio` leggibile. Ogni risultato con dati di prodotto MUST includere un'avvertenza che i dati provengono da Open Food Facts, sono inseriti da volontari e vanno verificati sull'etichetta.

#### Scenario: Avvertenza presente
- **WHEN** uno strumento restituisce almeno un prodotto
- **THEN** il risultato contiene l'avvertenza di verificare l'etichetta

### Requirement: Errori espliciti senza traceback
Gli strumenti MUST restituire gli errori previsti come risultato con `esito` = `errore` e un messaggio utile al modello, senza traceback. Un errore imprevisto MUST diventare un messaggio generico, con il dettaglio solo nel log.

#### Scenario: Catalogo assente
- **WHEN** uno strumento viene chiamato e il file del catalogo non esiste
- **THEN** il risultato ha `esito` = `errore` e il messaggio dice che il catalogo non è disponibile

### Requirement: Ricerca per codice a barre
`cerca_prodotto` SHALL accettare un `codice_a_barre` di sole cifre (da 8 a 14) e restituire il prodotto con quel codice esatto, con codice a barre, nome, marca, categoria, Nutri-Score e valori per 100 g (energia, grassi, zuccheri, sale, proteine). I valori assenti nel catalogo MUST restare assenti.

#### Scenario: Codice presente
- **WHEN** si chiama `cerca_prodotto` con il codice a barre di un prodotto del catalogo
- **THEN** il risultato ha `esito` = `ok` e contiene solo quel prodotto con i suoi valori

#### Scenario: Codice inesistente
- **WHEN** si chiama `cerca_prodotto` con un codice a barre valido che non è nel catalogo
- **THEN** il risultato ha `esito` = `nessun_risultato` e una lista di prodotti vuota

#### Scenario: Codice non valido
- **WHEN** si chiama `cerca_prodotto` con un codice a barre che contiene lettere
- **THEN** il risultato ha `esito` = `errore` e il messaggio spiega il formato atteso

### Requirement: Ricerca per nome
`cerca_prodotto` SHALL accettare un `nome` e restituire i prodotti in cui ogni parola cercata compare nel nome o nella marca, senza distinguere maiuscole, minuscole e accenti. Articoli, preposizioni e le congiunzioni «e», «o» MUST essere ignorati, con l'apostrofo trattato come separatore, salvo quando la ricerca contiene solo parole di questo tipo.

#### Scenario: Più parole
- **WHEN** si chiama `cerca_prodotto` con nome "yogurt greco"
- **THEN** il risultato contiene solo prodotti il cui nome o marca contiene sia "yogurt" sia "greco"

#### Scenario: Nessuna corrispondenza
- **WHEN** si chiama `cerca_prodotto` con un nome che non corrisponde a nessun prodotto
- **THEN** il risultato ha `esito` = `nessun_risultato` e una lista di prodotti vuota

#### Scenario: Articoli e preposizioni ignorati
- **WHEN** si chiama `cerca_prodotto` con nome "lo yogurt greco della Latteria Alpina"
- **THEN** il risultato contiene i prodotti trovati con "yogurt greco latteria alpina"

#### Scenario: Apostrofo
- **WHEN** si chiama `cerca_prodotto` con nome "il tè dell'Bevi Bene"
- **THEN** il risultato contiene il prodotto "Tè freddo al limone" della marca "Bevi Bene"

#### Scenario: Solo parole vuote
- **WHEN** si chiama `cerca_prodotto` con nome "al"
- **THEN** la ricerca usa la parola "al" così com'è

### Requirement: Parametri di ricerca coerenti
`cerca_prodotto` MUST ricevere esattamente uno tra `nome` e `codice_a_barre`. Il parametro facoltativo `categoria` SHALL restringere la ricerca a una delle categorie del catalogo; una categoria inesistente MUST dare errore con l'elenco dei valori validi.

#### Scenario: Nessun criterio
- **WHEN** si chiama `cerca_prodotto` senza `nome` né `codice_a_barre`
- **THEN** il risultato ha `esito` = `errore` e il messaggio chiede di indicare uno dei due

#### Scenario: Categoria inesistente
- **WHEN** si chiama `cerca_prodotto` con categoria "surgelati"
- **THEN** il risultato ha `esito` = `errore` e il messaggio elenca `biscotti`, `cereali`, `yogurt`, `bevande`

#### Scenario: Filtro per categoria
- **WHEN** si chiama `cerca_prodotto` con un nome e categoria "yogurt"
- **THEN** tutti i prodotti restituiti appartengono alla categoria `yogurt`

### Requirement: Troppe corrispondenze
Se una ricerca per nome trova più prodotti della soglia configurata, `cerca_prodotto` SHALL restituire `esito` = `troppi_risultati`, il numero totale di corrispondenze e un elenco ridotto di candidati (codice a barre, nome, marca), senza valori nutrizionali, con un messaggio che invita a precisare. Il messaggio MUST indicare di non scegliere un candidato e di non riportare valori, ma di elencare i candidati e chiedere all'utente quale intende.

#### Scenario: Ricerca generica
- **WHEN** la soglia è 5 e si chiama `cerca_prodotto` con un nome che corrisponde a 12 prodotti
- **THEN** il risultato ha `esito` = `troppi_risultati`, totale 12 e al massimo 5 candidati senza valori nutrizionali

#### Scenario: Messaggio senza scelta autonoma
- **WHEN** `cerca_prodotto` restituisce `troppi_risultati`
- **THEN** il messaggio dice di non scegliere un candidato e di non riportare valori, e di chiedere all'utente quale prodotto intende

### Requirement: Allergeni riconosciuti
`verifica_allergeni` SHALL accettare un elenco non vuoto di allergeni indicati con i nomi italiani dei 14 allergeni del Regolamento UE 1169/2011 (ad es. "frutta a guscio", "glutine", "latte"), senza distinguere maiuscole e minuscole. Un nome non riconosciuto MUST dare errore con l'elenco dei nomi validi.

#### Scenario: Allergene non riconosciuto
- **WHEN** si chiama `verifica_allergeni` con l'allergene "fragole"
- **THEN** il risultato ha `esito` = `errore` e il messaggio elenca i nomi degli allergeni validi

#### Scenario: Elenco vuoto
- **WHEN** si chiama `verifica_allergeni` con un elenco di allergeni vuoto
- **THEN** il risultato ha `esito` = `errore` e il messaggio chiede almeno un allergene

### Requirement: Verifica deterministica degli allergeni
Per ogni allergene richiesto, `verifica_allergeni` SHALL restituire un esito calcolato dal codice, senza il modello: `presente` se è in `allergens_tags`, altrimenti `tracce` se è in `traces_tags`, altrimenti `assente`; insieme al campo del prodotto da cui deriva l'esito.

#### Scenario: Allergene presente
- **WHEN** si verifica "frutta a guscio" su un prodotto verificabile con `en:nuts` in `allergens_tags`
- **THEN** l'esito per "frutta a guscio" è `presente` con campo `allergens_tags`

#### Scenario: Allergene in tracce
- **WHEN** si verifica "frutta a guscio" su un prodotto verificabile con `en:nuts` solo in `traces_tags`
- **THEN** l'esito per "frutta a guscio" è `tracce` con campo `traces_tags`

#### Scenario: Allergene assente
- **WHEN** si verifica "latte" su un prodotto verificabile senza `en:milk` in `allergens_tags` né in `traces_tags`
- **THEN** l'esito per "latte" è `assente`

### Requirement: Dati sugli allergeni mancanti
Se i dati sugli allergeni del prodotto sono segnati come non verificabili, `verifica_allergeni` MUST restituire `non verificabile` per ogni allergene richiesto, mai `assente`, con un messaggio che lo spiega.

#### Scenario: Prodotto non verificabile
- **WHEN** si verifica "glutine" su un prodotto con dati sugli allergeni non verificabili
- **THEN** l'esito per "glutine" è `non verificabile`

### Requirement: Prodotto inesistente nella verifica
Se il codice a barre non corrisponde a nessun prodotto del catalogo, `verifica_allergeni` MUST restituire `esito` = `nessun_risultato` senza alcun esito per gli allergeni.

#### Scenario: Codice sconosciuto
- **WHEN** si chiama `verifica_allergeni` con un codice a barre valido che non è nel catalogo
- **THEN** il risultato ha `esito` = `nessun_risultato` e nessun esito per gli allergeni

### Requirement: Log delle chiamate
Il server SHALL scrivere, per ogni chiamata a uno strumento, una riga di log con nome dello strumento, argomenti, esito e durata in millisecondi. Il log MUST NOT andare sullo standard output usato dal trasporto stdio.

#### Scenario: Chiamata registrata
- **WHEN** viene chiamato `cerca_prodotto` con nome "biscotti"
- **THEN** sullo standard error compare una riga con `cerca_prodotto`, gli argomenti, l'esito e la durata
