"""Ricerca semantica nelle linee guida CREA, indipendente dall'agente (design D12, D14).

`cerca(query, direttiva, k)` ha la firma del futuro strumento MCP `cerca_linee_guida` e restituisce
sempre il dizionario del contratto 1 (docs/contratti.md): gli errori previsti sono dati, non eccezioni.

    python -m rag.ricerca "Quanto sale al giorno?" --direttiva 7 --k 3 [--tabella si|no] [--json]

Il filtro `contiene_tabella` è solo un argomento per nome: non fa parte dello schema concordato del
futuro strumento MCP. Descrive la struttura del chunk, non la sua affidabilità.

Nessun modello generativo e nessuna soglia: il punteggio è la similarità coseno di Qdrant e non
dimostra che il passaggio contenga la risposta.
"""

import argparse
import json
import logging
import sys
import time

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from rag.configurazione import Configurazione, ConfigurazioneNonValida, carica
from rag.embedding import EmbeddingNonDisponibile, FunzioneEmbedding, client_lm_studio, embed_domanda
from rag.indice import QdrantNonRaggiungibile, crea_client, errore_connessione, in_aggiornamento, leggi_metadati
from rag.struttura import TITOLI_DIRETTIVE

log = logging.getLogger("rag.ricerca")

CAMPI_PASSAGGIO = ("id", "testo", "documento", "direttiva", "titolo_direttiva", "sezione", "pagina",
                   "pagina_fine", "pagina_pdf", "contiene_tabella", "qualita_estrazione")


def _errore(codice: str, messaggio: str, nota: str | None = None) -> dict:
    return {"esito": "errore", "codice": codice, "messaggio": messaggio, "passaggi": [], "nota": nota}


def _elenco_direttive() -> str:
    return "; ".join(f"{n} = {t}" for n, t in TITOLI_DIRETTIVE.items())


def _valida(query, direttiva, k, config: Configurazione, contiene_tabella=None) -> tuple[dict | None, int, str | None]:
    """Restituisce (errore o None, k effettivo, nota)."""
    if not isinstance(query, str) or not query.strip():
        return _errore("query_vuota", "La domanda è vuota: indicare una domanda non vuota."), 0, None
    if contiene_tabella is not None and not isinstance(contiene_tabella, bool):
        return _errore("filtro_non_valido", f"contiene_tabella deve essere vero, falso o assente, "
                                            f"ricevuto {contiene_tabella!r}."), 0, None
    if direttiva is not None:
        if isinstance(direttiva, bool) or not isinstance(direttiva, (int, str)) or not str(direttiva).strip().isdigit() \
                or int(direttiva) not in TITOLI_DIRETTIVE:
            return _errore("direttiva_non_valida",
                           f"Direttiva {direttiva!r} inesistente. Valori validi (numero = titolo): {_elenco_direttive()}."), 0, None
    if k is None:
        k = config.k_default
    if isinstance(k, bool) or not isinstance(k, (int, str)) or not str(k).strip().isdigit() or int(k) < 1:
        return _errore("k_non_valido", f"k deve essere un intero da 1 a {config.k_max}, ricevuto {k!r}."), 0, None
    k, nota = int(k), None
    if k > config.k_max:
        nota = f"k ridotto da {k} a {config.k_max}, il massimo consentito."
        k = config.k_max
    return None, k, nota


def cerca(query, direttiva=None, k=None, *, contiene_tabella: bool | None = None, config: Configurazione | None = None,
          embed: FunzioneEmbedding | None = None, client: QdrantClient | None = None) -> dict:
    """Top-k passaggi per la domanda, con filtri facoltativi (direttiva, contiene_tabella) applicati da Qdrant
    durante la ricerca."""
    inizio = time.perf_counter()
    config = config or carica()
    errore, k_effettivo, nota = _valida(query, direttiva, k, config, contiene_tabella)
    if errore is None:
        filtri = {"direttiva": None if direttiva is None else int(direttiva), "contiene_tabella": contiene_tabella}
        risultato = _interroga(query.strip(), {c: v for c, v in filtri.items() if v is not None}, k_effettivo, nota,
                               config, embed or client_lm_studio(config), client or crea_client(config))
    else:
        risultato = errore
    log.info("strumento=cerca_linee_guida argomenti=%s esito=%s codice=%s passaggi=%d durata_ms=%d",
             json.dumps({"query": query, "direttiva": direttiva, "k": k, "contiene_tabella": contiene_tabella},
                        ensure_ascii=False),
             risultato["esito"], risultato.get("codice", "-"), len(risultato["passaggi"]),
             round((time.perf_counter() - inizio) * 1000))
    return risultato


