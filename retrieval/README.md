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
