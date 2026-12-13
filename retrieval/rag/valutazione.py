"""Valutazione riproducibile del retrieval (Lez. 7, design D15).

    python -m rag.valutazione --k 5

Per ogni domanda di valutazione/domande.json registra posizione e punteggio del primo passaggio
pertinente (stessa direttiva e pagine sovrapposte a quelle attese), il punteggio migliore e se la
fonte è nei primi k. Scrive una tabella Markdown e un JSONL in valutazione/risultati/.
Le osservazioni si aggiungono a mano nella tabella dopo l'esecuzione.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from rag.configurazione import CARTELLA_RETRIEVAL, Configurazione, ConfigurazioneNonValida, carica
from rag.indice import QdrantNonRaggiungibile, arricchimento_registrato, crea_client, leggi_metadati
from rag.ricerca import cerca

FILE_DOMANDE = CARTELLA_RETRIEVAL / "valutazione" / "domande.json"
CARTELLA_RISULTATI = CARTELLA_RETRIEVAL / "valutazione" / "risultati"


def pertinente(passaggio: dict, domanda: dict) -> bool:
    """Stessa direttiva e intervallo di pagine che si sovrappone alle pagine attese."""
    if domanda.get("direttiva_attesa") is None or passaggio["direttiva"] != domanda["direttiva_attesa"]:
        return False
    return any(passaggio["pagina"] <= p <= passaggio["pagina_fine"] for p in domanda["pagine_attese"])


def valuta_domanda(domanda: dict, risultato: dict, k: int) -> dict:
    passaggi = risultato["passaggi"]
    posizione = next((i for i, p in enumerate(passaggi, start=1) if pertinente(p, domanda)), None)
    return {
        "id": domanda["id"],
        "domanda": domanda["domanda"],
        "fonte_attesa": (f"dir. {domanda['direttiva_attesa']}, p. {', '.join(map(str, domanda['pagine_attese']))}"
                         if domanda.get("direttiva_attesa") else "nessuna (senza risposta nel corpus)"),
        "con_risposta": domanda.get("direttiva_attesa") is not None,
        "esito_ricerca": risultato["esito"],
        "posizione": posizione,
        "punteggio_pertinente": passaggi[posizione - 1]["punteggio"] if posizione else None,
        "punteggio_migliore": passaggi[0]["punteggio"] if passaggi else None,
        "nei_primi_k": posizione is not None,
        "k": k,
        "risultati": [{"posizione": i, "id": p["id"], "direttiva": p["direttiva"], "pagina": p["pagina"],
                       "pagina_fine": p["pagina_fine"], "sezione": p["sezione"], "punteggio": p["punteggio"]}
                      for i, p in enumerate(passaggi, start=1)],
    }


def tabella_markdown(righe: list[dict], config: Configurazione, k: int, quando: str) -> str:
    con_risposta = [r for r in righe if r["con_risposta"]]
    trovate = sum(r["nei_primi_k"] for r in con_risposta)
    fmt = lambda x: "—" if x is None else f"{x:.3f}"
    testa = [
        f"# Valutazione del retrieval — {quando}",
        "",
        f"- Modello di embedding: `{config.embedding_modello}` (prefissi `{config.prefisso_documento.strip()}` / "
        f"`{config.prefisso_domanda.strip()}`)",
        f"- Chunking: `{config.chunk_strategia}`, {config.chunk_dimensione} caratteri, overlap {config.chunk_overlap}",
        f"- Arricchimento del testo indicizzato: `{config.embedding_arricchimento}` (uguale a quello registrato "
        "nella collezione)",
        f"- Collezione: `{config.qdrant_collezione}` · top-k = {k} · nessun filtro per direttiva · nessuna soglia",
        f"- **Fonte attesa trovata nei primi {k} in {trovate} casi su {len(con_risposta)}**",
        "",
        "| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | Primi risultati (id · p.) | Osservazioni |",
        "|---|---|---|---|---|---|---|---|",
    ]
    corpo = []
    for r in righe:
        primi = ", ".join(f"{x['id']} · {x['pagina']}" for x in r["risultati"][:3])
        corpo.append(f"| {r['domanda']} | {r['fonte_attesa']} | {r['posizione'] or ('—' if not r['con_risposta'] else 'assente')} "
                     f"| {fmt(r['punteggio_pertinente'])} | {fmt(r['punteggio_migliore'])} "
                     f"| {'sì' if r['nei_primi_k'] else ('—' if not r['con_risposta'] else 'no')} | {primi} | |")
    return "\n".join(testa + corpo) + "\n"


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


def esegui(config: Configurazione, k: int, domande_path: Path = FILE_DOMANDE, cartella: Path = CARTELLA_RISULTATI,
           **dipendenze) -> tuple[list[dict], Path]:
    dipendenze["client"] = dipendenze.get("client") or crea_client(config)
    verifica_arricchimento(config, dipendenze["client"])
    domande = json.loads(Path(domande_path).read_text(encoding="utf-8"))["domande"]
    righe = []
    for d in domande:
        risultato = cerca(d["domanda"], k=k, config=config, **dipendenze)
        if risultato["esito"] == "errore":
            raise RuntimeError(f"Ricerca fallita per «{d['domanda']}»: {risultato['messaggio']}")
        righe.append(valuta_domanda(d, risultato, k))
    adesso = datetime.now()
    nome = (f"{adesso:%Y-%m-%d_%H%M}_{config.embedding_modello.replace('/', '-')}_"
            f"{config.chunk_strategia}-{config.chunk_dimensione}-{config.chunk_overlap}_"
            f"arr-{config.embedding_arricchimento}_k{k}")
    cartella.mkdir(parents=True, exist_ok=True)
    md = cartella / f"{nome}.md"
    md.write_text(tabella_markdown(righe, config, k, f"{adesso:%d/%m/%Y %H:%M}"), encoding="utf-8")
    with open(cartella / f"{nome}.jsonl", "w", encoding="utf-8") as f:
        for r in righe:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return righe, md


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valutazione del retrieval sulle domande con fonte attesa.")
    parser.add_argument("--k", type=int, default=5)
    argomenti = parser.parse_args(argv)
    try:
        config = carica()
        righe, md = esegui(config, argomenti.k)
    except (ConfigurazioneNonValida, RuntimeError) as errore:
        print(f"ERRORE: {errore}", file=sys.stderr)
        return 1
    print(md.read_text(encoding="utf-8"))
    print(f"Tabella: {md}\nDettaglio: {md.with_suffix('.jsonl')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
