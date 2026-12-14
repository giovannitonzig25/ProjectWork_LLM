# Design

## Context

Motivazione e perimetro sono in `proposal.md`, i requisiti in `specs/`. Qui c'è solo ciò che serve a spiegare il *come*.

**Repository.** Su `dev` e su `feature/rag` ci sono solo `CLAUDE.md`, `README.md` e `docs/contratti.md`. Il lavoro degli altri sta su branch non ancora integrati:
- `feature/agente`: grafo, server MCP `prodotti`, Dockerfile dell'agente con contesto di build alla radice, «per poter includere anche retrieval/ in futuro».
- `feature/app`: `docker-compose.yml` con il servizio `qdrant` (`qdrant/qdrant:v1.20.3`, porta 6333, volume `qdrant_dati`).
- `feature/setup-openspec`: configurazione OpenSpec.

Convenzioni osservate nelle altre parti, che si riprendono:
- identificatori in italiano;
- configurazione in una dataclass letta da `os.environ` con valori di default;
- comandi lanciati dalla cartella della parte;
- `README.md` per parte e diario in `docs/<parte>.md`;
- test con oggetti finti in `tests/finti.py`;
- risultati dei casi salvati in Markdown e JSONL nella repository;
- risultati degli strumenti con `esito` e `messaggio`.

**Cosa si aspetta l'agente** (`feature/agente`, codice letto e non modificato):
- `grafo.py` legge dal risultato di `cerca_linee_guida` la lista `passaggi`, ogni elemento con `id`, e usa `esito` per il log.
- `citazioni.py` riconosce `[id]` con la regex `\[([^\[\]\s,]+(?:\s*,\s*[^\[\]\s,]+)*)\](?!\()`. Il formato `d7-s3-c2` è stato provato con questa regex: viene estratto anche in forma multipla (`[d7-s1-c2, d12-s10-c3]`), mentre i link Markdown sono ignorati.
- Le fonti mostrate sotto la risposta usano `documento`, `direttiva`, `sezione` e `pagina`.

**Il PDF**, ispezionato con `pdftotext` perché PyMuPDF non è ancora installato:
- 231 pagine fisiche. La pagina stampata è sempre la fisica meno 1 (verificato su 202 pagine che riportano il numero). Il numero stampato è l'ultima riga della pagina; non ci sono intestazioni ricorrenti.
- Le 13 direttive iniziano alle pagine fisiche 22, 40, 52, 62, 76, 92, 102, 112, 126, 146, 184, 204 e 224, sempre dopo una pagina vuota. Il testo finisce a pagina fisica 230.
- Pagine da escludere:
  - fisiche 2–18: frontespizio, autori, indice, Presentazione, Preface, Introduzione;
  - separatrici dei gruppi (20, 38, 74, 124), con una sola riga di titolo;
  - pagine vuote.
- **Titoli di sezione in linea col testo** («1. Abbiamo bisogno del sale? Sia il sapore…»): non bastano gli a capo per riconoscerli.
- **Glifi anomali** nei titoli e nel testo:
  - cifre sostituite: `ϰ` al posto di 4 nel titolo della direttiva 4, `ϭ` al posto di 1;
  - `͘` (U+0358) al posto del punto;
  - `Ͳ` e `\x03` nelle didascalie;
  - punti elenco estratti come `\x9f` (81 volte) o come caratteri privati;
  - testo con caratteri raddoppiati nelle figure («IIMMCC==ppeessoo»).
- 52 parole spezzate con trattino a fine riga, alcune a cavallo di pagina con il numero di pagina in mezzo («fun-», «21», «zione»).
- La direttiva 10 contiene parti numerate («1. LE ETA' DELLA DONNA», «2. LE ETA' DELLA CRESCITA») che un'espressione regolare ingenua scambierebbe per direttive.
- Le tabelle semplici si leggono (es. Tab. 7.1); quelle delle porzioni (Tab. 9.1–9.3, pagine fisiche 131–141) escono frammentate.

