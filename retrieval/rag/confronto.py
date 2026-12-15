"""Confronto riproducibile tra esecuzioni della valutazione (design D6 di rag-metadata-enrichment, D11 di
rag-advanced-retrieval).

    python -m rag.confronto valutazione/risultati/A.jsonl valutazione/risultati/B.jsonl [--tolleranza 0.002] [--uscita f.md]
    python -m rag.confronto A.jsonl B.jsonl C.jsonl ... [--uscita f.md]

Legge i JSONL scritti da rag.valutazione, senza servizi. Per ogni domanda confronta la posizione della
fonte attesa (migliorata / peggiorata / invariata), riporta i punteggi e calcola Hit@k e MRR@k delle due
esecuzioni. «Equivalenti» = stessi ID nelle stesse posizioni e punteggi entro la tolleranza; timestamp,
nomi dei file e durate non contano. Riusabile per ogni change che produce lo stesso JSONL.

Con più di due file scrive una tabella riassuntiva con una colonna per file (Hit@k, MRR@k, copertura delle
composte, liste vuote, chiamate al modello, latenza, ripieghi) e le domande migliorate o peggiorate rispetto al
primo. Le righe scritte prima delle modalità valgono come `base`, senza chiamate al modello e senza durata.
"""

import argparse
import json
import sys
from pathlib import Path


class ConfrontoNonValido(Exception):
    """I due file non sono confrontabili (domande diverse o file illeggibile)."""


def _completa(riga: dict) -> dict:
    """Default per le righe scritte prima delle modalità (rag-advanced-retrieval D11) e delle soglie (soglie 0,
    nessun filtro per direttiva)."""
    riga.setdefault("tipo", "semplice" if riga["con_risposta"] else "senza_risposta")
    riga.setdefault("modalita", "base")
    riga.setdefault("query_usate", [riga["domanda"]])
    riga.setdefault("chiamate", [])
    riga.setdefault("durata_ms", None)
    riga.setdefault("ripieghi", [])
    riga.setdefault("esito_ricerca", "ok" if riga["risultati"] else "nessun_risultato")
    riga.setdefault("soglia_bassa", 0.0)                         # prima delle soglie (rag-soglie-affidabilita D9)
    riga.setdefault("soglia_alta", 0.0)
    riga.setdefault("direttiva_filtro", None)
    return riga


def leggi(percorso: Path) -> dict[str, dict]:
    try:
        righe = [json.loads(r) for r in Path(percorso).read_text(encoding="utf-8").splitlines() if r.strip()]
    except (OSError, json.JSONDecodeError) as errore:
        raise ConfrontoNonValido(f"File di valutazione non leggibile: {percorso} ({errore}).") from None
    return {r["id"]: _completa(r) for r in righe}


def metriche(righe: list[dict]) -> dict:
    """Hit@k e MRR@k sulle domande con una sola fonte attesa (1/posizione, 0 se la fonte manca nei primi k).
    Le composte hanno la loro metrica, la copertura."""
    con = [r for r in righe if r["con_risposta"] and r.get("tipo") != "composta"]
    if not con:
        return {"n": 0, "hit": 0.0, "mrr": 0.0}
    return {"n": len(con), "hit": sum(r["posizione"] is not None for r in con) / len(con),
            "mrr": sum(1 / r["posizione"] for r in con if r["posizione"]) / len(con)}


def _esito(a: dict, b: dict) -> str:
    if not a["con_risposta"]:
        return "—"
    if a.get("tipo") == "composta":                              # più fonti coperte = migliorata
        ca, cb = a["copertura"]["trovate"], b["copertura"]["trovate"]
        return "migliorata" if cb > ca else "peggiorata" if cb < ca else "invariata"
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


def riassunto(righe: list[dict]) -> dict:
    """Metriche di un'esecuzione per la tabella riassuntiva."""
    composte = [r for r in righe if r.get("tipo") == "composta"]
    vuota = lambda r: r.get("esito_ricerca") == "nessun_risultato"
    durate = [r["durata_ms"] for r in righe if r.get("durata_ms") is not None]
    ripieghi: dict[str, int] = {}
    for r in righe:
        for fase in r.get("ripieghi", []):
            ripieghi[fase] = ripieghi.get(fase, 0) + 1
    return {**metriche(righe), "modalita": next((r.get("modalita", "base") for r in righe), "base"),
            "copertura": (sum(r["copertura"]["trovate"] for r in composte),
                          sum(r["copertura"]["attese"] for r in composte)),
            "vuote_corrette": (sum(vuota(r) for r in righe if not r["con_risposta"]),
                               sum(not r["con_risposta"] for r in righe)),
            "vuote_errate": sum(vuota(r) for r in righe if r["con_risposta"]),
            "chiamate": sum(len(r.get("chiamate", [])) for r in righe),
            "latenza_media": sum(durate) / len(durate) if durate else None,
            "latenza_massima": max(durate) if durate else None,
            "ripieghi": ripieghi}


