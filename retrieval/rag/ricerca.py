"""Ricerca semantica nelle linee guida CREA, indipendente dall'agente (design D12, D14).

`cerca(query, direttiva, k)` ha la firma del futuro strumento MCP `cerca_linee_guida` e restituisce
sempre il dizionario del contratto 1 (docs/contratti.md): gli errori previsti sono dati, non eccezioni.

    python -m rag.ricerca "Quanto sale al giorno?" --direttiva 7 --k 3 [--tabella si|no] [--json]

Il filtro `contiene_tabella` è solo un argomento per nome: non fa parte dello schema concordato del
futuro strumento MCP. Descrive la struttura del chunk, non la sua affidabilità.

La modalità si legge da RICERCA_MODALITA (change rag-advanced-retrieval, design D1): `base` è la sola ricerca
vettoriale, senza modello generativo; `riscrittura`, `reranking` ed `entrambe` aggiungono le fasi di
rag/avanzata.py prima e dopo la stessa ricerca vettoriale.

Soglie sullo score (change rag-soglie-affidabilita, D1–D4), in un solo punto e uguali in tutte le modalità: dopo la
fusione e prima del reranking si escludono i candidati con punteggio sotto RICERCA_SOGLIA_BASSA (se non resta nulla,
lista vuota dichiarata); ogni passaggio finale ha `affidabilita` "alta" o "media" rispetto a RICERCA_SOGLIA_ALTA.
Il punteggio è la similarità coseno di Qdrant e non dimostra che il passaggio contenga la risposta, nemmeno quando
l'affidabilità è "alta": le soglie tolgono solo i casi netti e segnalano quelli incerti.
"""

import argparse
import json
import logging
import sys
import time

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from rag.configurazione import Configurazione, ConfigurazioneNonValida, carica, formatta_soglia
from rag.documento import TITOLI_DIRETTIVE
from rag.avanzata import MESSAGGIO_ASTENSIONE, componi_nota, fondi, rerank, riscrivi
from rag.embedding import EmbeddingNonDisponibile, FunzioneEmbedding, client_lm_studio
from rag.generativo import FunzioneGenerativa, client_generativo
from rag.indice import QdrantNonRaggiungibile, crea_client, errore_connessione, in_aggiornamento, leggi_metadati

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
          embed: FunzioneEmbedding | None = None, client: QdrantClient | None = None,
          genera: FunzioneGenerativa | None = None) -> dict:
    """Top-k passaggi per la domanda, con filtri facoltativi (direttiva, contiene_tabella) applicati da Qdrant
    durante la ricerca. Scrive una riga di log per ricerca e restituisce solo il risultato del contratto."""
    risultato, traccia = cerca_con_traccia(query, direttiva, k, contiene_tabella=contiene_tabella, config=config,
                                           embed=embed, client=client, genera=genera)
    compatto = {"separators": (",", ":"), "ensure_ascii": False}
    log.info("strumento=cerca_linee_guida argomenti=%s esito=%s codice=%s passaggi=%d durata_ms=%d "
             "modalita=%s query_generate=%s query_usate=%s candidati=%d esclusi_soglia=%d soglia_bassa=%s "
             "soglia_alta=%s id=%s chiamate=%s ripieghi=%s",
             json.dumps({"query": query, "direttiva": direttiva, "k": k, "contiene_tabella": contiene_tabella},
                        ensure_ascii=False),
             risultato["esito"], risultato.get("codice", "-"), len(risultato["passaggi"]), traccia["durata_ms"],
             traccia["modalita"], json.dumps(traccia["query_generate"], **compatto),
             json.dumps(traccia["query_usate"], **compatto), traccia["candidati"], traccia["esclusi_soglia"],
             formatta_soglia(traccia["soglia_bassa"]), formatta_soglia(traccia["soglia_alta"]),
             json.dumps(traccia["id_finali"], **compatto), json.dumps(traccia["chiamate"], **compatto),
             json.dumps(traccia["ripieghi"], **compatto))
    return risultato