**Lez. 7** fissa:
- pipeline in sei passi ispezionabili, ingestion come script separato;
- stesso modello per documenti e domande, registrato nei metadati della collezione, con cambio bloccato;
- ID stabili con upsert (strategia A) e attenzione ai chunk eliminati;
- filtro durante la ricerca e indice sul payload;
- test con embedder finto e Qdrant in memoria;
- valutazione con 8 + 2 domande e top-k = 5.

## Goals / Non-Goals

**Goals:**
- Ogni passo (estrazione, pulizia, struttura, chunk) produce un risultato ispezionabile prima di embedding e Qdrant. Con `--solo-analisi` si verifica tutto senza servizi.
- Moduli piccoli, uno per passo, spiegabili alla lavagna. La ricerca è una funzione pura rispetto ai servizi, che riceve embedder e client: è la stessa funzione che il futuro server MCP avvolgerà.
- Comportamento determinato dal codice (struttura, ID, filtri, limiti), mai da un modello generativo.

**Non-Goals:**
- Riconoscimento automatico generale delle tabelle o OCR; parser «universale» di PDF (il parser è scritto per *questo* documento).
- Testo arricchito per l'embedding (es. titolo e sezione davanti al chunk, Lez. 7 esercizio 2B), soglie, riscrittura della domanda: saranno change successivi, misurati con la stessa valutazione.
- Modifiche a `docker-compose.yml`, `agente/` o `app/`.

## Decisions

### D1. Struttura: pacchetto `rag` dentro `retrieval/`, comandi dalla cartella della parte
```
retrieval/
  rag/
    configurazione.py   variabili d'ambiente → dataclass
    estrazione.py       PDF → righe con pagina, font e posizione (unico modulo che usa PyMuPDF)
    struttura.py        pulizia, esclusioni, direttive e sezioni → blocchi di testo con pagina
    chunking.py         sezioni → chunk con metadati e ID
    embedding.py        client compatibile OpenAI, a lotti, con prefissi
    indice.py           Qdrant: collezione, metadati, upsert, pulizia degli obsoleti
    ingestion.py        comando: python -m rag.ingestion [--solo-analisi] [--ricrea]
    ricerca.py          cerca(query, direttiva, k) + comando: python -m rag.ricerca
    valutazione.py      comando: python -m rag.valutazione
  config/esclusioni.json       aree tabellari compromesse o degradate (D6)
  valutazione/domande.json     domande con fonte attesa
  valutazione/risultati/       tabelle prodotte (versionate)
  tests/                       test senza servizi, finti.py
  dati/                        PDF e chunk.jsonl (ignorati da Git)
  README.md  requirements.txt  .gitignore
```
- I comandi seguono la forma della Lez. 7 (`python -m rag.ricerca`) e si lanciano da `retrieval/`, come l'agente fa da `agente/`.
- Il futuro server MCP sarà un modulo `rag/server_mcp.py` e si aggiungerà a `agente/config/mcp_server.json` con `cwd` su `retrieval/`.
- *Alternativa scartata*: moduli piatti in `retrieval/`. Rischio di nomi in conflitto (`configurazione`, `ricerca`) e nessun nome di pacchetto da citare nei comandi.

### D2. Estrazione con PyMuPDF, in modalità `dict`
Si usa `page.get_text("dict")`, che restituisce blocchi, righe e span con testo, font, flag (grassetto) e coordinate.
- Le coordinate servono per le esclusioni di area (D6). Il grassetto e la dimensione del font servono a riconoscere i titoli in linea col testo (D4).
- `estrazione.py` restituisce righe semplici (pagina fisica, testo, grassetto sì/no, dimensione, bbox): il resto del codice non dipende da PyMuPDF e si testa con righe costruite a mano.
- *Alternative*:
  - `pdftotext`: è quello usato per l'ispezione, ma non dà né font né coordinate e richiede un eseguibile esterno;
  - `pypdf`: stesso limite sui font;
  - `pdfplumber`: tabelle migliori, ma più lento, e la baseline non estrae le tabelle.
