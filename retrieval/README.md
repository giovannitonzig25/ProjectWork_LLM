# Documenti e retrieval — `retrieval/`

Questa cartella contiene:
- l'ingestion delle *Linee guida per una sana alimentazione* (CREA, revisione 2018) in Qdrant;
- la ricerca semantica, usabile anche senza l'agente (change OpenSpec `rag-ingestion-baseline`, archiviato in `openspec/changes/archive/2026-12-13-rag-ingestion-baseline/`; spec in `openspec/specs/`);
- lo **strumento MCP `cerca_linee_guida`** per l'agente (change `rag-mcp-server`).

Scelte, limiti ed evidenze: [`docs/retrieval.md`](../docs/retrieval.md). Formato dei risultati: `docs/contratti.md`, contratto 1.

## Prerequisiti
- Python 3.12 o successivo (sviluppato con 3.13).
- Tutti i comandi si lanciano **dalla cartella `retrieval/`**.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Il documento
Il PDF non è in Git. Va scaricato dal sito del CREA (*Linee guida per una sana alimentazione*, revisione 2018; copia anche su EpiCentro ISS) e salvato come:

```
retrieval/dati/linee-guida-crea-2018.pdf
```

Si può usare un altro percorso con la variabile `CREA_PDF_PATH`.

## Configurazione
Le variabili d'ambiente sono descritte nella sezione Retrieval di `.env.example`, nella radice; i valori di default sono nel codice (`rag/configurazione.py`). Come per l'agente, si leggono dall'ambiente. Per caricare `.env` da terminale:

```bash
# Git Bash / Linux / macOS, dalla cartella retrieval/
set -a; source ../.env; set +a
```
```powershell
# PowerShell
Get-Content ..\.env | Where-Object { $_ -match '^\s*[^#].*=' } | ForEach-Object { $n,$v = $_ -split '=',2; Set-Item "env:$($n.Trim())" $v.Trim().Trim('"') }
```

## Servizi
- **Qdrant**: si usa il servizio `qdrant` del `docker-compose.yml` del progetto, senza duplicarlo. Dalla radice: `docker compose up -d qdrant`; API e dashboard su `http://localhost:6333`, dati nel volume `qdrant_dati`.
- **LM Studio**, sull'host: caricare `text-embedding-nomic-embed-text-v1.5`.

Gli indirizzi dei servizi dipendono da dove gira il processo:

| Variabile | Dall'host (ingestion, CLI, valutazione, prove) | Dal container dell'agente (server MCP) |
|---|---|---|
| `QDRANT_URL` | `http://localhost:6333` (default) | `http://qdrant:6333` |
| `EMBEDDING_BASE_URL` | `http://localhost:1234/v1` (default) | `http://host.docker.internal:1234/v1` |

## Comandi
```bash
python -m rag.ingestion --solo-analisi   # struttura e chunk senza servizi: riepilogo + dati/chunk.jsonl
python -m rag.ingestion                  # + embedding e indicizzazione in Qdrant (~15 min su CPU)
python -m rag.ingestion --ricrea         # ricrea la collezione (es. cambio del modello di embedding)
python -m rag.ingestion --solo-indici    # crea gli indici di payload mancanti, senza PDF né embedding

python -m rag.ricerca "Quanto sale al giorno?" --direttiva 7 --k 3   # ricerca leggibile
python -m rag.ricerca "Quanto sale al giorno?" --json                # risultato del contratto 1
python -m rag.ricerca "Quanto sale al giorno?" --direttiva 7 --tabella si   # solo chunk con tabella (no = senza)

python -m rag.server_mcp                 # server MCP stdio (lo avvia il client MCP dell'agente, non si usa a mano)

python -m rag.valutazione --k 5          # tabella e JSONL in valutazione/risultati/
python -m rag.confronto A.jsonl B.jsonl [--uscita confronto.md]      # confronto di due valutazioni, senza servizi
python -m rag.calibrazione A.jsonl [B.jsonl ...] [--uscita FILE.md]  # soglie dai risultati di una valutazione senza soglie, senza servizi

pytest                                    # test senza servizi (quelli sul PDF reale si saltano se manca)
```

