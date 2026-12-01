# Design

## Context

Il repository non contiene ancora codice: c'è solo la documentazione (`CLAUDE.md`, `docs/contratti.md` in bozza). Motivazioni e perimetro sono in `proposal.md`; i comportamenti richiesti sono nelle spec `catalogo-prodotti` e `strumenti-prodotti`.

Vincoli che guidano le scelte:
- stack del corso (`CLAUDE.md`, sezione Stack): `fastmcp` per il server, trasporto stdio, server nel container dell'agente;
- il codice deve essere spiegabile alla lavagna da chiunque del gruppo, quindi pattern semplici delle lezioni (Lez. 5 p.18–28, Lez. 6 step 4);
- test senza servizi (Lez. 7, 8);
- il modello LLM non è ancora scelto: niente in questo change dipende dal modello.

## Goals / Non-Goals

**Goals:**
- Separare la **logica** degli strumenti (funzioni Python pure sul catalogo) dal **trasporto** MCP, così i test della logica non hanno bisogno di MCP e i test MCP verificano solo l'esposizione.
- Rendere lo script di acquisizione testabile senza rete.

**Non-Goals:**
- Nessun client MCP, grafo o system prompt (change `grafo-agente`).
- Nessun Dockerfile o servizio compose (change `api-agente` e Applicazione).
- Nessuna ricerca "fuzzy" o semantica sui nomi dei prodotti: basta la corrispondenza per parole.

## Decisions

### D1. Struttura delle cartelle in `agente/`
```
agente/
  requirements.txt
  catalogo/
    db.py              # schema SQLite, connessione, query di lettura e upsert
    acquisizione.py    # script: python -m catalogo.acquisizione [--aggiorna]
  mcp_prodotti/
    allergeni.py       # mappa nomi italiani UE -> tag OFF, verifica deterministica
    strumenti.py       # logica di cerca_prodotto / verifica_allergeni (pure, ritorna dict)
    server.py          # FastMCP("prodotti"), @mcp.tool che delegano a strumenti.py + log
  tests/
    conftest.py        # catalogo SQLite di prova con prodotti costruiti a mano
    test_allergeni.py, test_strumenti.py, test_server_mcp.py, test_acquisizione.py
  data/                # catalogo.db (ignorato da Git tramite *.db)
```
I comandi si eseguono da `agente/` (che sarà anche la working directory del container).
*Alternativa scartata*: un solo file `server.py` con tutto dentro. Più corto, ma mescola logica e trasporto e rende i test più lenti e meno chiari.

### D2. Catalogo in SQLite, una tabella
Tabella `prodotti`: `codice_a_barre TEXT PRIMARY KEY`, `nome`, `marca`, `categoria`, `nutriscore`, `energia_kcal`, `grassi`, `zuccheri`, `sale`, `proteine` (REAL, NULL se assenti), `allergens_tags`, `traces_tags` (TEXT con JSON della lista), `allergeni_verificabili INTEGER` (0/1), `scaricato_il TEXT`.
Upsert con `INSERT ... ON CONFLICT(codice_a_barre) DO UPDATE` per garantire l'unicità.
Le liste come JSON in una colonna, invece di tabelle collegate, perché il catalogo è piccolo e la lettura è sempre per prodotto.
*Alternativa scartata*: tabella in PostgreSQL. Renderebbe l'agente dipendente dal DB dell'Applicazione e i test dipendenti da un servizio.

### D3. Acquisizione con l'API di ricerca, poche richieste
Per ogni categoria, una richiesta all'endpoint di ricerca v2 di Open Food Facts filtrata per tag di categoria e paese Italia, con il parametro `fields` limitato ai campi del catalogo e `page_size` sufficiente (es. 40). Così bastano 4–8 richieste di ricerca in tutto e nessuna richiesta di prodotto singolo.
Facoltativamente, un file `catalogo/codici_extra.txt` con codici a barre specifici (per i casi di prova) scaricati con l'endpoint di prodotto.
Mappa categoria del catalogo → tag Open Food Facts in configurazione nel codice (es. `biscotti` → `en:biscuits`, `cereali` → `en:breakfast-cereals`, `yogurt` → `en:yogurts`, `bevande` → `en:beverages`); i tag esatti si verificano al primo lancio.
Si scartano i risultati senza nome o senza codice a barre. Si tengono invece prodotti con valori o allergeni mancanti, utili ai casi di prova.
Prima di usare l'API si verifica la documentazione ufficiale di Open Food Facts (nomi dei parametri e dei campi), come chiede `CLAUDE.md`.