def confronta_molti(esecuzioni: dict[str, dict[str, dict]], tolleranza: float = 0.002) -> dict:
    """Confronto di N esecuzioni (nome del file → righe per id): riassunto per ciascuna e, per ognuna dopo la
    prima, il confronto domanda per domanda con la prima (stesse domande, come in `confronta`)."""
    nomi = list(esecuzioni)
    if len(nomi) < 2:
        raise ConfrontoNonValido("Servono almeno due file da confrontare.")
    riferimento = esecuzioni[nomi[0]]
    return {"nomi": nomi, "k": next(iter(riferimento.values()))["k"] if riferimento else None,
            "riassunti": {n: riassunto(list(r.values())) for n, r in esecuzioni.items()},
            "rispetto_al_primo": {n: confronta(riferimento, esecuzioni[n], tolleranza) for n in nomi[1:]},
            "righe": esecuzioni}


def markdown_molti(c: dict) -> str:
    nomi, k, rs = c["nomi"], c["k"], c["riassunti"]
    etichette = [rs[n]["modalita"] if [rs[m]["modalita"] for m in nomi].count(rs[n]["modalita"]) == 1
                 else f"{rs[n]['modalita']} ({i})" for i, n in enumerate(nomi, start=1)]
    ms = lambda x: "—" if x is None else f"{x:.0f}"
    riga = lambda titolo, f: f"| {titolo} | " + " | ".join(f(rs[n]) for n in nomi) + " |"
    righe = [f"- **{e}**: `{n}`" for e, n in zip(etichette, nomi)] + [
        "", "| Metrica | " + " | ".join(etichette) + " |", "|---|" + "---|" * len(nomi),
        riga(f"Hit@{k}", lambda r: f"{r['hit']:.1%}"),
        riga(f"MRR@{k}", lambda r: f"{r['mrr']:.3f}"),
        riga("Copertura composte (fonti)", lambda r: f"{r['copertura'][0]} su {r['copertura'][1]}"),
        riga("Liste vuote corrette", lambda r: f"{r['vuote_corrette'][0]} su {r['vuote_corrette'][1]}"),
        riga("Liste vuote errate", lambda r: str(r["vuote_errate"])),
        riga("Chiamate al modello", lambda r: str(r["chiamate"])),
        riga("Latenza media (ms)", lambda r: ms(r["latenza_media"])),
        riga("Latenza massima (ms)", lambda r: ms(r["latenza_massima"])),
        riga("Ripieghi", lambda r: ", ".join(f"{f} {n}" for f, n in r["ripieghi"].items()) or "0"),
        "", "Posizione della fonte attesa (composte: fonti coperte; «vuota»: nessun passaggio restituito)", "",
        "| Domanda | " + " | ".join(etichette) + " |", "|---|" + "---|" * len(nomi)]

    def cella(r: dict) -> str:
        if r.get("esito_ricerca") == "nessun_risultato":
            return "vuota"
        if r.get("tipo") == "composta":
            return f"{r['copertura']['trovate']} su {r['copertura']['attese']}"
        return "—" if not r["con_risposta"] else (str(r["posizione"]) if r["posizione"] else "assente")

    for i in c["righe"][nomi[0]]:
        righe.append(f"| {i} | " + " | ".join(cella(c["righe"][n][i]) for n in nomi) + " |")
    righe += ["", f"Rispetto a **{etichette[0]}**:", ""]
    for e, n in zip(etichette[1:], nomi[1:]):
        dom = c["rispetto_al_primo"][n]["domande"]
        per_esito = lambda es: ", ".join(d["id"] for d in dom if d["esito"] == es) or "nessuna"
        righe.append(f"- **{e}** — migliorate: {per_esito('migliorata')}; peggiorate: {per_esito('peggiorata')}")
    return "\n".join(righe) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Confronto tra esecuzioni della valutazione (JSONL).")
    parser.add_argument("file", type=Path, nargs="+",
                        help="JSONL: il primo è il riferimento; con più di due file, tabella per modalità")
    parser.add_argument("--tolleranza", type=float, default=0.002, help="differenza di punteggio considerata nulla")
    parser.add_argument("--uscita", type=Path, help="file Markdown in cui scrivere il confronto")
    argomenti = parser.parse_args(argv)
    try:
        if len(argomenti.file) < 2:
            raise ConfrontoNonValido("Servono almeno due file da confrontare.")
        if len(argomenti.file) == 2:
            a, b = argomenti.file
            testo = markdown(confronta(leggi(a), leggi(b), argomenti.tolleranza), a.name, b.name)
        else:
            testo = markdown_molti(confronta_molti({p.name: leggi(p) for p in argomenti.file}, argomenti.tolleranza))
    except ConfrontoNonValido as errore:
        print(f"ERRORE: {errore}", file=sys.stderr)
        return 1
    if argomenti.uscita:
        argomenti.uscita.write_text(testo, encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