- PyMuPDF è una libreria nuova per lo stack: va segnalata al gruppo (CLAUDE.md, Stack).
- Il **primo task** verifica le API sul PDF reale prima di scrivere il parser: flag del grassetto sui titoli, testo di `ϰ`, `͘` e `\x9f`, coordinate delle tabelle.

### D3. Direttive: titoli noti e controllo di completezza
- I 13 titoli dell'indice (pagina fisica 10) sono una costante nel codice, con il numero. Sono dati del documento, non configurazione.
- Una direttiva inizia sulla prima riga di una pagina che, dopo la normalizzazione dei glifi, corrisponde a `<n>. <TITOLO>` (confronto senza maiuscole, accenti e punteggiatura finale). Finisce dove inizia la successiva; la 13 finisce all'ultima pagina con testo.
- **Fail-fast**: servono 13 direttive trovate, una per numero e in ordine, altrimenti l'ingestion si ferma (spec «Riconoscimento delle 13 direttive»). In questo modo i «2.» interni alla direttiva 10 non possono essere scambiati per una direttiva, perché non corrispondono a un titolo noto.
- *Alternativa scartata*: pagine di inizio scritte in configurazione. Più semplice, ma non rileva un PDF diverso e non dimostra che il parser «riconosce» la struttura.

### D4. Sezioni: titoli riconosciuti dal font, con verifica sui casi noti
Una riga apre una sezione se inizia con un tratto in grassetto e corrisponde a uno di tre schemi:
- `COME COMPORTARSI`;
- un numero seguito da punto e titolo (`1. Abbiamo bisogno del sale?`), anche con glifi normalizzati;
- un titolo tutto maiuscolo, cioè i riquadri (`FALSE CREDENZE…`, `I VARI TIPI DI SALE…`) e le parti della direttiva 10.

*Aggiornamento dopo il task 1.2*: l'ispezione ha mostrato che i titoli sono righe a sé, interamente in grassetto, e che esistono anche sottotitoli in minuscolo con lo stesso ruolo (es. «Lattanti»). La regola adottata è quindi: riga interamente in grassetto, a sinistra (x < 90), corpo ≥ 10,5 pt, iniziale maiuscola o cifra, senza colonne staccate, esclusi didascalie e intestazioni di tabella; «COME COMPORTARSI» è sempre un titolo. I dettagli sono in `docs/retrieval.md` §1.

Il titolo della sezione è solo la parte in grassetto, non il resto della riga. `sezione` è il titolo più vicino; `numero_sezione` è l'ordinale nella direttiva, a partire da 1.

Se il task 1 mostra che il grassetto non distingue i titoli, si ripiega sulle sole espressioni regolari, con l'elenco dei titoli attesi per due direttive come test. È una deviazione da documentare in `docs/retrieval.md`.

Il testo prima del primo titolo (il titolo della direttiva) non forma una sezione a sé.

*Alternativa scartata*: sezioni come blocchi di lunghezza fissa. Si perde il metadato «sezione» richiesto dalla Spec §4.2.

### D5. Pulizia
In ordine, su ogni pagina e poi sul testo concatenato della direttiva:
1. Si eliminano le pagine vuote e le separatrici dei gruppi (una sola riga uguale a un titolo di gruppo noto).
2. Si toglie il numero di pagina: l'ultima riga, se è solo un numero uguale a pagina fisica − 1. Se manca, la pagina stampata si calcola comunque con l'offset 1, che è stato verificato.
3. Si normalizzano i glifi con una tabella esplicita (`ϰ`→`4`, `ϭ`→`1`, `͘`→`.`, `Ͳ`→`-`, `\x03`→niente, `\x9f` e i punti elenco privati→`• `) e si comprimono gli spazi.
4. Le parole spezzate si ricompongono: trattino a fine riga seguito da lettera minuscola a inizio della riga successiva, anche sulla pagina dopo. Dopo il passo 2 il numero di pagina non è più in mezzo.
   - *Limite noto*: un trattino «vero» a fine riga (es. «anti-infiammatorio») viene unito. È raro e va documentato.