**Verifica (task 1.3, 30/11/2026)**, documentazione ufficiale più 3 richieste di prova:
- La documentazione conferma i limiti: 15 req/min per i prodotti, 10 req/min per le ricerche; sui limiti superati si riceve **HTTP 503**, e su 429/5xx va applicata un'attesa crescente. User-Agent nella forma `NomeApp/Versione (contatto)`.
- L'API v2 è segnata come deprecata ma supportata; la **ricerca strutturata esiste solo in v2** (`/api/v2/search`), quindi si resta su v2.
- Prodotto (`/api/v2/product/{codice}?fields=...`), confermati con una richiesta reale: `product_name` (`product_name_it` può essere vuoto, quindi si usa quello italiano se presente, altrimenti `product_name`), `brands` (stringa separata da virgole: si tiene la prima marca), `nutriscore_grade`, `nutriments` con `energy-kcal_100g`, `fat_100g`, `sugars_100g`, `salt_100g`, `proteins_100g`, poi `allergens_tags`, `traces_tags` e `states_tags` (contiene `en:ingredients-completed`).
- Prodotto inesistente: **HTTP 200** con `"status": 0` (non 404). Lo script controlla `status`, non il codice HTTP.
- Ricerca: la documentazione usa `categories_tags_en`, `fields` e `sort_by`; la risposta ha `count`, `page`, `page_size`, `products`. Il filtro per paese (`countries_tags_en`) e `page_size` come parametro non sono documentati nelle pagine lette. La richiesta di prova ha ricevuto **HTTP 503 (pagina HTML)**, quindi i parametri di ricerca si verificano al primo lancio reale (task 5.4). Su una risposta non JSON lo script si comporta come per un 503.

**Aggiunta in implementazione (primo lancio reale)**: la ricerca ha risposto 503 più volte di fila e lo script si è interrotto dopo la prima categoria. Per non sprecare richieste al rilancio, senza `--aggiorna` lo script **salta le categorie che hanno già abbastanza prodotti** e riprende dalle mancanti. Al secondo lancio, con `OFF_MAX_TENTATIVI=5`, il catalogo è stato completato (60 prodotti).

### D4. Limitatore di frequenza semplice
Un piccolo oggetto che ricorda l'istante dell'ultima richiesta per tipo e, prima della successiva, dorme quanto serve per rispettare l'intervallo minimo: 60/10 = 6 s per le ricerche, 60/15 = 4 s per i prodotti, più un margine configurabile. Su HTTP 429/503: attesa crescente e al massimo N tentativi (configurabile).
Il tempo e il client HTTP sono iniettabili: nei test si usano un orologio finto e `httpx.MockTransport`, quindi niente rete e niente attese reali.
*Alternativa scartata*: librerie di rate limiting. Non servono per poche richieste e uscirebbero dallo stack.

### D5. Verificabilità degli allergeni
`allergeni_verificabili = 1` se `states_tags` contiene `en:ingredients-completed`, altrimenti `0`. Calcolato una volta in acquisizione e salvato. Motivo: in Open Food Facts una lista `allergens_tags` vuota non distingue "nessun allergene" da "dato non inserito"; senza questo controllo si restituirebbe `assente` quando il dato manca, violando la regola di `CLAUDE.md`.

### D6. Allergeni: nomi italiani UE → tag Open Food Facts
Tabella fissa nel codice con i 14 allergeni del Reg. UE 1169/2011:
glutine → `en:gluten`, crostacei → `en:crustaceans`, uova → `en:eggs`, pesce → `en:fish`, arachidi → `en:peanuts`, soia → `en:soybeans`, latte → `en:milk`, frutta a guscio → `en:nuts`, sedano → `en:celery`, senape → `en:mustard`, sesamo → `en:sesame-seeds`, anidride solforosa e solfiti → `en:sulphur-dioxide-and-sulphites`, lupini → `en:lupin`, molluschi → `en:molluscs`.
Normalizzazione: minuscole, spazi tagliati, accenti rimossi. Il modello deve passare questi nomi (li elenca la descrizione dello strumento). Un nome sconosciuto dà errore con l'elenco: meglio un errore esplicito che un `assente` sbagliato.
Questo rende `verifica_allergeni` interamente deterministico: il modello sceglie solo *quali* allergeni passare.

### D7. Ricerca per nome
Normalizzazione di query, nome e marca (minuscole, senza accenti); un prodotto corrisponde se **ogni** parola della query è contenuta in nome o marca. Filtro in Python sulle righe (al massimo poche centinaia), con l'eventuale filtro di categoria in SQL. Ordine dei risultati per nome.
Soglia "troppe corrispondenze" da configurazione (`CATALOGO_MAX_RISULTATI`, default 5).