def cerca_con_traccia(query, direttiva=None, k=None, *, contiene_tabella: bool | None = None,
                      config: Configurazione | None = None, embed: FunzioneEmbedding | None = None,
                      client: QdrantClient | None = None,
                      genera: FunzioneGenerativa | None = None) -> tuple[dict, dict]:
    """Ricerca con le fasi della modalità configurata (design D1): validazione → controlli sulla collezione →
    riscrittura → embedding → ricerche vettoriali → fusione → reranking. Restituisce (risultato, traccia).

    Gli errori della richiesta e della collezione arrivano prima di qualsiasi chiamata al modello generativo;
    un fallimento del modello generativo non è mai un errore, ma un ripiego dichiarato nella nota."""
    inizio = time.perf_counter()
    config = config or carica()
    traccia = {"modalita": config.modalita, "query_generate": [], "query_usate": [], "candidati": 0,
               "esclusi_soglia": 0, "soglia_bassa": config.soglia_bassa, "soglia_alta": config.soglia_alta,
               "id_finali": [], "chiamate": [], "ripieghi": [], "durata_ms": 0}

    def fine(risultato: dict) -> tuple[dict, dict]:
        traccia["id_finali"] = [p["id"] for p in risultato["passaggi"]]
        traccia["ripieghi"] = [c["fase"] for c in traccia["chiamate"] if c["esito"] == "ripiego"]
        traccia["durata_ms"] = round((time.perf_counter() - inizio) * 1000)
        if risultato["esito"] != "errore":                       # gli errori restano nella forma di prima
            risultato.update(modalita=config.modalita, query_usate=traccia["query_usate"])
        return risultato, traccia

    errore, k, nota = _valida(query, direttiva, k, config, contiene_tabella)
    if errore is not None:
        return fine(errore)
    query = query.strip()
    filtri = {c: v for c, v in {"direttiva": None if direttiva is None else int(direttiva),
                                "contiene_tabella": contiene_tabella}.items() if v is not None}
    client = client or crea_client(config)
    metadati, errore = _controlla_collezione(config, client)
    if errore is not None:
        return fine({**errore, "nota": nota})

    if config.modalita in ("riscrittura", "entrambe"):
        genera = genera or client_generativo(config)
        traccia["query_usate"], traccia["query_generate"], chiamata = riscrivi(query, genera, config)
        traccia["chiamate"] += [chiamata] if chiamata else []
    else:
        traccia["query_usate"] = [query]

    embed = embed or client_lm_studio(config)
    try:  # un solo lotto per tutte le query, con lo stesso prefisso della domanda (in base: un solo testo)
        vettori = embed([config.prefisso_domanda + q for q in traccia["query_usate"]])
    except EmbeddingNonDisponibile as e:
        return fine(_errore("embedding_non_raggiungibile", str(e), nota))
    for vettore in vettori:
        if len(vettore) != metadati.get("dimensione"):
            return fine(_errore("modello_incompatibile",
                                f"Il vettore della domanda ha dimensione {len(vettore)}, la collezione "
                                f"{metadati.get('dimensione')}: reindicizzare con 'python -m rag.ingestion --ricrea' "
                                "o correggere il modello configurato.", nota))

    # in base la chiamata resta quella di prima (limit=k): con HNSW un limit più alto può cambiare l'ordine
    limite = k if config.modalita == "base" else max(config.candidati, k)
    liste = []
    for vettore in vettori:
        punti, errore = _cerca_vettore(vettore, filtri, limite, config, client)
        if errore is not None:
            return fine({**errore, "nota": nota})
        liste.append([_passaggio(p) for p in punti])
    candidati = fondi(liste) if config.modalita in ("riscrittura", "entrambe") else liste[0]
    traccia["candidati"] = len(candidati)
    # soglia bassa (D2): un solo punto, dopo la fusione e prima del reranking, sul punteggio coseno restituito
    ammessi = [p for p in candidati if p["punteggio"] >= config.soglia_bassa]
    traccia["esclusi_soglia"] = len(candidati) - len(ammessi)
    sotto_soglia = bool(candidati) and not ammessi                # c'erano candidati, ma nessuno è abbastanza simile
    candidati = ammessi

    astensione = False
    if config.modalita in ("reranking", "entrambe") and candidati:
        genera = genera or client_generativo(config)
        passaggi, chiamata = rerank(query, candidati, k, genera, config)
        traccia["chiamate"].append(chiamata)
        astensione = not passaggi                               # lista vuota del modello: nessuno pertinente
    else:
        passaggi = candidati[:k]
    passaggi = [_con_affidabilita(p, config.soglia_alta) for p in passaggi]          # D3, ordine invariato
    media = [p["id"] for p in passaggi if p["affidabilita"] == "media"]
    nota = componi_nota(nota, traccia["chiamate"], media, config.soglia_alta)

    if astensione:
        return fine({"esito": "nessun_risultato", "messaggio": MESSAGGIO_ASTENSIONE, "passaggi": [], "nota": nota})
    if not passaggi:
        filtro_txt = "".join([f" nella direttiva {filtri['direttiva']}" if "direttiva" in filtri else "",
                              {True: " tra i chunk con tabella", False: " tra i chunk senza tabella"}
                              .get(filtri.get("contiene_tabella"), "")])
        messaggio = (f"Nessun passaggio{filtro_txt} raggiunge la soglia di pertinenza "
                     f"({formatta_soglia(config.soglia_bassa)}): le linee guida non offrono evidenze sufficienti "
                     "per questa domanda." if sotto_soglia else f"Nessun passaggio trovato{filtro_txt}.")
        return fine({"esito": "nessun_risultato", "messaggio": messaggio, "passaggi": [], "nota": nota})
    return fine({"esito": "ok", "messaggio": f"Trovati {len(passaggi)} passaggi.", "passaggi": passaggi,
                 "nota": nota})