5. Il testo con caratteri raddoppiati non si corregge: rende il chunk `degradata` (D6).

Il testo così pulito è il `testo` del payload, senza riformulazioni. Il prefisso per l'embedding non ne fa parte.

### D6. Tabelle: elenco curato di aree, deciso leggendo il PDF
- `retrieval/config/esclusioni.json` elenca le aree tabellari problematiche, una voce ciascuna: pagina fisica, intervallo verticale `y0–y1` misurato con PyMuPDF, etichetta («Tabella 9.1»), decisione (`escludi`, `degradata` oppure `tabella` per le tabelle leggibili, così anche il loro corpo ha `contiene_tabella`) e motivo.
- Le righe con il centro nell'area vengono tolte (`escludi`) o tenute e marcate (`degradata`). Il resto della pagina resta, come chiede l'utente.
- Il riepilogo dell'ingestion stampa ogni esclusione.
- `contiene_tabella` è vero se il chunk contiene una didascalia `Tabella N.M` o righe di un'area elencata.
- `qualita_estrazione` vale `degradata` se il chunk contiene righe di un'area `degradata` o una sequenza di caratteri raddoppiati; altrimenti `buona`.
- L'elenco si compila in un task dedicato, guardando ogni pagina con «Tabella». Il criterio di esclusione è quello deciso: si escludono le tabelle illeggibili o in cui si sono perse le associazioni tra riga, colonna e valore.
- *Alternative scartate*:
  - `page.find_tables()` di PyMuPDF: comportamento da verificare su questo PDF e più difficile da spiegare;
  - trascrizione manuale: fuori perimetro per decisione.
  L'elenco curato è esplicito, rivedibile e testabile.

### D7. Chunking
Strategia `sezione` (default):
- una sezione di al massimo `CHUNK_DIMENSIONE` caratteri diventa un chunk;
- le sezioni più lunghe si dividono in paragrafi e poi in frasi, con divisione semplice su `.`, `?` o `!` seguiti da spazio e maiuscola, accumulate fino alla dimensione;
- ogni chunk successivo riparte con le ultime frasi intere del precedente, fino a `CHUNK_OVERLAP` caratteri;
- una frase più lunga della dimensione resta intera;
- i chunk sono costruiti per sezione, quindi non attraversano mai due sezioni né due direttive.

Strategia `finestra`: finestra fissa di caratteri con overlap, dentro la sezione. Serve solo per i confronti della Lez. 7.

**Motivazione della base 1200/200.** È la configurazione della valutazione reale della Lez. 7 con lo stesso modello.
- 1200 caratteri sono circa 250–300 token: ben sotto il contesto di nomic-embed (2048 token).
- Contengono una raccomandazione con la sua spiegazione; molte sezioni delle linee guida sono lunghe 1–3 pagine.
- 200 caratteri, circa due frasi, evitano di perdere un'informazione divisa a metà.
- Va verificata con la valutazione: un parametro per volta, nei change successivi.

`posizione` è l'ordine globale del chunk nel documento; `c<n>` nell'ID è l'ordinale nella sezione, a partire da 1. Per ogni chunk si conservano gli offset di inizio e fine nel testo della sezione: con la mappa offset → pagina costruita in D5 si ottengono `pagina`/`pagina_fine` e le pagine fisiche corrispondenti.

### D8. ID citabile e ID Qdrant
- ID citabile: `d{direttiva}-s{numero_sezione}-c{n}` (es. `d7-s3-c2`), deciso con l'utente. È breve, leggibile, non si confonde con «Tabella 7.3» né con i codici a barre, ed è compatibile con la regex dell'agente.
- ID Qdrant: `uuid5(NAMESPACE_RAG, f"{documento_id}|{versione_documento}|{id_citabile}")`, con un `NAMESPACE_RAG` costante nel codice. Qdrant accetta solo interi o UUID.
- Stesso PDF e stessa configurazione danno lo stesso parsing, quindi gli stessi ID: la riesecuzione fa upsert sugli stessi punti.
- *Alternativa scartata*: hash del testo. Resta stabile anche se il chunking cambia, ma non è citabile e non segue la Lez. 7 (fonte + posizione).

