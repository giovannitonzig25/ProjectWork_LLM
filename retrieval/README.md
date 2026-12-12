# Documenti e retrieval — `retrieval/`

Ingestion delle *Linee guida per una sana alimentazione* (CREA, revisione 2018) in Qdrant e ricerca semantica di base, indipendente dall'agente (change OpenSpec `rag-ingestion-baseline`).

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

## Comandi
```bash
python -m rag.ingestion --solo-analisi   # struttura e chunk senza servizi: riepilogo + dati/chunk.jsonl
pytest                                    # test senza servizi (quelli sul PDF reale si saltano se manca)
```