def _controlla_collezione(config: Configurazione, client: QdrantClient) -> tuple[dict | None, dict | None]:
    """Restituisce (metadati, errore): collezione raggiungibile, presente, completa e indicizzata con il modello
    e il prefisso configurati. L'errore ha `nota` None: la imposta chi chiama."""
    try:
        metadati = leggi_metadati(client, config)
    except QdrantNonRaggiungibile as e:
        return None, _errore("qdrant_non_raggiungibile", str(e))
    if metadati is None:
        return None, _errore("collezione_assente",
                             f"La collezione {config.qdrant_collezione} non esiste in Qdrant ({config.qdrant_url}): "
                             "eseguire l'ingestion con 'python -m rag.ingestion' dalla cartella retrieval/.")
    if in_aggiornamento(metadati):
        return None, _errore("collezione_in_aggiornamento",
                             f"La collezione {config.qdrant_collezione} è in aggiornamento o un'ingestion si è "
                             "interrotta durante la scrittura: i suoi punti non sono coerenti. Rieseguire "
                             "'python -m rag.ingestion' dalla cartella retrieval/ fino in fondo.")
    if (metadati.get("modello_embedding"), metadati.get("prefisso_domanda")) != (config.embedding_modello,
                                                                                  config.prefisso_domanda):
        return None, _errore("modello_incompatibile",
                             f"La collezione è stata indicizzata con il modello {metadati.get('modello_embedding')!r} "
                             f"(prefisso domanda {metadati.get('prefisso_domanda')!r}), la configurazione usa "
                             f"{config.embedding_modello!r} (prefisso {config.prefisso_domanda!r}): correggere la "
                             "configurazione o reindicizzare con 'python -m rag.ingestion --ricrea'.")
    return metadati, None


def _cerca_vettore(vettore: list[float], filtri: dict, limite: int, config: Configurazione,
                   client: QdrantClient) -> tuple[list, dict | None]:
    """Restituisce (punti, errore): una query_points con i filtri della richiesta applicati da Qdrant."""
    # nessun filtro -> query_filter=None, la stessa chiamata della baseline
    filtro = models.Filter(must=[models.FieldCondition(key=campo, match=models.MatchValue(value=valore))
                                 for campo, valore in filtri.items()]) if filtri else None
    try:
        return client.query_points(config.qdrant_collezione, query=vettore, query_filter=filtro,
                                   limit=limite, with_payload=True).points, None
    except ResponseHandlingException:
        return [], _errore("qdrant_non_raggiungibile", str(errore_connessione(config)))
    except UnexpectedResponse as e:
        return [], _errore("collezione_assente",
                           f"Errore di Qdrant sulla collezione {config.qdrant_collezione}: {e.status_code}.")


def _passaggio(punto) -> dict:
    return {**{campo: punto.payload.get(campo) for campo in CAMPI_PASSAGGIO}, "punteggio": round(punto.score, 4)}


def _con_affidabilita(passaggio: dict, soglia_alta: float) -> dict:
    """Copia del passaggio con `affidabilita` subito dopo `punteggio` (D3)."""
    nuovo = {}
    for campo, valore in passaggio.items():
        nuovo[campo] = valore
        if campo == "punteggio":
            nuovo["affidabilita"] = "alta" if valore >= soglia_alta else "media"
    return nuovo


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