- L'ingestion è **idempotente**: a parità di PDF e configurazione, rieseguirla lascia lo stesso numero di punti con gli stessi ID.
- Se cambiano PDF, parser, esclusioni o chunking, i punti vecchi si rimuovono **dopo** che i nuovi sono stati scritti.
- In caso di errore la collezione non viene mai cancellata né ricreata: solo `--ricrea` lo fa.
- Durante la scrittura la collezione è segnata `in_aggiornamento` e la ricerca la rifiuta (`collezione_in_aggiornamento`). Se un'ingestion si interrompe a metà, si riesegue fino in fondo.
- `EMBEDDING_ARRICCHIMENTO=titoli`, il **default**, mette numero e titolo della direttiva e titolo della sezione davanti al testo inviato all'embedder. Con `nessuno` si riproduce la baseline (`docs/retrieval.md` §7 e §8.4). Il testo restituito resta quello originale. Il valore si cambia rieseguendo `python -m rag.ingestion`, che aggiorna i punti con upsert senza `--ricrea`. La valutazione si rifiuta di partire se l'arricchimento configurato è diverso da quello della collezione.
- `--tabella` filtra su `contiene_tabella`, un dato strutturale: non indica che il chunk sia affidabile (vedi `qualita_estrazione`).

## Server MCP per l'agente
- **Server** `linee_guida` (FastMCP 3.4.11, stdio), con un solo strumento: `cerca_linee_guida(query, direttiva=None, k=None)`. Formato del risultato ed errori: `docs/contratti.md`, contratto 1.
- **Riusa `cerca()`**: il risultato è lo stesso della CLI con `--json`. Cambia solo il `testo`, accorciato a `RICERCA_TESTO_MAX` caratteri (default 800), e la `nota` lo dichiara.
- **Avvio**: dalla cartella `retrieval/` con `python -m rag.server_mcp`. Nel container lo avvia l'agente, tramite la voce `linee_guida` di `agente/config/mcp_server.json` con `cwd` sulla cartella `retrieval/`.
- **Log**: una riga per chiamata su stderr; lo stdout appartiene al protocollo MCP.
- **Dipendenze**: non importa PyMuPDF né il PDF, che servono solo all'ingestion.

## Modalità di ricerca avanzate
Change OpenSpec `rag-advanced-retrieval` (Lez. 8, esercizio 3). La modalità si sceglie con `RICERCA_MODALITA` e vale per la CLI, il server MCP e la valutazione. Non è un argomento dello strumento, il cui schema non cambia.

