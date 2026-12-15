"""Calibrazione delle soglie sullo score dai risultati della valutazione (rag-soglie-affidabilita D6, D7).

    python -m rag.calibrazione valutazione/risultati/A.jsonl [B.jsonl ...] [--uscita FILE.md]

Legge i JSONL di una valutazione in modalità `base` con le soglie a 0, senza servizi. Per ogni valore della
griglia (da 0.60 a 0.80, passo 0.01) calcola cosa farebbero le soglie: in `base` i passaggi sono in ordine di
punteggio e le soglie possono solo toglierli, quindi il calcolo sui JSONL è esatto (D2, D7).

Criterio (D6, fissato prima dei dati):
- soglia bassa: il valore più alto che non fa perdere nessuna fonte attesa già trovata nei primi k (per le
  composte, ogni fonte coperta);
- soglia alta: il valore più basso maggiore del punteggio migliore di ogni domanda senza risposta, così nessun
  passaggio di quelle domande è `alta`; se risulta minore della bassa, vale la bassa.
Scrive una tabella Markdown (default: valutazione/risultati/calibrazione_<data>.md).
"""

import argparse
import re
import sys
from datetime import date
from pathlib import Path

from rag.configurazione import CARTELLA_RETRIEVAL, formatta_soglia
from rag.confronto import ConfrontoNonValido, leggi
from rag.valutazione import pertinente

CARTELLA_RISULTATI = CARTELLA_RETRIEVAL / "valutazione" / "risultati"
VICINE = 3                                   # righe della tabella prima e dopo il valore scelto


class CalibrazioneNonValida(Exception):
    """I risultati non si possono usare per calibrare (soglie attive, modalità avanzata, file illeggibile)."""


def griglia() -> list[float]:
    return [round(c / 100, 2) for c in range(60, 81)]


def _fonti(riga: dict) -> list[dict]:
    """Le fonti attese dal testo `fonte_attesa` della riga («dir. 3, p. 51 + dir. 5, p. 75, 82»)."""
    return [{"direttiva_attesa": int(d), "pagine_attese": [int(p) for p in pagine.split(", ")]}
            for d, pagine in re.findall(r"dir\. (\d+), p\. (\d+(?:, \d+)*)", riga["fonte_attesa"])]


def _controlla(righe: dict[str, dict]) -> None:
    for r in righe.values():
        if r.get("soglia_bassa", 0.0) or r.get("soglia_alta", 0.0):
            raise CalibrazioneNonValida(
                f"La riga {r['id']} è stata scritta con le soglie {r.get('soglia_bassa')} / {r.get('soglia_alta')}: "
                "serve una valutazione con le soglie a 0 (RICERCA_SOGLIA_BASSA=0 RICERCA_SOGLIA_ALTA=0).")
        if r.get("modalita", "base") != "base":
            raise CalibrazioneNonValida(
                f"La riga {r['id']} è in modalità {r['modalita']!r}: la calibrazione vale solo per la modalità "
                "base (--modalita base).")


def calibra(righe: dict[str, dict]) -> dict:
    """Per ogni valore della griglia: fonti perse, liste vuote corrette e con risposta nel corpus (soglia bassa);
    domande senza risposta con passaggi `alta` e fonti attese in `alta` / `media` (soglia alta). Più la coppia
    scelta con il criterio D6 e le domande che la vincolano."""
    _controlla(righe)
    migliore = lambda r: max((p["punteggio"] for p in r["risultati"]), default=None)
    senza = [r for r in righe.values() if not r["con_risposta"]]
    con = [r for r in righe.values() if r["con_risposta"]]
    # punteggio del miglior passaggio pertinente di ogni fonte trovata nei primi k
    fonti = [(r["id"], max(p["punteggio"] for p in r["risultati"] if pertinente(p, f)))
             for r in con for f in _fonti(r) if any(pertinente(p, f) for p in r["risultati"])]
    sotto = lambda r, v: migliore(r) is None or migliore(r) < v              # lista vuota con la soglia v
    bassa = [{"soglia": v, "fonti_perse": sum(s < v for _, s in fonti),
              "vuote_corrette": sum(sotto(r, v) for r in senza),
              "vuote_con_risposta": sum(sotto(r, v) for r in con)} for v in griglia()]
    ammesse = [r["soglia"] for r in bassa if r["fonti_perse"] == 0]
    if not ammesse:
        raise CalibrazioneNonValida("Nessun valore della griglia (0.60-0.80) conserva tutte le fonti trovate.")
    scelta_bassa = max(ammesse)
    tetto = max((migliore(r) for r in senza if migliore(r) is not None), default=None)
    sopra = [v for v in griglia() if tetto is None or v > tetto]
    if not sopra:
        raise CalibrazioneNonValida(f"Una domanda senza risposta ha punteggio {tetto}, sopra la griglia (0.80).")
    trovate = [s for _, s in fonti if s >= scelta_bassa]
    alta = [{"soglia": v, "senza_risposta_alta": sum(not sotto(r, v) for r in senza),
             "fonti_alta": sum(s >= v for s in trovate), "fonti_media": sum(s < v for s in trovate)}
            for v in griglia()]
    vincolo_bassa = min(fonti, key=lambda f: f[1], default=None)
    vincolo_alta = max(((r["id"], migliore(r)) for r in senza if migliore(r) is not None),
                       key=lambda x: x[1], default=None)
    return {"bassa": bassa, "alta": alta, "scelta": {"bassa": scelta_bassa, "alta": max(min(sopra), scelta_bassa)},
            "fonti_trovate": len(fonti), "senza_risposta": len(senza), "con_risposta": len(con),
            "vincolo_bassa": vincolo_bassa, "vincolo_alta": vincolo_alta}


