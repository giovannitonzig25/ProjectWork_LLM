# Design

## Context

- `cerca_con_traccia()` (`retrieval/rag/ricerca.py`) segue questa sequenza: validazione, controlli sulla collezione, eventuale riscrittura, embedding, una `query_points` per query, eventuale fusione RRF (`fondi`), eventuale reranking (`rerank`), nota (`componi_nota`). In `base` la ricerca chiede a Qdrant `limit=k`; nelle altre modalità chiede `max(RICERCA_CANDIDATI, k)` candidati per query.
- Il `punteggio` di un passaggio è sempre la similarità coseno: in `riscrittura` ed `entrambe` è il massimo tra le query (`punteggio_rrf` è a parte).
- Lo strumento MCP (`rag/server_mcp.py`, `adatta`) accorcia il testo e aggiunge alla `nota` esistente le parti sulla troncatura e sull'estrazione degradata.
- I punteggi misurati in modalità `base`, testo arricchito, k = 5, senza soglie (`valutazione/risultati/2026-12-14_1436_…_mod-base_k5.jsonl`, `docs/retrieval.md` §6, §9.5):

| Gruppo | Punteggi |
|---|---|
| prima fonte pertinente, domande trovate | 0,742 – 0,816 |
| fonti pertinenti in posizioni successive | da 0,737 |
| fonte pertinente con filtro per direttiva (girovita dir. 1, zuccheri dir. 6, §6) | 0,709 · 0,723 (misurati sulla collezione senza arricchimento: da rimisurare) |
| punteggio migliore, domande senza risposta | 0,698 (tiramisù) · 0,701 (carne coltivata, k = 3) · 0,719 (olio) |
| punteggio migliore, digiuno (con risposta, dir. 11) | 0,732 |
| primi 5 delle domande mancate (alcol, girovita) | 0,666 – 0,729 |

- In `riscrittura` le query generate, brevi, hanno punteggi diversi: la fonte dell'alcol arriva a 0,850 e alcuni candidati del girovita scendono a 0,587.
- `dati/chunk.jsonl` (scritto da `python -m rag.ingestion --solo-analisi`) contiene il testo degli 811 chunk e serve a verificare, senza ricerche, che un argomento non compare nel corpus.

## Goals / Non-Goals

**Goals:**
- un solo punto del codice in cui si applicano le soglie, uguale in tutte le modalità;
- soglie scelte con un criterio scritto qui, prima di raccogliere i dati nuovi, e ricalcolabili con un comando senza servizi;
- comportamento di prima riproducibile con le soglie a 0 (non regressione e confronti con le valutazioni passate).

**Non-Goals:**
- separare in modo affidabile le domande con risposta da quelle senza: i dati dicono che lo score non basta (§6, §8.3); la soglia toglie solo i casi netti e segnala quelli incerti;
- calibrare le soglie per le modalità avanzate;
- cambiare il prompt o il codice dell'agente.

## Decisions

### D1. Soglie sulla similarità coseno, non su RRF o reranker
Le due soglie si confrontano con `punteggio`, che ha lo stesso significato in tutte le modalità ed è quello calibrato.
- *Alternativa: soglia su `punteggio_rrf`.* Scartata: dipende dal rango e dal numero di query, non dalla somiglianza; un passaggio primo in una sola lista ha sempre 1/61.
- *Alternativa: affidarsi all'astensione del reranker.* Scartata come unico meccanismo: nelle prove non si è mai astenuto (§10.4). Resta in aggiunta alle soglie.

### D2. Un solo punto di applicazione: dopo la fusione, prima del reranking
In `cerca_con_traccia()`, subito dopo aver ottenuto `candidati` (lista di `base` oppure fusione RRF), si tengono solo quelli con `punteggio >= soglia_bassa`, e si conta quanti ne sono esclusi. Poi:
- se non resta nulla e prima c'erano candidati → `nessun_risultato` per soglia (D4), senza chiamare il reranker;
- se non c'erano candidati già prima → il `nessun_risultato` di oggi (nessun passaggio trovato), invariato;
- altrimenti il reranking (se attivo) riceve solo i candidati ammessi, e il taglio a k resta quello di oggi.

In `base` la `query_points` resta con `limit=k`: le soglie possono solo togliere, quindi l'ordine e i punteggi dei passaggi rimasti non cambiano, e con le soglie a 0 il risultato coincide con quello di oggi.
- *Alternativa: `score_threshold` di Qdrant nella `query_points`.* Scartata: in `riscrittura` la soglia deve valere sul massimo tra le query, dopo la fusione; filtrare in Python è un solo punto, uguale in tutte le modalità, e si prova con il client Qdrant finto dei test.
- *Alternativa: soglia prima della fusione, lista per lista.* Scartata: cambierebbe i ranghi usati dall'RRF e quindi l'ordine anche dei passaggi sopra soglia.

