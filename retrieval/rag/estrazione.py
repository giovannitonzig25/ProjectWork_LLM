"""Passo 1 della pipeline: dal PDF alle righe di testo (design D2).

È l'unico modulo che usa PyMuPDF. Restituisce righe "visive": gli span che stanno
sulla stessa linea di base vengono riuniti (es. "1." e "Abbiamo bisogno del sale?"
sono span diversi), con uno spazio solo dove tra due span c'è uno stacco reale.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

TOLLERANZA_Y = 3.5   # pt: span con linee di base più vicine di così stanno sulla stessa riga
STACCO_SPAZIO = 1.5  # pt: oltre questo stacco orizzontale tra due span si inserisce uno spazio


class PdfNonLeggibile(Exception):
    """Il PDF manca o non si apre: il messaggio indica il percorso."""


@dataclass(frozen=True)
class Riga:
    pagina_pdf: int      # pagina fisica, da 1
    testo: str
    grassetto: bool      # tutti gli span non vuoti sono in grassetto
    dimensione: float    # corpo massimo degli span, in pt
    x0: float
    y0: float
    y1: float
    stacco_max: float = 0.0  # stacco orizzontale massimo tra span consecutivi (colonne)


def _grassetto(span: dict) -> bool:
    return bool(span["flags"] & 16) or "Bold" in span["font"]


def _testo_span(span: dict) -> str:
    # i punti elenco in font Wingdings escono come '"', '!' o 'ü': diventano un punto elenco vero
    return "•" if "Wingdings" in span["font"] else span["text"]


def _righe_pagina(pagina, numero: int) -> list[Riga]:
    span = [s for b in pagina.get_text("dict")["blocks"] if b["type"] == 0
            for linea in b["lines"] for s in linea["spans"] if s["text"].strip()]
    span.sort(key=lambda s: (s["bbox"][3], s["bbox"][0]))
    gruppi: list[list[dict]] = []
    for s in span:
        if gruppi and abs(gruppi[-1][-1]["bbox"][3] - s["bbox"][3]) <= TOLLERANZA_Y:
            gruppi[-1].append(s)
        else:
            gruppi.append([s])
    righe = []
    for gruppo in gruppi:
        gruppo.sort(key=lambda s: s["bbox"][0])
        testo, fine_prec, stacchi = "", None, []
        for s in gruppo:
            pezzo = _testo_span(s)
            if fine_prec is not None:
                stacco = s["bbox"][0] - fine_prec
                stacchi.append(stacco)
                if stacco > STACCO_SPAZIO and not testo.endswith(" ") and not pezzo.startswith(" "):
                    testo += " "
            testo += pezzo
            fine_prec = s["bbox"][2]
        righe.append(Riga(
            pagina_pdf=numero,
            testo=re.sub(r"\s+", " ", testo).strip(),
            grassetto=all(_grassetto(s) for s in gruppo),
            dimensione=max(s["size"] for s in gruppo),
            x0=gruppo[0]["bbox"][0],
            y0=min(s["bbox"][1] for s in gruppo),
            y1=max(s["bbox"][3] for s in gruppo),
            stacco_max=max(stacchi, default=0.0),
        ))
    return righe


def estrai_righe(percorso: Path) -> list[list[Riga]]:
    """Righe di ogni pagina, in ordine di lettura dall'alto in basso; indice = pagina fisica - 1."""
    percorso = Path(percorso)
    if not percorso.is_file():
        raise PdfNonLeggibile(
            f"PDF delle linee guida non trovato: {percorso}. Scaricarlo dal sito del CREA e salvarlo "
            "in quel percorso, oppure indicare il percorso con CREA_PDF_PATH (vedi retrieval/README.md)."
        )
    try:
        with pymupdf.open(percorso) as documento:
            return [_righe_pagina(pagina, i + 1) for i, pagina in enumerate(documento)]
    except Exception as errore:  # file corrotto o non PDF
        raise PdfNonLeggibile(f"PDF non leggibile ({percorso}): {errore}") from None