### D9. Punti obsoleti: impronta dell'esecuzione e pulizia dopo l'upsert
- Ogni punto ha nel payload `impronta`: un hash di SHA-256 del PDF, versione del parser (costante nel codice, da incrementare a ogni modifica del parsing), SHA-256 di `config/esclusioni.json`, strategia, dimensione e overlap.
- Dopo l'upsert di tutti i punti, e solo se l'upsert è riuscito, si eliminano quelli con `impronta` diversa dalla corrente. Se embedding o upsert falliscono, i punti precedenti restano e la collezione non viene mai cancellata o ricreata automaticamente (solo `--ricrea`, esplicito).
- Se cambia il chunking, un ID come `d7-s3-c2` può indicare un testo nuovo (upsert sullo stesso punto) o non esistere più (punto eliminato). Alla fine il conteggio è uguale al numero di chunk.
- *Alternativa*: ricostruzione completa a ogni esecuzione (Lez. 7, strategia B). È più semplice per un corpus piccolo, ma lascia la collezione assente o parziale mentre l'agente può interrogarla. Resta disponibile solo con `--ricrea` (D10).
- *Trade-off accettato*: tra l'upsert e la pulizia, per qualche secondo, coesistono vecchi e nuovi punti. Per un'ingestion manuale è accettabile.

### D10. Embedding e modello registrato
- Client `openai` (`client.embeddings.create(model=..., input=[...])`) verso LM Studio. È lo stesso endpoint `/v1/embeddings` della Lez. 7 e il client è già presente nell'immagine dell'agente tramite `langchain-openai`.
- *Alternativa scartata*: `OpenAIEmbeddings` di LangChain, un livello in più che con modelli non OpenAI richiede di disattivare il controllo della lunghezza in token.
- I lotti sono di `EMBEDDING_LOTTO` (32). La dimensione si legge dal primo vettore; ogni vettore diverso fa fallire l'ingestion.
- **Prefissi di nomic-embed-text-v1.5.** La scheda del modello prevede `search_document: ` per i documenti e `search_query: ` per le domande. Si leggono dalla configurazione (una stringa vuota li disattiva) e si registrano nella collezione. Sono parte della «configurazione coerente»: se si cambiano, si reindicizza.
- **Metadati della collezione** (Lez. 7 p. «Qdrant»): modello, dimensione, prefissi, documento e versione.
  - Ingestion: se modello o dimensione differiscono si ferma; `--ricrea` cancella e ricrea la collezione.
  - Ricerca: confronta il modello configurato con quello registrato prima di interrogare.
  - Il supporto dei metadati di collezione in `qdrant-client` e nel server `v1.20.3` (anche in modalità `:memory:`) si verifica nel task 1. In ripiego, gli stessi campi stanno nel payload di ogni punto e si leggono da un punto qualsiasi. Il comportamento resta quello della spec.

### D11. Qdrant
- Si crea la collezione con distanza `COSINE` e `size` pari alla dimensione rilevata. Si crea l'indice sul payload `direttiva` di tipo intero.
- Upsert a lotti; ricerca con `query_points` e `query_filter` (`must: direttiva == n`), cioè il filtro durante la ricerca della Lez. 7.
- I nomi esatti delle API si verificano sulla versione del client installata, senza inventarli (CLAUDE.md).
- Nei test si usa `QdrantClient(":memory:")`, con le stesse chiamate.
- **Sviluppo locale**: si usa il servizio `qdrant` del compose di `feature/app` quando arriva su `dev`. Fino ad allora c'è un container equivalente (`docker run -p 6333:6333 -v qdrant_dati:/qdrant/storage qdrant/qdrant:v1.20.3`), con stessa immagine e volume con nome.
- **Connettività**:
  - dall'host, `QDRANT_URL=http://localhost:6333` ed `EMBEDDING_BASE_URL=http://localhost:1234/v1`;
  - da un container, `http://qdrant:6333` e `http://host.docker.internal:1234/v1`.
  Gli indirizzi del container si fisseranno nell'`environment` del servizio `agente` con il change del server MCP, come il compose già fa per `LLM_BASE_URL`.

