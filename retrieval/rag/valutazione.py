"""Valutazione riproducibile del retrieval (Lez. 7, design D15; modalità: rag-advanced-retrieval D11; soglie e
filtro per domanda: rag-soglie-affidabilita D8, D9).

    python -m rag.valutazione --k 5 [--modalita base|riscrittura|reranking|entrambe|tutte] [--domande FILE ...]

Per ogni domanda registra posizione e punteggio del primo passaggio pertinente (stessa direttiva e pagine
sovrapposte a quelle attese), il punteggio migliore e se la fonte è nei primi k; per le domande composte
la copertura (quante fonti attese compaiono nei primi k). Dalla traccia della ricerca registra modalità,
query usate, chiamate al modello, durata e ripieghi, più le soglie sullo score, l'affidabilità di ogni
passaggio e il filtro per direttiva della domanda (`direttiva_filtro`, facoltativo). Scrive una tabella
Markdown e un JSONL per modalità in valutazione/risultati/; con `tutte` anche il confronto delle quattro modalità.
Le osservazioni si aggiungono a mano nella tabella dopo l'esecuzione.
"""

import argparse
import dataclasses
import json
import sys
from datetime import datetime
from pathlib import Path

from rag.configurazione import (CARTELLA_RETRIEVAL, MODALITA, Configurazione, ConfigurazioneNonValida, carica,
                                formatta_soglia)
from rag.confronto import confronta_molti, leggi, markdown_molti
from rag.indice import QdrantNonRaggiungibile, arricchimento_registrato, crea_client, leggi_metadati
from rag.ricerca import cerca_con_traccia

FILE_DOMANDE = CARTELLA_RETRIEVAL / "valutazione" / "domande.json"
FILE_DOMANDE_COMPOSTE = CARTELLA_RETRIEVAL / "valutazione" / "domande_composte.json"
CARTELLA_RISULTATI = CARTELLA_RETRIEVAL / "valutazione" / "risultati"


def pertinente(passaggio: dict, domanda: dict) -> bool:
    """Stessa direttiva e intervallo di pagine che si sovrappone alle pagine attese."""
    if domanda.get("direttiva_attesa") is None or passaggio["direttiva"] != domanda["direttiva_attesa"]:
        return False
    return any(passaggio["pagina"] <= p <= passaggio["pagina_fine"] for p in domanda["pagine_attese"])


def tipo_domanda(domanda: dict) -> str:
    if domanda.get("fonti_attese"):
        return "composta"
    return "semplice" if domanda.get("direttiva_attesa") is not None else "senza_risposta"


def _fonti(domanda: dict) -> list[dict]:
    """Le fonti attese nella forma di domande.json, una per fonte (le composte ne hanno più di una)."""
    if domanda.get("fonti_attese"):
        return [{"direttiva_attesa": f["direttiva"], "pagine_attese": f["pagine"]} for f in domanda["fonti_attese"]]
    return [domanda] if domanda.get("direttiva_attesa") is not None else []


def _testo_fonte(fonte: dict) -> str:
    return f"dir. {fonte['direttiva_attesa']}, p. {', '.join(map(str, fonte['pagine_attese']))}"


def valuta_domanda(domanda: dict, risultato: dict, k: int, traccia: dict | None = None) -> dict:
    """Riga del JSONL. Per le composte la posizione è quella del primo passaggio pertinente a una qualsiasi
    fonte attesa; la copertura conta le fonti con almeno un passaggio pertinente nei primi k."""
    passaggi = risultato["passaggi"]
    tipo, fonti = tipo_domanda(domanda), _fonti(domanda)
    posizione = next((i for i, p in enumerate(passaggi, start=1) if any(pertinente(p, f) for f in fonti)), None)
    traccia = traccia or {}
    riga = {
        "id": domanda["id"],
        "domanda": domanda["domanda"],
        "tipo": tipo,
        "fonte_attesa": " + ".join(map(_testo_fonte, fonti)) if fonti else "nessuna (senza risposta nel corpus)",
        "con_risposta": bool(fonti),
        "esito_ricerca": risultato["esito"],
        "posizione": posizione,
        "punteggio_pertinente": passaggi[posizione - 1]["punteggio"] if posizione else None,
        "punteggio_migliore": passaggi[0]["punteggio"] if passaggi else None,
        "nei_primi_k": posizione is not None,
        "k": k,
        "risultati": [{"posizione": i, "id": p["id"], "direttiva": p["direttiva"], "pagina": p["pagina"],
                       "pagina_fine": p["pagina_fine"], "sezione": p["sezione"], "punteggio": p["punteggio"],
                       "affidabilita": p.get("affidabilita")}
                      for i, p in enumerate(passaggi, start=1)],
        "modalita": traccia.get("modalita", risultato.get("modalita", "base")),
        "query_usate": traccia.get("query_usate", risultato.get("query_usate", [domanda["domanda"]])),
        "chiamate": traccia.get("chiamate", []),
        "durata_ms": traccia.get("durata_ms"),
        "ripieghi": traccia.get("ripieghi", []),
        "soglia_bassa": traccia.get("soglia_bassa", 0.0),
        "soglia_alta": traccia.get("soglia_alta", 0.0),
        "direttiva_filtro": domanda.get("direttiva_filtro"),
    }
    if tipo == "composta":
        riga["copertura"] = {"trovate": sum(any(pertinente(p, f) for p in passaggi) for f in fonti),
                             "attese": len(fonti)}
    return riga