### D3. Affidabilità a due fasce sui passaggi finali
Dopo il taglio a k (e l'eventuale reranking) ogni passaggio riceve `affidabilita = "alta" if punteggio >= soglia_alta else "media"`. Il campo si aggiunge dopo `punteggio`; l'ordine dei passaggi non cambia. Nomi e valori sono quelli già annunciati nel contratto 1 e attesi dal prompt dell'agente.

### D4. Messaggio della lista vuota e nota
- Lista vuota per soglia: `{"esito": "nessun_risultato", "messaggio": "Nessun passaggio raggiunge la soglia di pertinenza (0.70): le linee guida non offrono evidenze sufficienti per questa domanda.", "passaggi": [], "nota": …}`, senza `codice`. Con un filtro attivo il messaggio nomina anche il filtro, come oggi.
- `componi_nota()` (`rag/avanzata.py`) riceve gli id `media` e aggiunge, dopo la riduzione di k e i ripieghi, «Affidabilità media (punteggio sotto 0.74, da verificare sulla fonte) per i passaggi: d5-s4-c5, d5-s4-c7.». Lo strumento MCP la conserva e aggiunge dopo troncatura e degrado, come oggi (`adatta`).
- La riga di log e la traccia aggiungono `esclusi_soglia` (numero di candidati esclusi) e le due soglie.

### D5. Configurazione
- `RICERCA_SOGLIA_BASSA`, `RICERCA_SOGLIA_ALTA`: decimali con il punto, da 0 a 1, `bassa <= alta`, validati in `carica()` come le altre variabili, con `ConfigurazioneNonValida` che nomina la variabile. Una virgola decimale ha un messaggio dedicato, perché in italiano è l'errore più probabile.
- Default = valori scelti in D6, scritti in `configurazione.py` con un commento che rimanda a `docs/retrieval.md` §11.
- 0 e 0 disattivano le soglie: tutti i passaggi passano e sono `alta`.

### D6. Criterio di calibrazione (fissato prima dei dati nuovi)
**Dati**: una valutazione in modalità `base`, k = 5, soglie a 0, sui tre file di domande (`domande.json`, `domande_composte.json`, `domande_soglie.json`). Le valutazioni passate non bastano: non hanno le domande nuove né i filtri.

**Griglia**: valori da 0,60 a 0,80 con passo 0,01.

**Soglia bassa**: il valore **più alto** della griglia che **non fa perdere nessuna fonte attesa già trovata** nei primi k: per le domande semplici e filtrate la prima fonte pertinente; per le composte ogni fonte coperta. A parità, conta il numero di liste vuote corrette (domande senza risposta il cui punteggio migliore è sotto la soglia).
- Una domanda con risposta ma senza fonte nei primi k (ad es. alcol in `base`) non vincola la soglia: in quel caso la ricerca restituisce comunque passaggi sbagliati, e una lista vuota è un'astensione corretta per l'agente, non una perdita. Nella tabella però si contano a parte come «liste vuote con risposta nel corpus».

**Soglia alta**: il valore **più basso** della griglia **maggiore del punteggio migliore di ogni domanda senza risposta**, così nessun passaggio di una domanda senza risposta è `alta`. Se risulta minore della bassa, vale la bassa. La tabella riporta quante fonti attese finiscono in `media`: è il costo della scelta.

**Previsione sui dati di oggi**: bassa 0,70 (vincolata dal girovita filtrato, 0,709, da rimisurare), alta 0,72 (sopra lo 0,719 dell'olio). Le domande nuove possono spostare i valori; si adotta quello che dice il criterio, e la differenza dalla previsione si scrive nel §11.

- *Alternativa: soglia bassa a metà tra i due gruppi.* Scartata: con un margine di 0,02 è arbitraria e fa perdere fonti trovate con il filtro.
- *Alternativa: ottimizzare F1 o accuratezza su tutte le coppie.* Scartata: con 6–8 domande senza risposta sarebbe un adattamento ai dati senza valore, e non si spiega alla lavagna. Il criterio a vincoli si giustifica in una frase: «non perdere mai una fonte trovata; non chiamare mai alta un passaggio di una domanda senza risposta».

### D7. Comando di calibrazione (`rag/calibrazione.py`)
`python -m rag.calibrazione FILE.jsonl [FILE.jsonl ...] [--uscita FILE.md]`, senza servizi:
- legge le righe con `rag.confronto.leggi()` (che completa i file vecchi) e rifiuta i file con soglie diverse da 0 o modalità diversa da `base`;
- per ogni valore della griglia calcola: fonti perse, liste vuote corrette, liste vuote con risposta nel corpus, fonti attese in `alta` e in `media` (per la alta);
- applica D6 e scrive una tabella Markdown con le righe vicine ai valori scelti, più la riga della coppia scelta. Scrive in `valutazione/risultati/calibrazione_<data>.md`.

Calcolare dai JSONL è esatto per `base`: le soglie possono solo togliere passaggi dai primi k e non cambiano l'ordine (D2).

### D8. File `valutazione/domande_soglie.json`
Formato di `domande.json`, con in più `direttiva_filtro` facoltativo:
- almeno 5 domande **senza risposta**, nel tema dell'alimentazione ma non trattate dal documento (carne coltivata, più altre scelte con lo stesso metodo). L'assenza si verifica **prima di qualsiasi ricerca** cercando in `dati/chunk.jsonl` le parole chiave e i sinonimi; i termini cercati vanno nella `nota` del file;
- la domanda sul **digiuno** (con risposta: dir. 11, pp. 192–193, verificata da Alberto il 14/12);
- **girovita** con filtro sulla direttiva 1 e **zuccheri OMS** con filtro sulla direttiva 6, le stesse domande e fonti di `domande.json` con un id diverso, per misurare i punteggi con il filtro come li usa l'agente.

La valutazione passa `direttiva_filtro` a `cerca_con_traccia()` e lo scrive nella riga; Hit@k e MRR@k di `domande.json` non cambiano, perché sono calcolati su quel file.

### D9. Valutazione
- Intestazione: le due soglie al posto di «nessuna soglia»; filtro per direttiva «per domanda» se un file lo usa.
- JSONL: `soglia_bassa`, `soglia_alta`, `direttiva_filtro` per riga e `affidabilita` per passaggio. `rag.confronto` tratta i file vecchi come soglie 0.
- Nome del file: si aggiunge `_soglie-<bassa>-<alta>` quando non sono entrambe 0, così valutazioni con e senza soglie non si sovrascrivono e quelle senza soglie mantengono il nome di oggi.

### D10. Test offline
Con il client Qdrant e l'embedder finti di `tests/finti.py`:
- configurazione (default, valori non validi, virgola, invertite);
- esclusione, uguaglianza alla soglia, lista vuota per soglia e collezione vuota, affidabilità, nota, soglie a 0 (stesso risultato di prima);
- reranking che riceve solo i candidati ammessi e non viene chiamato se non resta nulla;
- strumento MCP (ordine della nota, `nessun_risultato`, schema invariato, descrizione);
- valutazione (filtro per domanda, soglie nel JSONL e nel nome);
- calibrazione (fonte persa, lista vuota corretta, rifiuto dei file con soglie, ripetibilità).

## Risks / Trade-offs

- [Poche domande: le soglie si adattano ai dati] → criterio a vincoli scritto prima (D6), domande nuove in un file separato, limite dichiarato nel §11 con i numeri.
- [I punteggi dipendono dal modello di embedding, dall'arricchimento e dal prefisso] → le soglie valgono per la collezione del §8.4. Chi cambia uno di questi rifà la calibrazione (README e `.env.example` lo dicono).
- [Le modalità avanzate hanno punteggi diversi (§10.3)] → le soglie restano attive anche lì, ma sono calibrate su `base`. Il limite è dichiarato; la modalità del compose resta `base`.
- [Domanda breve o con parole diverse da quelle del testo: punteggi più bassi anche con risposta] → la soglia bassa è vincolata dalle fonti trovate con filtro, che sono le più basse misurate. Una lista vuota in questi casi porta l'agente ad astenersi, che è l'errore meno grave (Spec §4.5).
- [Domanda senza risposta sopra la soglia bassa (olio, carne coltivata)] → i passaggi arrivano come `media` con la nota; l'agente deve ancora giudicare se rispondono. Il caso di prova «senza evidenze» resta coperto dal prompt.
- [Il comportamento dell'agente cambia senza modifiche al suo codice] → cambi solo additivi, già previsti dal contratto 1. Prima del merge su `dev`: messaggio ad Alberto e una prova reale del caso «senza evidenze» e di quello sulle porzioni dal sistema integrato.

## Migration Plan

1. Archiviare prima `rag-advanced-retrieval`: le spec delta di questo change partono dal suo testo.
2. Implementare su `feature/rag-soglie` (da `feature/rag-readme`), poi merge in `feature/rag`.
3. Avvisare Alberto (contratto 1: `affidabilita`, nuova causa di `nessun_risultato`, nota) e riunire in `feature/integrazione`.
4. **Rollback**: `RICERCA_SOGLIA_BASSA=0` e `RICERCA_SOGLIA_ALTA=0` nell'ambiente dell'agente, senza cambiare codice.

## Open Questions

- Valori finali delle soglie: li decide il criterio D6 sui dati raccolti nel task 4. La previsione è 0,70 / 0,72.