### D12. Ricerca: una funzione, errori come dati
- `cerca(query, direttiva=None, k=None, *, config, embedder, client) -> dict` valida gli argomenti, poi controlla collezione e modello, calcola l'embedding della domanda (con il prefisso per le domande) e interroga Qdrant. Restituisce il dizionario del contratto e non solleva eccezioni per gli errori previsti.
- Gli errori si classificano dalle eccezioni dei due client: connessione a Qdrant, collezione inesistente, connessione o modello di LM Studio.
- Ogni errore restituito ha anche un campo `codice` per i test e il log: `query_vuota`, `direttiva_non_valida`, `k_non_valido`, `collezione_assente`, `modello_incompatibile`, `qdrant_non_raggiungibile`, `embedding_non_raggiungibile`.
- Il server MCP futuro dovrà solo serializzare questo risultato.
- Una riga di log per chiamata, con argomenti, esito, numero di passaggi e durata (CLAUDE.md, Log).
- `testo` è il chunk intero. La dimensione del chunk ne limita già la lunghezza, quindi la troncatura del CLAUDE.md si aggiungerà solo se servirà nello strumento MCP.
- Sono escluse le soglie, la fascia di affidabilità e la deduplicazione dei chunk sovrapposti.

### D13. Configurazione
Le variabili sono documentate in `.env.example` (sezione Retrieval) e in `retrieval/README.md`, con i default nel codice:

| Variabile | Default |
|---|---|
| `CREA_PDF_PATH` | `dati/linee-guida-crea-2018.pdf` (relativo a `retrieval/`) |
| `QDRANT_URL` | `http://localhost:6333` |
| `QDRANT_COLLEZIONE` | `linee_guida_crea` |
| `EMBEDDING_BASE_URL` | `http://localhost:1234/v1` |
| `EMBEDDING_API_KEY` | `lm-studio` |
| `EMBEDDING_MODELLO` | `text-embedding-nomic-embed-text-v1.5` |
| `EMBEDDING_LOTTO` | `32` |
| `EMBEDDING_PREFISSO_DOCUMENTO` | `search_document: ` |
| `EMBEDDING_PREFISSO_DOMANDA` | `search_query: ` |
| `CHUNK_STRATEGIA` | `sezione` |
| `CHUNK_DIMENSIONE` | `1200` |
| `CHUNK_OVERLAP` | `200` |
| `RICERCA_K_DEFAULT` | `5` |
| `RICERCA_K_MAX` | `10` |

Come per l'agente, le variabili si leggono dall'ambiente; il README spiega come caricare `.env` da terminale. Non si aggiunge `python-dotenv` allo stack.

### D14. Payload e risultato (contratto 1)
- **Payload del punto**: tutti i metadati della spec di ingestion più `documento_id` (`crea-linee-guida-2018`), `impronta` e `strategia_chunk`.
- **Valori di `documento`**: «Linee guida per una sana alimentazione (CREA, revisione 2018)»; `versione_documento` vale `revisione 2018`.
- **Risultato**:
```json
{"esito": "ok", "messaggio": "Trovati 2 passaggi.", "nota": null,
 "passaggi": [{"id": "d7-s1-c1", "testo": "…", "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "COME COMPORTARSI",
   "pagina": 101, "pagina_fine": 101, "pagina_pdf": 102, "punteggio": 0.71,
   "contiene_tabella": false, "qualita_estrazione": "buona"}]}
```
- `direttiva` è un intero sia nel parametro sia nel risultato.
- `codice` compare solo con `esito` uguale a `errore`.
- **Da concordare con l'agente**: oggi le fonti che mostra sotto la risposta riportano `direttiva` (sarebbe «7») ma non `titolo_direttiva`. È un suggerimento da proporre, senza toccare il loro codice.
- Il formato va nel contratto 1 di `docs/contratti.md`, partendo dalla versione di `feature/agente`, che ha già fissato «server MCP separato in `retrieval/`», per non creare conflitti.

