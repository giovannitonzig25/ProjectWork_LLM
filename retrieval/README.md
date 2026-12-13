# Documenti e retrieval — `retrieval/`

Ingestion delle *Linee guida per una sana alimentazione* (CREA, revisione 2018) in Qdrant e ricerca semantica di base, indipendente dall'agente (change OpenSpec `rag-ingestion-baseline`, archiviato in `openspec/changes/archive/2026-12-13-rag-ingestion-baseline/`; spec in `openspec/specs/`).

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
- **Qdrant**: si usa il servizio `qdrant` del `docker-compose.yml` del progetto, senza duplicarlo. Dalla radice: `docker compose up -d qdrant`; API e dashboard su `http://localhost:6333`, dati nel volume `qdrant_dati`. Finché il compose non è su `dev`, vedi `docs/retrieval.md` §1.
- **LM Studio**, sull'host: caricare `text-embedding-nomic-embed-text-v1.5`. Dal PC l'URL è `http://localhost:1234/v1`; da un container è `http://host.docker.internal:1234/v1`.

## Comandi
```bash
python -m rag.ingestion --solo-analisi   # struttura e chunk senza servizi: riepilogo + dati/chunk.jsonl
python -m rag.ingestion                  # + embedding e indicizzazione in Qdrant (~15 min su CPU)
python -m rag.ingestion --ricrea         # ricrea la collezione (es. cambio del modello di embedding)
python -m rag.ingestion --solo-indici    # crea gli indici di payload mancanti, senza PDF né embedding

python -m rag.ricerca "Quanto sale al giorno?" --direttiva 7 --k 3   # ricerca leggibile
python -m rag.ricerca "Quanto sale al giorno?" --json                # risultato del contratto 1
python -m rag.ricerca "Quanto sale al giorno?" --direttiva 7 --tabella si   # solo chunk con tabella (no = senza)

python -m rag.valutazione --k 5          # tabella e JSONL in valutazione/risultati/
python -m rag.confronto A.jsonl B.jsonl [--uscita confronto.md]      # confronto di due valutazioni, senza servizi

pytest                                    # test senza servizi (quelli sul PDF reale si saltano se manca)
```

- L'ingestion è **idempotente**: a parità di PDF e configurazione, rieseguirla lascia lo stesso numero di punti con gli stessi ID.
- Se cambiano PDF, parser, esclusioni o chunking, i punti vecchi si rimuovono **dopo** che i nuovi sono stati scritti.
- In caso di errore la collezione non viene mai cancellata né ricreata: solo `--ricrea` lo fa.
- Durante la scrittura la collezione è segnata `in_aggiornamento` e la ricerca la rifiuta (`collezione_in_aggiornamento`). Se un'ingestion si interrompe a metà, si riesegue fino in fondo.
- `EMBEDDING_ARRICCHIMENTO=titoli`, il **default**, mette numero e titolo della direttiva e titolo della sezione davanti al testo inviato all'embedder. Con `nessuno` si riproduce la baseline (`docs/retrieval.md` §7 e §8.4). Il testo restituito resta quello originale. Il valore si cambia rieseguendo `python -m rag.ingestion`, che aggiorna i punti con upsert senza `--ricrea`. La valutazione si rifiuta di partire se l'arricchimento configurato è diverso da quello della collezione.
- `--tabella` filtra su `contiene_tabella`, un dato strutturale: non indica che il chunk sia affidabile (vedi `qualita_estrazione`).

## Struttura
| Percorso | Contenuto |
|---|---|
| `rag/configurazione.py` | variabili d'ambiente e default |
| `rag/estrazione.py` | PDF → righe (PyMuPDF) |
| `rag/struttura.py` | pulizia, esclusioni, 13 direttive e sezioni |
| `rag/chunking.py` | chunk, metadati, ID citabili e UUID, impronta |
| `rag/embedding.py` | client compatibile OpenAI per LM Studio, lotti e prefissi |
| `rag/indice.py` | collezione Qdrant, upsert, punti obsoleti, compatibilità del modello |
| `rag/ingestion.py` | comando di ingestion |
| `rag/ricerca.py` | `cerca(query, direttiva, k, *, contiene_tabella)` e relativa CLI (contratto 1) |
| `rag/valutazione.py` | valutazione con fonte attesa |
| `rag/confronto.py` | confronto tra due valutazioni: Hit@k, MRR@k, domande migliorate e peggiorate |
| `config/esclusioni.json` | aree tabellari e figure censite (tabella / degradata / escludi) |
| `valutazione/domande.json` | domande con fonte attesa e senza risposta |
| `valutazione/risultati/` | tabelle delle valutazioni (versionate) |
| `tests/` | test senza servizi (`finti.py`: righe costruite a mano, embedder finto) |
