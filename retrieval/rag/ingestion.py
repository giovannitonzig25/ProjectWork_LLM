"""Comando di ingestion delle linee guida CREA (Lez. 7): script separato, non uno strumento dell'agente.

    python -m rag.ingestion --solo-analisi   # estrazione, struttura e chunk, senza servizi
    python -m rag.ingestion                  # + embedding (LM Studio) e indicizzazione (Qdrant)
    python -m rag.ingestion --ricrea         # ricrea la collezione da zero (cambio di modello)

Ogni passo produce un risultato ispezionabile: dati/chunk.jsonl e il riepilogo stampato.
"""

import argparse
import collections
import json
import sys
import unicodedata
from pathlib import Path

from rag.chunking import Chunk, calcola_impronta, genera_chunk
from rag.configurazione import CARTELLA_RETRIEVAL, Configurazione, ConfigurazioneNonValida, carica
from rag.estrazione import PdfNonLeggibile, estrai_righe
from rag.struttura import Documento, StrutturaNonRiconosciuta, analizza, carica_esclusioni

FILE_CHUNK = CARTELLA_RETRIEVAL / "dati" / "chunk.jsonl"
CARATTERI_ATTESI = set("’‘“”«»–—…•°±≤≥×·½¼¾µ²³€")


class ErroreIngestion(Exception):
    """Errore previsto: il messaggio spiega cosa fare. Il comando termina senza traceback."""


def analisi(config: Configurazione) -> tuple[Documento, list[Chunk]]:
    """Passi 1-4: PDF -> righe -> direttive e sezioni -> chunk con metadati."""
    try:
        righe = estrai_righe(config.pdf_path)
        documento = analizza(righe, carica_esclusioni(config.esclusioni_path))
    except (PdfNonLeggibile, StrutturaNonRiconosciuta) as errore:
        raise ErroreIngestion(str(errore)) from None
    chunk = genera_chunk(documento, config.chunk_strategia, config.chunk_dimensione,
                         config.chunk_overlap, calcola_impronta(config))
    return documento, chunk


def scrivi_chunk(chunk: list[Chunk], percorso: Path = FILE_CHUNK) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        for c in chunk:
            f.write(json.dumps({"uuid": c.uuid, **c.payload()}, ensure_ascii=False) + "\n")
    return percorso


def caratteri_non_comuni(chunk: list[Chunk]) -> collections.Counter:
    """Caratteri fuori dall'italiano comune rimasti nel testo: servono a completare la tabella dei glifi."""
    conta = collections.Counter()
    for c in chunk:
        for ch in c.testo:
            if ord(ch) > 127 and ch not in CARATTERI_ATTESI and not unicodedata.category(ch).startswith("L"):
                conta[ch] += 1
    return conta


def riepilogo(documento: Documento, chunk: list[Chunk], config: Configurazione) -> str:
    righe = [f"PDF: {config.pdf_path}",
             f"Chunking: strategia={config.chunk_strategia} dimensione={config.chunk_dimensione} "
             f"overlap={config.chunk_overlap} impronta={chunk[0].impronta if chunk else '-'}",
             "", "Direttive:"]
    per_direttiva = collections.Counter(c.direttiva for c in chunk)
    for d in documento.direttive:
        righe.append(f"  {d.numero:2}. {d.titolo} — pagine {d.pagina_pdf_inizio - 1}–{d.pagina_pdf_fine - 1} "
                     f"(fisiche {d.pagina_pdf_inizio}–{d.pagina_pdf_fine}), {len(d.sezioni)} sezioni, "
                     f"{per_direttiva[d.numero]} chunk")
    lunghezze = sorted(len(c.testo) for c in chunk)
    righe += ["", f"Chunk: {len(chunk)} (caratteri: min {lunghezze[0]}, mediana {lunghezze[len(lunghezze) // 2]}, "
                  f"max {lunghezze[-1]}); con tabella {sum(c.contiene_tabella for c in chunk)}, "
                  f"qualità degradata {sum(c.qualita_estrazione == 'degradata' for c in chunk)}, "
                  f"su più pagine {sum(c.pagina != c.pagina_fine for c in chunk)}"]
    per_motivo = collections.defaultdict(list)
    for e in documento.esclusioni:
        per_motivo[e["motivo"]].append(e["pagina_pdf"])
    righe += ["", "Esclusioni (pagine fisiche):"]
    righe += [f"  - {motivo}: {sorted(set(pagine))}" for motivo, pagine in per_motivo.items()]
    rari = caratteri_non_comuni(chunk)
    righe += ["", "Caratteri non comuni rimasti: " + (", ".join(f"{ch!r}×{n}" for ch, n in rari.most_common())
                                                     or "nessuno")]
    return "\n".join(righe)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingestion delle Linee guida CREA in Qdrant.")
    parser.add_argument("--solo-analisi", action="store_true",
                        help="estrae, struttura e divide in chunk senza contattare LM Studio e Qdrant")
    parser.add_argument("--ricrea", action="store_true",
                        help="cancella e ricrea la collezione (necessario se cambia il modello di embedding)")
    argomenti = parser.parse_args(argv)
    try:
        config = carica()
        documento, chunk = analisi(config)
        percorso = scrivi_chunk(chunk)
        print(riepilogo(documento, chunk, config))
        print(f"\nChunk scritti in {percorso}")
        if argomenti.solo_analisi:
            return 0
        return indicizza(config, chunk, ricrea=argomenti.ricrea)
    except (ConfigurazioneNonValida, ErroreIngestion) as errore:
        print(f"ERRORE: {errore}", file=sys.stderr)
        return 1


def indicizza(config: Configurazione, chunk: list[Chunk], ricrea: bool = False) -> int:
    raise ErroreIngestion("Indicizzazione non ancora disponibile: usare --solo-analisi.")


if __name__ == "__main__":
    sys.exit(main())