### D15. Valutazione
- `valutazione/domande.json` contiene almeno 8 domande con risposta e 2 senza. Per le domande con risposta: `id`, `domanda` (scritta senza copiare le parole del testo, Lez. 7), `direttiva_attesa`, `pagine_attese` (stampate) e una nota su dove si trova la risposta. Per quelle senza: la sola domanda.
- Le fonti attese si fissano **leggendo il PDF prima di eseguire qualsiasi ricerca**: lo si dichiara nel file e in `docs/retrieval.md`.
- `python -m rag.valutazione --k 5` scrive due file in `valutazione/risultati/` (data, ora e configurazione nel nome): una tabella Markdown e un JSONL completo.
- Pertinenza calcolata dal codice: direttiva uguale e pagine sovrapposte, come nella spec. Le osservazioni si scrivono a mano nella tabella dopo l'esecuzione.
- Le domande senza risposta mostrano che il punteggio da solo non basta: è la premessa delle soglie del change successivo.

### D16. Git e file condivisi
- `retrieval/.gitignore` ignora `dati/`, quindi PDF e `chunk.jsonl`. Si usa un file locale per non toccare il `.gitignore` della radice, che è condiviso.
- Si toccano due file condivisi, solo nelle parti del Retrieval: la sezione Retrieval di `.env.example` e il contratto 1 di `docs/contratti.md`. Le modifiche si segnalano al gruppo con PR su `dev`, come chiede il CLAUDE.md.

## Risks / Trade-offs

- [Il grassetto non distingue i titoli di sezione, o i titoli sono spezzati su più span] → Lo si verifica nel task 1 prima del parser. In ripiego si usano espressioni regolari, con i titoli attesi delle direttive 7 e 10 come test di regressione.
- [Glifi anomali diversi da quelli già visti] → Il riepilogo di `--solo-analisi` elenca i caratteri non comuni rimasti nel testo, così la tabella di normalizzazione si può completare.
- [Elenco delle aree tabellari incompleto o coordinate imprecise] → Le aree si scelgono guardando le pagine con «Tabella» una per una. Un test controlla che il testo leggibile della pagina sopravviva. I limiti restanti si scrivono in `docs/retrieval.md`.
- [Prefissi nomic non applicati da LM Studio o comportamento diverso dal previsto] → Sono configurabili e registrati; un confronto con e senza prefissi si può fare in un change successivo con la stessa valutazione.
- [Metadati di collezione non supportati dalla versione installata o in `:memory:`] → Ripiego sul payload dei punti (D10), con lo stesso comportamento osservabile.
- [L'ID citabile cambia significato quando cambia il chunking] → Accettato: gli ID valgono per una data `impronta`. L'agente verifica le citazioni solo sui risultati del turno, quindi non conserva ID tra un'ingestion e l'altra.
- [PyMuPDF nuova nello stack; wheel per Python 3.14 nell'immagine dell'agente] → La si segnala al gruppo. La compatibilità con 3.14 si verifica nel change del server MCP, quando il codice entra nell'immagine.
- [Tempi: la consegna è il 16/12] → Si procede per incrementi utilizzabili subito: l'analisi senza servizi, poi l'indice, poi la ricerca, poi la valutazione.

## Migration Plan

Non c'è nulla da migrare. Il rollback è l'eliminazione della collezione `linee_guida_crea`, che si ricostruisce con un comando. Il codice è tutto nuovo e confinato in `retrieval/`.

## Open Questions

- **Nome del branch.** Il CLAUDE.md di `feature/setup-openspec` usa `feature/retrieval` come branch della parte; tu lavori su `feature/rag`. Non cambia artefatti né task: va solo allineato col gruppo prima della PR.
- **Valore mostrato come «direttiva» nelle fonti dell'interfaccia** (numero o titolo): si decide con l'agente quando si integra il server MCP (D14).