def tabella_markdown(righe: list[dict], config: Configurazione, k: int, quando: str) -> str:
    semplici = [r for r in righe if r.get("tipo", "semplice") == "semplice" and r["con_risposta"]]
    composte = [r for r in righe if r.get("tipo") == "composta"]
    senza = [r for r in righe if not r["con_risposta"]]
    trovate = sum(r["nei_primi_k"] for r in semplici)
    vuota = lambda r: r["esito_ricerca"] == "nessun_risultato"
    fmt = lambda x: "—" if x is None else f"{x:.3f}"
    filtro = ("filtro per direttiva per domanda" if any(r.get("direttiva_filtro") is not None for r in righe)
              else "nessun filtro per direttiva")
    testa = [
        f"# Valutazione del retrieval — {quando}",
        "",
        f"- Modalità di ricerca: `{config.modalita}`",
        f"- Modello di embedding: `{config.embedding_modello}` (prefissi `{config.prefisso_documento.strip()}` / "
        f"`{config.prefisso_domanda.strip()}`)",
        f"- Chunking: `{config.chunk_strategia}`, {config.chunk_dimensione} caratteri, overlap {config.chunk_overlap}",
        f"- Arricchimento del testo indicizzato: `{config.embedding_arricchimento}` (uguale a quello registrato "
        "nella collezione)",
        f"- Collezione: `{config.qdrant_collezione}` · top-k = {k} · {filtro} · {_testo_soglie(config)}",
        f"- **Fonte attesa trovata nei primi {k} in {trovate} casi su {len(semplici)}**",
    ]
    if composte:
        testa.append(f"- Copertura delle domande composte: {sum(r['copertura']['trovate'] for r in composte)} fonti "
                     f"su {sum(r['copertura']['attese'] for r in composte)}")
    testa += [f"- Liste vuote corrette (senza risposta nel corpus): {sum(map(vuota, senza))} su {len(senza)} · "
              f"errate (con fonte attesa): {sum(vuota(r) for r in righe if r['con_risposta'])}",
              "",
              "| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | "
              "Primi risultati (id · p.) | Query usate | Durata (ms) | Ripieghi | Osservazioni |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    corpo = []
    for r in righe:
        primi = ", ".join(f"{x['id']} · {x['pagina']}" for x in r["risultati"][:3])
        if r.get("tipo") == "composta":
            nei_k = f"{r['copertura']['trovate']} su {r['copertura']['attese']}"
        else:
            nei_k = "sì" if r["nei_primi_k"] else ("—" if not r["con_risposta"] else "no")
        query = "<br>".join(r.get("query_usate", [])[1:]) or "solo la domanda"
        durata = "—" if r.get("durata_ms") is None else str(r["durata_ms"])
        corpo.append(f"| {r['domanda']} | {r['fonte_attesa']} | {r['posizione'] or ('—' if not r['con_risposta'] else 'assente')} "
                     f"| {fmt(r['punteggio_pertinente'])} | {fmt(r['punteggio_migliore'])} "
                     f"| {nei_k} | {primi} | {query} | {durata} | {', '.join(r.get('ripieghi', [])) or '—'} | |")
    return "\n".join(testa + corpo) + "\n"


def _soglie_attive(config: Configurazione) -> bool:
    return bool(config.soglia_bassa or config.soglia_alta)


def _testo_soglie(config: Configurazione) -> str:
    if not _soglie_attive(config):
        return "soglie sullo score: nessuna (0 e 0)"
    return (f"soglie sullo score: bassa {formatta_soglia(config.soglia_bassa)} · "
            f"alta {formatta_soglia(config.soglia_alta)}")


def verifica_arricchimento(config: Configurazione, client) -> None:
    """La valutazione vale per la collezione interrogata: il suo arricchimento deve essere quello configurato,
    altrimenti tabella e nome del file attribuirebbero i risultati alla configurazione sbagliata."""
    try:
        metadati = leggi_metadati(client, config)
    except QdrantNonRaggiungibile as errore:
        raise RuntimeError(str(errore)) from None
    if metadati is not None and arricchimento_registrato(metadati) != config.embedding_arricchimento:
        raise RuntimeError(
            f"La collezione {config.qdrant_collezione} è indicizzata con arricchimento "
            f"{arricchimento_registrato(metadati)!r}, la configurazione usa {config.embedding_arricchimento!r}: "
            "impostare EMBEDDING_ARRICCHIMENTO come la collezione oppure rieseguire 'python -m rag.ingestion'.")


def leggi_domande(percorsi: list[Path]) -> list[dict]:
    domande = []
    for percorso in percorsi:
        try:
            domande += json.loads(Path(percorso).read_text(encoding="utf-8"))["domande"]
        except (OSError, json.JSONDecodeError, KeyError) as errore:
            raise RuntimeError(f"File delle domande non leggibile: {percorso} ({errore}).") from None
    return domande


def _nome(config: Configurazione, k: int, adesso: datetime) -> str:
    return (f"{adesso:%Y-%m-%d_%H%M}_{config.embedding_modello.replace('/', '-')}_"
            f"{config.chunk_strategia}-{config.chunk_dimensione}-{config.chunk_overlap}_"
            f"arr-{config.embedding_arricchimento}_mod-{config.modalita}"
            + (f"_soglie-{formatta_soglia(config.soglia_bassa)}-{formatta_soglia(config.soglia_alta)}"
               if _soglie_attive(config) else "")
            + f"_k{k}")


def esegui(config: Configurazione, k: int, domande_path: Path | list[Path] | None = None,
           cartella: Path = CARTELLA_RISULTATI, adesso: datetime | None = None,
           **dipendenze) -> tuple[list[dict], Path]:
    """Valuta le domande nella modalità della configurazione e scrive `<nome>_mod-<m>_k<k>.md` e `.jsonl`
    (`<nome>_mod-<m>_soglie-<bassa>-<alta>_k<k>` quando le soglie non sono entrambe 0).
    Di default le domande sono quelle di domande.json più le composte."""
    dipendenze["client"] = dipendenze.get("client") or crea_client(config)
    verifica_arricchimento(config, dipendenze["client"])
    percorsi = ([FILE_DOMANDE, FILE_DOMANDE_COMPOSTE] if domande_path is None
                else [domande_path] if isinstance(domande_path, (str, Path)) else list(domande_path))
    righe = []
    for d in leggi_domande(percorsi):
        risultato, traccia = cerca_con_traccia(d["domanda"], d.get("direttiva_filtro"), k=k, config=config,
                                               **dipendenze)
        if risultato["esito"] == "errore":
            raise RuntimeError(f"Ricerca fallita per «{d['domanda']}»: {risultato['messaggio']}")
        righe.append(valuta_domanda(d, risultato, k, traccia))
    adesso = adesso or datetime.now()
    nome = _nome(config, k, adesso)
    cartella.mkdir(parents=True, exist_ok=True)
    md = cartella / f"{nome}.md"
    md.write_text(tabella_markdown(righe, config, k, f"{adesso:%d/%m/%Y %H:%M}"), encoding="utf-8")
    with open(cartella / f"{nome}.jsonl", "w", encoding="utf-8") as f:
        for r in righe:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return righe, md


def esegui_tutte(config: Configurazione, k: int, domande_path: Path | list[Path] | None = None,
                 cartella: Path = CARTELLA_RISULTATI, **dipendenze) -> tuple[list[Path], Path]:
    """Le quattro modalità sulle stesse domande (base per prima, riferimento del confronto), poi
    `confronto_modalita_<data>.md` scritto dalla stessa funzione di rag.confronto."""
    adesso = datetime.now()
    jsonl = []
    for m in MODALITA:
        _, md = esegui(dataclasses.replace(config, modalita=m), k, domande_path, cartella, adesso, **dipendenze)
        jsonl.append(md.with_suffix(".jsonl"))
    confronto = confronta_molti({p.name: leggi(p) for p in jsonl})
    uscita = cartella / f"confronto_modalita_{adesso:%Y-%m-%d_%H%M}.md"
    uscita.write_text(f"# Confronto delle modalità di retrieval — {adesso:%d/%m/%Y %H:%M}\n\n"
                      f"Comando: `python -m rag.valutazione --k {k} --modalita tutte`\n\n"
                      + markdown_molti(confronto), encoding="utf-8")
    return jsonl, uscita


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valutazione del retrieval sulle domande con fonte attesa.")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--modalita", choices=(*MODALITA, "tutte"),
                        help="modalità di ricerca (default: RICERCA_MODALITA); 'tutte' esegue le quattro e le confronta")
    parser.add_argument("--domande", type=Path, nargs="+",
                        help="file delle domande (default: domande.json e domande_composte.json)")
    argomenti = parser.parse_args(argv)
    try:
        config = carica()
        if argomenti.modalita == "tutte":
            jsonl, uscita = esegui_tutte(config, argomenti.k, argomenti.domande)
            print(uscita.read_text(encoding="utf-8"))
            print("Dettaglio:\n" + "\n".join(f"  {p}" for p in jsonl) + f"\nConfronto: {uscita}")
            return 0
        if argomenti.modalita:
            config = dataclasses.replace(config, modalita=argomenti.modalita)
        righe, md = esegui(config, argomenti.k, argomenti.domande)
    except (ConfigurazioneNonValida, RuntimeError) as errore:
        print(f"ERRORE: {errore}", file=sys.stderr)
        return 1
    print(md.read_text(encoding="utf-8"))
    print(f"Tabella: {md}\nDettaglio: {md.with_suffix('.jsonl')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