def _vicine(righe: list[dict], valore: float) -> list[dict]:
    i = next(n for n, r in enumerate(righe) if r["soglia"] == valore)
    return righe[max(0, i - VICINE): i + VICINE + 1]


def markdown(c: dict, nomi: list[str]) -> str:
    s, fs = c["scelta"], formatta_soglia
    grassetto = lambda v, scelto, testo: f"**{testo}**" if v == scelto else testo
    vb, va = c["vincolo_bassa"], c["vincolo_alta"]
    righe = ["# Calibrazione delle soglie sullo score", "",
             "Comando: `python -m rag.calibrazione " + " ".join(nomi) + "`", "",
             f"- Domande con risposta: {c['con_risposta']} ({c['fonti_trovate']} fonti attese trovate nei primi k) · "
             f"senza risposta: {c['senza_risposta']}",
             "- Criterio (design D6): bassa = il valore più alto che non perde fonti trovate; alta = il più basso "
             "sopra il punteggio migliore di ogni domanda senza risposta, almeno uguale alla bassa.",
             f"- Vincolo della bassa: {'nessuno' if vb is None else f'{vb[0]} (fonte a {vb[1]:.3f})'} · "
             f"vincolo della alta: {'nessuno' if va is None else f'{va[0]} (migliore {va[1]:.3f})'}",
             "", f"**Coppia scelta: soglia bassa {fs(s['bassa'])}, soglia alta {fs(s['alta'])}**", "",
             "## Soglia bassa", "",
             "| Soglia bassa | Fonti perse | Liste vuote corrette | Liste vuote con risposta nel corpus |",
             "|---|---|---|---|"]
    for r in _vicine(c["bassa"], s["bassa"]):
        righe.append(f"| {grassetto(r['soglia'], s['bassa'], fs(r['soglia']))} | {r['fonti_perse']} | "
                     f"{r['vuote_corrette']} su {c['senza_risposta']} | {r['vuote_con_risposta']} |")
    righe += ["", f"## Soglia alta (fonti trovate con la soglia bassa {fs(s['bassa'])})", "",
              "| Soglia alta | Domande senza risposta con passaggi `alta` | Fonti attese `alta` | Fonti attese `media` |",
              "|---|---|---|---|"]
    for r in _vicine(c["alta"], s["alta"]):
        righe.append(f"| {grassetto(r['soglia'], s['alta'], fs(r['soglia']))} | {r['senza_risposta_alta']} | "
                     f"{r['fonti_alta']} | {r['fonti_media']} |")
    return "\n".join(righe) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Calibrazione delle soglie dai JSONL di una valutazione senza soglie.")
    parser.add_argument("file", type=Path, nargs="+", help="JSONL di rag.valutazione (modalità base, soglie a 0)")
    parser.add_argument("--uscita", type=Path, help="file Markdown (default: valutazione/risultati/calibrazione_<data>.md)")
    argomenti = parser.parse_args(argv)
    try:
        righe: dict[str, dict] = {}
        for percorso in argomenti.file:
            nuove = leggi(percorso)
            if set(nuove) & set(righe):
                raise CalibrazioneNonValida(f"Domande ripetute in {percorso.name}: {', '.join(sorted(set(nuove) & set(righe)))}.")
            righe.update(nuove)
        testo = markdown(calibra(righe), [p.name for p in argomenti.file])
    except (CalibrazioneNonValida, ConfrontoNonValido) as errore:
        print(f"ERRORE: {errore}", file=sys.stderr)
        return 1
    uscita = argomenti.uscita or CARTELLA_RISULTATI / f"calibrazione_{date.today():%Y-%m-%d}.md"
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(testo, encoding="utf-8")
    print(testo + f"\nTabella: {uscita}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
