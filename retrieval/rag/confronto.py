"""Confronto riproducibile tra due esecuzioni della valutazione (design D6 di rag-metadata-enrichment).

    python -m rag.confronto valutazione/risultati/A.jsonl valutazione/risultati/B.jsonl [--tolleranza 0.002] [--uscita f.md]

Legge i JSONL scritti da rag.valutazione, senza servizi. Per ogni domanda confronta la posizione della
fonte attesa (migliorata / peggiorata / invariata), riporta i punteggi e calcola Hit@k e MRR@k delle due
esecuzioni. «Equivalenti» = stessi ID nelle stesse posizioni e punteggi entro la tolleranza; timestamp,
nomi dei file e durate non contano. Riusabile per ogni change che produce lo stesso JSONL.
"""

import argparse
import json
import sys
from pathlib import Path


class ConfrontoNonValido(Exception):
    """I due file non sono confrontabili (domande diverse o file illeggibile)."""


def leggi(percorso: Path) -> dict[str, dict]:
    try:
        righe = [json.loads(r) for r in Path(percorso).read_text(encoding="utf-8").splitlines() if r.strip()]
    except (OSError, json.JSONDecodeError) as errore:
        raise ConfrontoNonValido(f"File di valutazione non leggibile: {percorso} ({errore}).") from None
    return {r["id"]: r for r in righe}


def metriche(righe: list[dict]) -> dict:
    """Hit@k e MRR@k sulle domande con risposta (1/posizione, 0 se la fonte manca nei primi k)."""
    con = [r for r in righe if r["con_risposta"]]
    if not con:
        return {"n": 0, "hit": 0.0, "mrr": 0.0}
    return {"n": len(con), "hit": sum(r["posizione"] is not None for r in con) / len(con),
            "mrr": sum(1 / r["posizione"] for r in con if r["posizione"]) / len(con)}


def _esito(a: dict, b: dict) -> str:
    if not a["con_risposta"]:
        return "—"
    pa, pb = a["posizione"] or float("inf"), b["posizione"] or float("inf")
    return "migliorata" if pb < pa else "peggiorata" if pb > pa else "invariata"


def _equivalenti(a: dict, b: dict, tolleranza: float) -> bool:
    ra, rb = a["risultati"], b["risultati"]
    return len(ra) == len(rb) and all(
        x["id"] == y["id"] and abs(x["punteggio"] - y["punteggio"]) <= tolleranza for x, y in zip(ra, rb))


def confronta(a: dict[str, dict], b: dict[str, dict], tolleranza: float = 0.002) -> dict:
    """Confronto domanda per domanda, nell'ordine del primo file."""
    diverse = sorted(set(a) ^ set(b))
    if diverse:
        raise ConfrontoNonValido(f"I due file non contengono le stesse domande: {', '.join(diverse)}.")
    domande = [{"id": i, "domanda": a[i]["domanda"], "esito": _esito(a[i], b[i]),
                "equivalente": _equivalenti(a[i], b[i], tolleranza), "a": a[i], "b": b[i]} for i in a]
    return {"domande": domande, "metriche_a": metriche(list(a.values())), "metriche_b": metriche(list(b.values())),
            "equivalenti": all(d["equivalente"] for d in domande), "tolleranza": tolleranza,
            "k": next(iter(a.values()))["k"] if a else None}


def markdown(c: dict, nome_a: str = "A", nome_b: str = "B") -> str:
    fmt = lambda x: "—" if x is None else f"{x:.3f}"
    pos = lambda r: "—" if not r["con_risposta"] else (str(r["posizione"]) if r["posizione"] else "assente")
    k, ma, mb = c["k"], c["metriche_a"], c["metriche_b"]
    righe = [f"- **A**: `{nome_a}`", f"- **B**: `{nome_b}`", "",
             f"| Metrica | A | B |", "|---|---|---|",
             f"| Hit@{k} | {ma['hit']:.1%} | {mb['hit']:.1%} |",
             f"| MRR@{k} | {ma['mrr']:.3f} | {mb['mrr']:.3f} |", "",
             f"| Domanda | Pos. A | Pos. B | Punt. fonte A | Punt. fonte B | Migliore A | Migliore B | Primi 3 B (id) | Esito |",
             "|---|---|---|---|---|---|---|---|---|"]
    for d in c["domande"]:
        a, b = d["a"], d["b"]
        primi = ", ".join(x["id"] for x in b["risultati"][:3])
        righe.append(f"| {d['id']} | {pos(a)} | {pos(b)} | {fmt(a['punteggio_pertinente'])} | "
                     f"{fmt(b['punteggio_pertinente'])} | {fmt(a['punteggio_migliore'])} | "
                     f"{fmt(b['punteggio_migliore'])} | {primi} | {d['esito']} |")
    per_esito = lambda e: ", ".join(d["id"] for d in c["domande"] if d["esito"] == e) or "nessuna"
    righe += ["", f"- Migliorate: {per_esito('migliorata')}", f"- Peggiorate: {per_esito('peggiorata')}",
              f"- Invariate: {per_esito('invariata')}",
              f"- Esecuzioni equivalenti (stessi ID nelle stesse posizioni, punteggi entro ±{c['tolleranza']}): "
              f"**{'sì' if c['equivalenti'] else 'no'}**"]
    return "\n".join(righe) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Confronto tra due esecuzioni della valutazione (JSONL).")
    parser.add_argument("a", type=Path, help="JSONL di riferimento")
    parser.add_argument("b", type=Path, help="JSONL da confrontare")
    parser.add_argument("--tolleranza", type=float, default=0.002, help="differenza di punteggio considerata nulla")
    parser.add_argument("--uscita", type=Path, help="file Markdown in cui scrivere il confronto")
    argomenti = parser.parse_args(argv)
    try:
        c = confronta(leggi(argomenti.a), leggi(argomenti.b), argomenti.tolleranza)
    except ConfrontoNonValido as errore:
        print(f"ERRORE: {errore}", file=sys.stderr)
        return 1
    testo = markdown(c, argomenti.a.name, argomenti.b.name)
    if argomenti.uscita:
        argomenti.uscita.write_text(testo, encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