### D8. Formato dei risultati
Gli strumenti restituiscono un `dict` serializzabile in JSON, che `fastmcp` espone come risultato strutturato:
```json
{
  "esito": "ok",
  "messaggio": "Trovato 1 prodotto.",
  "prodotti": [{"codice_a_barre": "...", "nome": "...", "marca": "...", "categoria": "yogurt",
                "nutriscore": "b", "valori_100g": {"energia_kcal": 95, "grassi": 3.1, "zuccheri": 4.0,
                "sale": 0.1, "proteine": 9.0}}],
  "avvertenza": "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."
}
```
`verifica_allergeni` restituisce `prodotto` (codice, nome, marca), `allergeni_verificabili` e `risultati`: lista di `{"allergene", "esito", "campo"}` con `campo` = `allergens_tags`, `traces_tags`, `allergens_tags+traces_tags` (per `assente`) o `null` (per `non verificabile`).
Il formato va riportato in `docs/contratti.md` (sezione strumenti dell'agente), perché lo leggeranno il grafo e l'Applicazione nel pannello strumenti.

### D9. Errori e log
In `server.py` ogni strumento è avvolto da una funzione che misura la durata, cattura le eccezioni impreviste (restituendo `esito: errore` con messaggio generico) e scrive una riga di log con `logging` su **stderr**:
`strumento=cerca_prodotto argomenti={"nome": "biscotti"} esito=troppi_risultati durata_ms=3`.
Su stdio lo standard output appartiene al protocollo MCP: scriverci rompe la comunicazione.

### D10. Configurazione
Variabili d'ambiente (con voci in `.env.example`): `CATALOGO_DB_PATH` (default `data/catalogo.db`), `OFF_USER_AGENT` (obbligatoria per lo script, es. `ProjectWorkLLM-TracciaC/0.1 (gruppo ITS)`), `OFF_MARGINE_SECONDI` (default 1), `OFF_MAX_TENTATIVI` (default 3), `CATALOGO_PRODOTTI_PER_CATEGORIA` (default 15), `CATALOGO_MAX_RISULTATI` (default 5).

### D11. Test
- `conftest.py` crea un catalogo SQLite temporaneo con prodotti scritti a mano che coprono: allergene presente, solo tracce, non verificabile, nomi simili, valori mancanti.
- Test della logica: chiamate dirette alle funzioni di `strumenti.py` e `allergeni.py`, uno per scenario delle spec.
- Test MCP: client `fastmcp` in memoria collegato all'oggetto server (`Client(mcp)`), eseguito con `asyncio.run` dentro test sincroni, per non aggiungere plugin; verifica elenco strumenti, una chiamata per strumento e il log su stderr.
- Test acquisizione: `httpx.MockTransport` con risposte JSON finte e orologio finto; verifica User-Agent, intervalli, gestione 429, upsert senza duplicati, uscita senza richieste se il catalogo è completo.
- Le API esatte di `fastmcp` (decoratore, client in memoria, forma del risultato) si verificano sulla documentazione ufficiale prima di scrivere il codice.

## Risks / Trade-offs

- [Le ricerche per categoria restituiscono pochi prodotti italiani o tag diversi da quelli previsti] → mappa delle categorie configurabile, `page_size` più ampio e seconda pagina se serve; il riepilogo finale mostra subito i conteggi.
- [Nel catalogo mancano i prodotti utili ai casi di prova (es. biscotti con frutta a guscio)] → `codici_extra.txt` per aggiungere codici scelti a mano; un task dedicato controlla la copertura dopo il primo lancio.
- [`traces_tags` vuoto anche quando le tracce ci sono ma non sono state inserite] → l'esito `assente` è relativo ai dati disponibili; l'avvertenza di verificare l'etichetta è sempre presente e il limite va nel rapporto di valutazione.
- [Il modello passa nomi di allergeni diversi da quelli attesi, es. "noci"] → la descrizione dello strumento elenca i nomi validi e l'errore restituisce l'elenco, così il modello può correggersi al passo successivo. Eventuali sinonimi si aggiungono dopo, in base ai casi di prova.
- [Lo script viene lanciato più volte da più persone dallo stesso IP] → se il catalogo è completo lo script non fa richieste; il README dirà di lanciarlo una volta e condividere il file se serve.
- [Il file del catalogo non è versionato, quindi su una macchina nuova manca] → lo strumento restituisce un errore esplicito "catalogo non disponibile"; il README (change successivi) descrive il comando per generarlo.

## Migration Plan

Non applicabile: è il primo codice di `agente/`. Il contratto 3 in `docs/contratti.md` va aggiornato con lo schema di D2 e il formato di D8, con merge su `dev` e avviso al gruppo.

## Open Questions

- Tag esatti di Open Food Facts per le quattro categorie: si fissano al primo lancio dello script, senza cambiare spec o design.
- Eventuali sinonimi dei nomi degli allergeni (es. "noci" → frutta a guscio): si decidono guardando i casi di prova del grafo.