| `RICERCA_MODALITA` | Cosa fa | Chiamate al modello generativo |
|---|---|---|
| `base` (default) | la ricerca vettoriale di sempre, con risultati identici a prima del change | 0 |
| `riscrittura` | riformula e scompone la domanda (fino a `RISCRITTURA_MAX_QUERY` query, l'originale per prima), una ricerca per query, fusione RRF | 1 |
| `reranking` | una ricerca con `RICERCA_CANDIDATI` candidati, poi il modello ordina i primi `RERANK_MAX_CANDIDATI` e scarta quelli non pertinenti | 1 |
| `entrambe` | riscrittura, fusione e reranking | 2 |

- **Modello da caricare**: oltre all'embedding, LM Studio deve avere caricato il modello generativo, cioè `RICERCA_LLM_MODELLO`. Se è vuoto si usa `LLM_MODELLO` dell'agente e poi `google/gemma-4-e4b`. L'URL è `RICERCA_LLM_BASE_URL`, e se è vuoto si usa `EMBEDDING_BASE_URL`. Le altre variabili sono in `.env.example`.
- **Ripieghi**: se il modello generativo non risponde, va in timeout (`RICERCA_LLM_TIMEOUT`) o restituisce JSON non valido, la ricerca non fallisce. La riscrittura usa la sola domanda, il reranking mantiene l'ordine della ricerca, e la `nota` lo dichiara.
- **Risultato**: si aggiungono `modalita`, `query_usate` e, con la fusione, `punteggio_rrf` per passaggio (`docs/contratti.md`, contratto 1). Una lista vuota del reranker dà `nessun_risultato`.
- **Log**: la riga di ogni ricerca aggiunge modalità, query generate e usate, candidati, id finali, chiamate al modello con durata e token, ripieghi.
- **Rollback**: `RICERCA_MODALITA=base`, oppure la variabile assente. Non serve reindicizzare. Il server MCP rilegge la configurazione a ogni chiamata, ma nel container la variabile si cambia nell'ambiente del servizio dell'agente, che va ricreato.

```bash
RICERCA_MODALITA=entrambe python -m rag.ricerca "Quanto sale al giorno?" --json   # Git Bash / Linux / macOS
```

## Soglie sullo score e affidabilità
Change OpenSpec `rag-soglie-affidabilita` (Lez. 8, esercizio 4). Criterio, tabella di calibrazione, prove e limiti sono in `docs/retrieval.md` §11.
- **Due soglie sulla similarità coseno**: `RICERCA_SOGLIA_BASSA` (default 0.70) e `RICERCA_SOGLIA_ALTA` (default 0.76). Sono decimali **con il punto**, tra 0 e 1, con la bassa non maggiore della alta. Valgono per la CLI, il server MCP e la valutazione, in tutte le modalità.
- **Sotto la bassa** il passaggio si esclude, dopo l'eventuale fusione e prima del reranking. Se non resta nulla, l'esito è `nessun_risultato` con un messaggio che nomina la soglia.
- **Sotto la alta** il passaggio ha `affidabilita` `media` e la `nota` lo elenca come da verificare sulla fonte. Gli altri passaggi sono `alta`.
- **Rollback**: `RICERCA_SOGLIA_BASSA=0` e `RICERCA_SOGLIA_ALTA=0` riproducono i risultati di prima, con tutti i passaggi `alta`.
- **Ricalibrazione**: le soglie valgono per `text-embedding-nomic-embed-text-v1.5`, con i prefissi e l'arricchimento `titoli`. Chi cambia uno di questi, o le domande di valutazione, le ricalcola così:

```bash
RICERCA_SOGLIA_BASSA=0 RICERCA_SOGLIA_ALTA=0 python -m rag.valutazione --k 5 --modalita base \
    --domande valutazione/domande.json valutazione/domande_composte.json valutazione/domande_soglie.json
python -m rag.calibrazione valutazione/risultati/<file appena scritto>.jsonl \
    --uscita valutazione/risultati/calibrazione_<data>.md
```
  Il comando rifiuta i file scritti con le soglie attive o in una modalità diversa da `base`. I valori scelti vanno messi come default in `rag/configurazione.py` e in `.env.example`.

## Prima installazione su una macchina nuova: popolare Qdrant
La collezione va creata **una volta**. Resta poi nel volume di Qdrant anche dopo `docker compose down` e `up`.
1. Dalla radice: `docker compose up -d qdrant`.
2. Su LM Studio, sull'host, caricare `text-embedding-nomic-embed-text-v1.5`.
3. Mettere il PDF in `retrieval/dati/linee-guida-crea-2018.pdf` (vedi «Il documento»).
4. **Dall'host**, dalla cartella `retrieval/` e con il venv attivo, lanciare `python -m rag.ingestion`. Ci vogliono circa 15 minuti su CPU e si usano gli indirizzi `localhost` della tabella sopra.
5. Avviare il sistema completo con `docker compose up`. Il server MCP nel container dell'agente legge la stessa collezione da `http://qdrant:6333`.

Il passo 4 funziona perché il servizio `qdrant` del `docker-compose.yml` pubblica la porta `6333` sul PC. Il 14/12/2026 la parte Agente ha seguito questi passi su una copia pulita del repository: 811 punti, collezione creata come previsto.

## Struttura
| Percorso | Contenuto |
|---|---|
| `rag/configurazione.py` | variabili d'ambiente e default |
| `rag/documento.py` | dati fissi del documento: identificativo, titolo, versione, titoli delle 13 direttive (nessuna dipendenza) |
| `rag/estrazione.py` | PDF → righe (PyMuPDF) |
| `rag/struttura.py` | pulizia, esclusioni, 13 direttive e sezioni |
| `rag/chunking.py` | chunk, metadati, ID citabili e UUID, impronta |
| `rag/embedding.py` | client compatibile OpenAI per LM Studio, lotti e prefissi |
| `rag/indice.py` | collezione Qdrant, upsert, punti obsoleti, compatibilità del modello |
| `rag/ingestion.py` | comando di ingestion |
| `rag/ricerca.py` | `cerca(query, direttiva, k, *, contiene_tabella)` e relativa CLI (contratto 1); `cerca_con_traccia` con le fasi della modalità e la traccia |
| `rag/avanzata.py` | fasi delle modalità avanzate, come funzioni pure: riscrittura, fusione RRF, reranking listwise, nota dei ripieghi |
| `rag/generativo.py` | client del modello generativo su LM Studio con output JSON vincolato da schema e ripieghi espliciti |
| `rag/testo.py` | `accorcia`, il taglio del testo a confine di parola, senza dipendenze |
| `rag/server_mcp.py` | server MCP `linee_guida` con lo strumento `cerca_linee_guida`: testo accorciato, nota, errori nel risultato |
| `rag/valutazione.py` | valutazione con fonte attesa |
| `rag/confronto.py` | confronto tra due valutazioni: Hit@k, MRR@k, domande migliorate e peggiorate |
| `rag/calibrazione.py` | calibrazione delle soglie sullo score dai JSONL di una valutazione senza soglie |
| `config/esclusioni.json` | aree tabellari e figure censite (tabella / degradata / escludi) |
| `valutazione/domande.json` | domande con fonte attesa e senza risposta |
| `valutazione/domande_soglie.json` | domande per la calibrazione delle soglie: senza risposta (assenza verificata sui chunk), digiuno, due con filtro per direttiva |
| `valutazione/risultati/` | tabelle delle valutazioni (versionate) |
| `tests/` | test senza servizi (`finti.py`: righe costruite a mano, embedder finto, modello generativo finto) |