def _interroga(query: str, filtri: dict, k: int, nota: str | None, config: Configurazione,
               embed: FunzioneEmbedding, client: QdrantClient) -> dict:
    try:
        metadati = leggi_metadati(client, config)
    except QdrantNonRaggiungibile as e:
        return _errore("qdrant_non_raggiungibile", str(e), nota)
    if metadati is None:
        return _errore("collezione_assente",
                       f"La collezione {config.qdrant_collezione} non esiste in Qdrant ({config.qdrant_url}): "
                       "eseguire l'ingestion con 'python -m rag.ingestion' dalla cartella retrieval/.", nota)
    if in_aggiornamento(metadati):
        return _errore("collezione_in_aggiornamento",
                       f"La collezione {config.qdrant_collezione} è in aggiornamento o un'ingestion si è interrotta "
                       "durante la scrittura: i suoi punti non sono coerenti. Rieseguire 'python -m rag.ingestion' "
                       "dalla cartella retrieval/ fino in fondo.", nota)
    if (metadati.get("modello_embedding"), metadati.get("prefisso_domanda")) != (config.embedding_modello,
                                                                                  config.prefisso_domanda):
        return _errore("modello_incompatibile",
                       f"La collezione è stata indicizzata con il modello {metadati.get('modello_embedding')!r} "
                       f"(prefisso domanda {metadati.get('prefisso_domanda')!r}), la configurazione usa "
                       f"{config.embedding_modello!r} (prefisso {config.prefisso_domanda!r}): correggere la "
                       "configurazione o reindicizzare con 'python -m rag.ingestion --ricrea'.", nota)
    try:
        vettore = embed_domanda(embed, query, config.prefisso_domanda)
    except EmbeddingNonDisponibile as e:
        return _errore("embedding_non_raggiungibile", str(e), nota)
    if len(vettore) != metadati.get("dimensione"):
        return _errore("modello_incompatibile",
                       f"Il vettore della domanda ha dimensione {len(vettore)}, la collezione {metadati.get('dimensione')}: "
                       "reindicizzare con 'python -m rag.ingestion --ricrea' o correggere il modello configurato.", nota)
    # nessun filtro -> query_filter=None, la stessa chiamata della baseline
    filtro = models.Filter(must=[models.FieldCondition(key=campo, match=models.MatchValue(value=valore))
                                 for campo, valore in filtri.items()]) if filtri else None
    try:
        punti = client.query_points(config.qdrant_collezione, query=vettore, query_filter=filtro,
                                    limit=k, with_payload=True).points
    except ResponseHandlingException:
        return _errore("qdrant_non_raggiungibile", str(errore_connessione(config)), nota)
    except UnexpectedResponse as e:
        return _errore("collezione_assente", f"Errore di Qdrant sulla collezione {config.qdrant_collezione}: {e.status_code}.", nota)
    passaggi = [{**{campo: p.payload.get(campo) for campo in CAMPI_PASSAGGIO}, "punteggio": round(p.score, 4)}
                for p in punti]
    if not passaggi:
        filtro_txt = "".join([f" nella direttiva {filtri['direttiva']}" if "direttiva" in filtri else "",
                              {True: " tra i chunk con tabella", False: " tra i chunk senza tabella"}
                              .get(filtri.get("contiene_tabella"), "")])
        return {"esito": "nessun_risultato", "messaggio": f"Nessun passaggio trovato{filtro_txt}.",
                "passaggi": [], "nota": nota}
    return {"esito": "ok", "messaggio": f"Trovati {len(passaggi)} passaggi.", "passaggi": passaggi, "nota": nota}


def stampa_leggibile(risultato: dict, estratto: int = 220) -> str:
    righe = [f"Esito: {risultato['esito']} — {risultato['messaggio']}"]
    if risultato.get("nota"):
        righe.append(f"Nota: {risultato['nota']}")
    for i, p in enumerate(risultato["passaggi"], start=1):
        pagine = str(p["pagina"]) if p["pagina"] == p["pagina_fine"] else f"{p['pagina']}–{p['pagina_fine']}"
        testo = " ".join(p["testo"].split())
        righe += [f"\n{i}. [{p['id']}] punteggio {p['punteggio']:.4f} — direttiva {p['direttiva']} "
                  f"({p['titolo_direttiva']}) — {p['sezione']} — p. {pagine}"
                  + (" — tabella" if p["contiene_tabella"] else "")
                  + (" — estrazione degradata" if p["qualita_estrazione"] == "degradata" else ""),
                  f"   {testo[:estratto]}{'…' if len(testo) > estratto else ''}"]
    return "\n".join(righe)


def main(argv: list[str] | None = None, **dipendenze) -> int:
    parser = argparse.ArgumentParser(description="Ricerca nelle Linee guida CREA (senza agente).")
    parser.add_argument("domanda")
    parser.add_argument("--direttiva", help="numero della direttiva (1-13) a cui limitare la ricerca")
    parser.add_argument("--tabella", choices=("si", "no"),
                        help="solo chunk con tabella (si) o senza tabella (no); non indica affidabilità")
    parser.add_argument("--k", help="numero di passaggi (massimo configurato: RICERCA_K_MAX)")
    parser.add_argument("--json", action="store_true", help="stampa il risultato completo del contratto in JSON")
    argomenti = parser.parse_args(argv)
    try:
        config = dipendenze.pop("config", None) or carica()
    except ConfigurazioneNonValida as e:
        print(f"ERRORE: {e}", file=sys.stderr)
        return 1
    tabella = None if argomenti.tabella is None else argomenti.tabella == "si"
    risultato = cerca(argomenti.domanda, argomenti.direttiva, argomenti.k, contiene_tabella=tabella, config=config,
                      **dipendenze)
    print(json.dumps(risultato, ensure_ascii=False, indent=2) if argomenti.json else stampa_leggibile(risultato))
    return 1 if risultato["esito"] == "errore" else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", stream=sys.stderr)
    for rumoroso in ("httpx", "httpx2"):  # una sola riga di log per chiamata: quella della ricerca
        logging.getLogger(rumoroso).setLevel(logging.WARNING)
    sys.exit(main())
