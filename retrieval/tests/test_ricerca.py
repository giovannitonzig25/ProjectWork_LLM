"""Ricerca con Qdrant in memoria ed embedder finto: contratto, filtri, limiti ed errori espliciti."""

import json
import re

import pytest
from qdrant_client import QdrantClient

from rag.chunking import FORMATO_ID, genera_chunk
from rag.configurazione import carica
from rag.embedding import EmbeddingNonDisponibile
from rag.ingestion import indicizza
from rag.ricerca import cerca, main
from rag.struttura import Direttiva, Documento, Sezione
from tests.finti import EmbedderFinto

CAMPI = {"id", "testo", "documento", "direttiva", "titolo_direttiva", "sezione", "pagina", "pagina_fine",
         "pagina_pdf", "punteggio", "affidabilita", "contiene_tabella", "qualita_estrazione"}
# I test scritti prima delle soglie le disattivano: è il comportamento di prima (requisito «Soglie disattivabili»)
SENZA_SOGLIE = {"RICERCA_SOGLIA_BASSA": "0", "RICERCA_SOGLIA_ALTA": "0"}
# regex delle citazioni dell'agente (agente/grafo/citazioni.py su feature/agente), copiata per il controllo
CITAZIONE_AGENTE = re.compile(r"\[([^\[\]\s,]+(?:\s*,\s*[^\[\]\s,]+)*)\](?!\()")


def documento() -> Documento:
    def sez(d, n, testo):
        return Sezione(d, n, f"Sezione {n}", testo, [(0, 100 + d)])
    return Documento([
        Direttiva(6, "Zuccheri, dolci e bevande zuccherate: meno è meglio", 92, 100,
                  [sez(6, i, f"Gli zuccheri e il sale nei dolci, testo {i}.") for i in range(1, 4)]),
        Direttiva(7, "Il sale? Meno è meglio", 102, 110,
                  [sez(7, i, f"Il sale va ridotto a meno di 5 grammi al giorno, testo {i}.") for i in range(1, 8)]
                  + [sez(7, 8, "Tabella 7.1 Le fonti nascoste di sale\nPane, formaggi e salumi contengono sale.")]),
    ], [])


@pytest.fixture
def config():
    return carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto", **SENZA_SOGLIE})


@pytest.fixture
def indicizzato(config):
    client = QdrantClient(":memory:")
    indicizza(config, genera_chunk(documento(), "sezione", 1200, 200, "imp"), embed=EmbedderFinto(), client=client)
    return client


def test_contratto_e_ordinamento(config, indicizzato):
    r = cerca("Quanto sale al giorno?", config=config, embed=EmbedderFinto(), client=indicizzato)
    assert r["esito"] == "ok" and r["nota"] is None and len(r["passaggi"]) == 5      # k di default
    for p in r["passaggi"]:
        assert set(p) == CAMPI
        assert not p["testo"].startswith("search_")                                  # testo originale
    punteggi = [p["punteggio"] for p in r["passaggi"]]
    assert punteggi == sorted(punteggi, reverse=True)
    json.dumps(r)


def test_id_citabili_dall_agente(config, indicizzato):
    r = cerca("sale", config=config, embed=EmbedderFinto(), client=indicizzato)
    ids = [p["id"] for p in r["passaggi"]]
    risposta = "Meno di 5 g di sale " + " ".join(f"[{i}]" for i in ids) + f" [{ids[0]}, {ids[1]}]."
    estratti = {x.strip() for g in CITAZIONE_AGENTE.findall(risposta) for x in g.split(",")}
    assert estratti == set(ids) and all(FORMATO_ID.match(i) for i in ids)


def test_filtro_per_direttiva(config, indicizzato):
    r = cerca("Quanto sale al giorno?", direttiva=6, k=5, config=config, embed=EmbedderFinto(), client=indicizzato)
    assert r["esito"] == "ok" and len(r["passaggi"]) == 3                           # la 6 ha solo 3 chunk
    assert {p["direttiva"] for p in r["passaggi"]} == {6}
    r = cerca("sale", direttiva="7", k=5, config=config, embed=EmbedderFinto(), client=indicizzato)
    assert {p["direttiva"] for p in r["passaggi"]} == {7} and len(r["passaggi"]) == 5


def test_direttiva_senza_punti_e_nessun_risultato(config, indicizzato):
    r = cerca("sale", direttiva=12, config=config, embed=EmbedderFinto(), client=indicizzato)
    assert r["esito"] == "nessun_risultato" and r["passaggi"] == [] and "codice" not in r


@pytest.mark.parametrize("query", ["", "   ", None])
def test_query_vuota_senza_chiamare_l_embedder(config, indicizzato, query):
    finto = EmbedderFinto()
    r = cerca(query, config=config, embed=finto, client=indicizzato)
    assert (r["esito"], r["codice"], r["passaggi"]) == ("errore", "query_vuota", [])
    assert finto.chiamate == []


@pytest.mark.parametrize("direttiva", [14, 0, "sale", True])
def test_direttiva_inesistente_elenca_i_valori_validi(config, indicizzato, direttiva):
    r = cerca("sale", direttiva=direttiva, config=config, embed=EmbedderFinto(), client=indicizzato)
    assert r["codice"] == "direttiva_non_valida"
    assert "1 = Controlla il peso" in r["messaggio"] and "13 = Sostenibilità" in r["messaggio"]


def test_k_ridotto_con_nota_e_k_non_valido(config, indicizzato):
    r = cerca("sale", k=50, config=config, embed=EmbedderFinto(), client=indicizzato)
    assert r["esito"] == "ok" and len(r["passaggi"]) == 10 and r["nota"] == "k ridotto da 50 a 10, il massimo consentito."
    for k in (0, -1, "tre"):
        assert cerca("sale", k=k, config=config, embed=EmbedderFinto(), client=indicizzato)["codice"] == "k_non_valido"


def test_collezione_assente(config):
    r = cerca("sale", config=config, embed=EmbedderFinto(), client=QdrantClient(":memory:"))
    assert r["codice"] == "collezione_assente" and "python -m rag.ingestion" in r["messaggio"]


def test_collezione_vuota(config):
    client = QdrantClient(":memory:")
    indicizza(config, genera_chunk(documento(), "sezione", 1200, 200, "imp"), embed=EmbedderFinto(), client=client)
    client.delete("prova", points_selector=[str(p.id) for p in client.scroll("prova", limit=100)[0]])
    r = cerca("sale", config=config, embed=EmbedderFinto(), client=client)
    assert r["esito"] == "nessun_risultato" and r["passaggi"] == []
    # con le soglie attive il messaggio resta quello della collezione vuota, senza riferimenti alla soglia
    soglie = carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto",
                     "RICERCA_SOGLIA_BASSA": "0.70", "RICERCA_SOGLIA_ALTA": "0.74"})
    r = cerca("sale", config=soglie, embed=EmbedderFinto(), client=client)
    assert r == {**r, "esito": "nessun_risultato", "messaggio": "Nessun passaggio trovato.", "passaggi": []}
    assert "codice" not in r and r["nota"] is None


def test_qdrant_non_raggiungibile():
    config = carica({"QDRANT_URL": "http://127.0.0.1:9", "QDRANT_COLLEZIONE": "prova"})
    r = cerca("sale", config=config, embed=EmbedderFinto())
    assert r["codice"] == "qdrant_non_raggiungibile" and "http://127.0.0.1:9" in r["messaggio"]
    assert "Traceback" not in r["messaggio"]


def test_embedding_non_raggiungibile(config, indicizzato):
    guasto = EmbedderFinto(guasto=EmbeddingNonDisponibile("Il servizio di embedding non risponde (http://x)"))
    r = cerca("sale", config=config, embed=guasto, client=indicizzato)
    assert r["codice"] == "embedding_non_raggiungibile" and "http://x" in r["messaggio"]


def test_modello_incompatibile(indicizzato):
    altro = carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "altro-modello"})
    r = cerca("sale", config=altro, embed=EmbedderFinto(), client=indicizzato)
    assert r["codice"] == "modello_incompatibile"
    assert "modello-finto" in r["messaggio"] and "altro-modello" in r["messaggio"]


def test_cli_leggibile_e_json(config, indicizzato, capsys):
    assert main(["Quanto sale al giorno?", "--direttiva", "7", "--k", "3"], config=config,
                embed=EmbedderFinto(), client=indicizzato) == 0
    out = capsys.readouterr().out
    assert out.count("punteggio") == 3 and "[d7-s" in out and "direttiva 7" in out
    assert main(["sale", "--json"], config=config, embed=EmbedderFinto(), client=indicizzato) == 0
    assert json.loads(capsys.readouterr().out)["esito"] == "ok"
    assert main(["  "], config=config, embed=EmbedderFinto(), client=indicizzato) == 1


def test_filtro_per_tabelle_singolo_e_combinato(config, indicizzato):
    def cerca_t(**argomenti):
        return cerca("Quali alimenti contengono sale nascosto?", config=config, embed=EmbedderFinto(),
                     client=indicizzato, **argomenti)
    con = cerca_t(contiene_tabella=True, k=5)
    assert con["esito"] == "ok" and [p["id"] for p in con["passaggi"]] == ["d7-s8-c1"]   # unico chunk con tabella
    senza = cerca_t(contiene_tabella=False, k=10)
    assert senza["passaggi"] and not any(p["contiene_tabella"] for p in senza["passaggi"])
    combinato = cerca_t(contiene_tabella=True, direttiva=7)
    assert all(p["direttiva"] == 7 and p["contiene_tabella"] for p in combinato["passaggi"])
    vuoto = cerca_t(contiene_tabella=True, direttiva=6)
    assert vuoto["esito"] == "nessun_risultato" and vuoto["passaggi"] == []
    assert "direttiva 6" in vuoto["messaggio"] and "con tabella" in vuoto["messaggio"]
    # senza filtro: stessi passaggi, ordine e punteggi di una chiamata con il parametro esplicitamente assente
    assert cerca_t() == cerca_t(contiene_tabella=None)


@pytest.mark.parametrize("valore", ["forse", "si", 1, 0])
def test_filtro_tabella_non_valido_senza_chiamare_l_embedder(config, indicizzato, valore):
    finto = EmbedderFinto()
    r = cerca("sale", contiene_tabella=valore, config=config, embed=finto, client=indicizzato)
    assert (r["esito"], r["codice"]) == ("errore", "filtro_non_valido") and finto.chiamate == []


def test_cli_filtro_tabella(config, indicizzato, capsys):
    assert main(["sale", "--direttiva", "7", "--tabella", "si"], config=config, embed=EmbedderFinto(),
                client=indicizzato) == 0
    out = capsys.readouterr().out
    assert "[d7-s8-c1]" in out and "— tabella" in out and out.count("punteggio") == 1


def _punti(client):
    return sorted((str(p.id), p.payload["testo"]) for p in client.scroll("prova", limit=100)[0])


def test_cambio_di_arricchimento_con_upsert():
    base = {"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto"}
    indicizzato = QdrantClient(":memory:")
    indicizza(carica({**base, "EMBEDDING_ARRICCHIMENTO": "nessuno"}),
              genera_chunk(documento(), "sezione", 1200, 200, "imp"), embed=EmbedderFinto(), client=indicizzato)
    prima = _punti(indicizzato)
    titoli = carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto",
                     "EMBEDDING_ARRICCHIMENTO": "titoli", **SENZA_SOGLIE})
    finto = EmbedderFinto()
    nuovi = genera_chunk(documento(), "sezione", 1200, 200, "imp-titoli")
    indicizza(titoli, nuovi, embed=finto, client=indicizzato)          # senza ricrea
    assert _punti(indicizzato) == prima                               # stessi UUID, stesso testo originale
    inviati = [t for lotto in finto.chiamate for t in lotto]
    assert all(t.startswith("search_document: Direttiva ") and "\nSezione: " in t for t in inviati)
    assert any(t.startswith("search_document: Direttiva 7. Il sale? Meno è meglio\nSezione: Sezione 1\n\n")
               for t in inviati)
    metadati = indicizzato.get_collection("prova").config.metadata
    assert (metadati["arricchimento"], metadati["stato"]) == ("titoli", "completa")
    r = cerca("sale", config=titoli, embed=EmbedderFinto(), client=indicizzato)
    assert r["esito"] == "ok" and not any(p["testo"].startswith(("search_", "Direttiva ")) for p in r["passaggi"])


def test_upsert_interrotto_collezione_non_utilizzabile(config, indicizzato, monkeypatch):
    import rag.indice
    originale = rag.indice.QdrantClient.upsert
    chiamate = []

    def upsert_che_si_rompe(self, *argomenti, **opzioni):
        chiamate.append(1)
        if len(chiamate) > 1:                                         # il primo lotto passa, il secondo no
            raise rag.indice.ResponseHandlingException(Exception("connessione persa"))
        return originale(self, *argomenti, **opzioni)

    from rag.ingestion import ErroreIngestion
    nuovi = genera_chunk(documento(), "sezione", 1200, 200, "imp-nuova")
    monkeypatch.setattr(rag.indice, "LOTTO_UPSERT", 4)                    # 11 chunk -> 3 lotti
    monkeypatch.setattr(rag.indice.QdrantClient, "upsert", upsert_che_si_rompe)
    with pytest.raises(ErroreIngestion, match="in aggiornamento"):
        indicizza(config, nuovi, embed=EmbedderFinto(), client=indicizzato)
    r = cerca("sale", config=config, embed=EmbedderFinto(), client=indicizzato)
    assert (r["esito"], r["codice"]) == ("errore", "collezione_in_aggiornamento")
    monkeypatch.setattr(rag.indice.QdrantClient, "upsert", originale)
    indicizza(config, nuovi, embed=EmbedderFinto(), client=indicizzato)  # riesecuzione completa
    assert cerca("sale", config=config, embed=EmbedderFinto(), client=indicizzato)["esito"] == "ok"
    assert indicizzato.count("prova", exact=True).count == len(nuovi)


# --- modalità avanzate (change rag-advanced-retrieval, D1, D2, D7, D8) -------------------------------------

from rag.avanzata import MESSAGGIO_ASTENSIONE                                     # noqa: E402
from rag.generativo import GenerazioneNonRiuscita                                 # noqa: E402
from rag.ricerca import cerca_con_traccia                                        # noqa: E402
from tests.finti import GenerativoFinto                                          # noqa: E402

DOMANDA = "Quanto sale al giorno?"
CAMPI_ERRORE = {"esito", "codice", "messaggio", "passaggi", "nota"}


def conf(modalita: str, **altro) -> object:
    return carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto",
                   "RICERCA_MODALITA": modalita, **SENZA_SOGLIE, **altro})


def spia_query_points(client, monkeypatch) -> list[dict]:
    """Registra gli argomenti di ogni query_points, lasciando la ricerca reale (Qdrant in memoria)."""
    chiamate, originale = [], client.query_points

    def registra(*argomenti, **opzioni):
        chiamate.append(opzioni)
        return originale(*argomenti, **opzioni)
    monkeypatch.setattr(client, "query_points", registra)
    return chiamate


def _ids(risultato: dict) -> list[str]:
    return [p["id"] for p in risultato["passaggi"]]


def test_base_senza_modello_generativo_e_identica_alla_ricerca_vettoriale(indicizzato):
    config, finto, genera = conf("base"), EmbedderFinto(), GenerativoFinto()
    r = cerca(DOMANDA, k=4, config=config, embed=finto, client=indicizzato, genera=genera)
    vettore = EmbedderFinto().vettore(config.prefisso_domanda + DOMANDA)
    attesi = indicizzato.query_points("prova", query=vettore, limit=4, with_payload=True).points
    assert [(p["id"], p["punteggio"]) for p in r["passaggi"]] == [(p.payload["id"], round(p.score, 4)) for p in attesi]
    assert genera.chiamate == [] and finto.chiamate == [[config.prefisso_domanda + DOMANDA]]
    assert (r["modalita"], r["query_usate"]) == ("base", [DOMANDA])
    assert all("punteggio_rrf" not in p for p in r["passaggi"])


def test_modalita_assente_vale_base(config, indicizzato):
    r = cerca(DOMANDA, config=config, embed=EmbedderFinto(), client=indicizzato)
    assert (r["modalita"], r["query_usate"]) == ("base", [DOMANDA])


@pytest.mark.parametrize("modalita", ["riscrittura", "reranking", "entrambe"])
def test_errori_prima_del_modello_e_con_la_forma_di_prima(indicizzato, modalita):
    genera, finto = GenerativoFinto(), EmbedderFinto()
    vuota = cerca("   ", config=conf(modalita), embed=finto, client=indicizzato, genera=genera)
    assert (vuota["esito"], vuota["codice"]) == ("errore", "query_vuota") and set(vuota) == CAMPI_ERRORE
    assert_k = cerca("sale", k=0, config=conf(modalita), embed=finto, client=indicizzato, genera=genera)
    assert assert_k["codice"] == "k_non_valido" and set(assert_k) == CAMPI_ERRORE
    assente = cerca("sale", config=conf(modalita), embed=finto, client=QdrantClient(":memory:"), genera=genera)
    assert assente["codice"] == "collezione_assente" and set(assente) == CAMPI_ERRORE
    spento = cerca("sale", config=conf(modalita, QDRANT_URL="http://127.0.0.1:9"), embed=finto, genera=genera)
    assert spento["codice"] == "qdrant_non_raggiungibile" and set(spento) == CAMPI_ERRORE
    altro = cerca("sale", config=conf(modalita, EMBEDDING_MODELLO="altro"), embed=finto, client=indicizzato,
                  genera=genera)
    assert altro["codice"] == "modello_incompatibile" and set(altro) == CAMPI_ERRORE
    assert genera.chiamate == [] and finto.chiamate == []


def test_embedding_guasto_resta_un_errore_anche_dopo_la_riscrittura(indicizzato):
    genera = GenerativoFinto({"riscrittura": {"query": ["sale quotidiano"]}})
    guasto = EmbedderFinto(guasto=EmbeddingNonDisponibile("Il servizio di embedding non risponde (http://x)"))
    r = cerca(DOMANDA, config=conf("riscrittura"), embed=guasto, client=indicizzato, genera=genera)
    assert r["codice"] == "embedding_non_raggiungibile" and set(r) == CAMPI_ERRORE


def test_domanda_composta_scomposta(indicizzato):
    genera = GenerativoFinto({"riscrittura": {"query": ["sale nei formaggi", "zuccheri nei dolci"]}})
    r = cerca("Sale nei formaggi e zuccheri nei dolci?", config=conf("riscrittura"), embed=EmbedderFinto(),
              client=indicizzato, genera=genera)
    assert r["esito"] == "ok" and r["modalita"] == "riscrittura"
    assert r["query_usate"] == ["Sale nei formaggi e zuccheri nei dolci?", "sale nei formaggi", "zuccheri nei dolci"]
    assert genera.fasi() == ["riscrittura"]


def test_query_in_eccesso_o_ripetute(indicizzato):
    genera = GenerativoFinto({"riscrittura": {"query": ["", "QUANTO  sale al giorno?", "sale massimo", "grammi",
                                                        "etichette"]}})
    r = cerca(DOMANDA, config=conf("riscrittura"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    assert r["query_usate"] == [DOMANDA, "sale massimo", "grammi"]


def test_filtro_direttiva_e_candidati_su_ogni_query(indicizzato, monkeypatch):
    chiamate = spia_query_points(indicizzato, monkeypatch)
    genera = GenerativoFinto({"riscrittura": {"query": ["zuccheri nei dolci", "sale nei formaggi"]}})
    r = cerca(DOMANDA, direttiva=7, k=3, config=conf("riscrittura"), embed=EmbedderFinto(), client=indicizzato,
              genera=genera)
    assert len(chiamate) == 3 and all(c["limit"] == 15 for c in chiamate)        # max(RICERCA_CANDIDATI, k)
    for c in chiamate:
        [condizione] = c["query_filter"].must
        assert (condizione.key, condizione.match.value) == ("direttiva", 7)
    assert len(r["passaggi"]) == 3 and {p["direttiva"] for p in r["passaggi"]} == {7}


def test_candidati_almeno_k(indicizzato, monkeypatch):
    chiamate = spia_query_points(indicizzato, monkeypatch)
    genera = GenerativoFinto({"reranking": {"pertinenti": ["d7-s1-c1"]}})
    cerca(DOMANDA, k=8, config=conf("reranking", RICERCA_CANDIDATI="4"), embed=EmbedderFinto(),
          client=indicizzato, genera=genera)
    assert [c["limit"] for c in chiamate] == [8]


def test_base_usa_limit_k(indicizzato, monkeypatch):
    chiamate = spia_query_points(indicizzato, monkeypatch)
    cerca(DOMANDA, k=3, config=conf("base"), embed=EmbedderFinto(), client=indicizzato)
    assert [c["limit"] for c in chiamate] == [3]


def test_stesso_prefisso_e_un_solo_lotto_per_tutte_le_query(indicizzato):
    finto = EmbedderFinto()
    genera = GenerativoFinto({"riscrittura": {"query": ["sale massimo", "fonti di sale"]}})
    config = conf("riscrittura")
    cerca(DOMANDA, config=config, embed=finto, client=indicizzato, genera=genera)
    assert finto.chiamate == [[config.prefisso_domanda + q for q in (DOMANDA, "sale massimo", "fonti di sale")]]


@pytest.mark.parametrize("modalita,con_rrf", [("base", False), ("riscrittura", True), ("reranking", False),
                                              ("entrambe", True)])
def test_punteggio_rrf_solo_con_la_fusione(indicizzato, modalita, con_rrf):
    genera = GenerativoFinto({"riscrittura": {"query": ["sale massimo"]},
                              "reranking": {"pertinenti": ["d7-s2-c1", "d7-s1-c1"]}})
    r = cerca(DOMANDA, config=conf(modalita), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    assert r["esito"] == "ok" and r["modalita"] == modalita
    assert all(("punteggio_rrf" in p) is con_rrf for p in r["passaggi"])
    assert all(set(p) - {"punteggio_rrf"} == CAMPI for p in r["passaggi"])


def test_riscrittura_ordina_per_punteggio_rrf(indicizzato):
    genera = GenerativoFinto({"riscrittura": {"query": ["sale massimo", "zuccheri nei dolci"]}})
    r = cerca(DOMANDA, k=10, config=conf("riscrittura"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    rrf = [p["punteggio_rrf"] for p in r["passaggi"]]
    assert len(rrf) == 10 and rrf == sorted(rrf, reverse=True)


def test_ordine_del_reranker(indicizzato):
    genera = GenerativoFinto({"reranking": {"pertinenti": ["d7-s3-c1", "d7-s8-c1", "d7-s1-c1"]}})
    r = cerca(DOMANDA, k=5, config=conf("reranking"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    assert r["esito"] == "ok" and _ids(r) == ["d7-s3-c1", "d7-s8-c1", "d7-s1-c1"] and r["nota"] is None


def test_lista_vuota_del_reranker_e_un_astensione(indicizzato):
    genera = GenerativoFinto({"reranking": {"pertinenti": []}})
    r = cerca("Come si cucina il risotto?", config=conf("reranking"), embed=EmbedderFinto(), client=indicizzato,
              genera=genera)
    assert (r["esito"], r["passaggi"], r["messaggio"]) == ("nessun_risultato", [], MESSAGGIO_ASTENSIONE)
    assert "codice" not in r and r["modalita"] == "reranking"


def test_nessun_candidato_niente_reranking(indicizzato):
    genera = GenerativoFinto()
    r = cerca("sale", direttiva=12, config=conf("reranking"), embed=EmbedderFinto(), client=indicizzato,
              genera=genera)
    assert r["esito"] == "nessun_risultato" and "direttiva 12" in r["messaggio"] and genera.chiamate == []


def test_modello_non_raggiungibile_in_entrambe(indicizzato):
    vettoriale = cerca(DOMANDA, config=conf("base"), embed=EmbedderFinto(), client=indicizzato)
    guasto = GenerazioneNonRiuscita("errore", "modello non raggiungibile")
    genera = GenerativoFinto({"riscrittura": guasto, "reranking": guasto})
    r, traccia = cerca_con_traccia(DOMANDA, config=conf("entrambe"), embed=EmbedderFinto(), client=indicizzato,
                                   genera=genera)
    assert r["esito"] == "ok" and "codice" not in r and r["query_usate"] == [DOMANDA]
    assert _ids(r) == _ids(vettoriale)                                           # ordine della ricerca vettoriale
    assert r["nota"] == ("Riscrittura non riuscita (errore): usata solo la domanda originale. "
                         "Reranking non riuscito (errore): mantenuto l'ordine della ricerca.")
    assert traccia["ripieghi"] == ["riscrittura", "reranking"]


@pytest.mark.parametrize("risposta,motivo", [({"altro": 1}, "json_non_valido"),
                                             ({"pertinenti": ["d99-s1-c1"]}, "id_sconosciuti"),
                                             (GenerazioneNonRiuscita("timeout"), "timeout")])
def test_ripiego_del_reranker_sull_ordine_vettoriale(indicizzato, risposta, motivo):
    candidati = cerca(DOMANDA, k=10, config=conf("base"), embed=EmbedderFinto(), client=indicizzato)
    genera = GenerativoFinto({"reranking": risposta})
    r = cerca(DOMANDA, k=5, config=conf("reranking"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    assert r["esito"] == "ok" and _ids(r) == _ids(candidati)[:5]
    assert r["nota"] == f"Reranking non riuscito ({motivo}): mantenuto l'ordine della ricerca."


def test_nota_con_k_ridotto_e_ripiego(indicizzato):
    genera = GenerativoFinto({"riscrittura": GenerazioneNonRiuscita("timeout")})
    r = cerca(DOMANDA, k=50, config=conf("riscrittura"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    assert r["nota"] == ("k ridotto da 50 a 10, il massimo consentito. "
                         "Riscrittura non riuscita (timeout): usata solo la domanda originale.")


def test_traccia_completa(indicizzato):
    genera = GenerativoFinto({"riscrittura": {"query": ["Sale massimo", "sale massimo"]},
                              "reranking": {"pertinenti": ["d7-s2-c1"]}})
    r, traccia = cerca_con_traccia(DOMANDA, config=conf("entrambe"), embed=EmbedderFinto(), client=indicizzato,
                                   genera=genera)
    assert traccia["modalita"] == "entrambe"
    assert traccia["query_generate"] == ["Sale massimo", "sale massimo"]                     # grezze
    assert traccia["query_usate"] == [DOMANDA, "Sale massimo"] == r["query_usate"]
    assert traccia["candidati"] >= 5 and traccia["id_finali"] == ["d7-s2-c1"] == _ids(r)
    assert [(c["fase"], c["esito"]) for c in traccia["chiamate"]] == [("riscrittura", "ok"), ("reranking", "ok")]
    assert all(c["token_prompt"] == 100 and isinstance(c["durata_ms"], int) for c in traccia["chiamate"])
    assert traccia["ripieghi"] == [] and isinstance(traccia["durata_ms"], int)


def test_generativo_creato_solo_se_serve(indicizzato, monkeypatch):
    import rag.ricerca
    creati = []
    monkeypatch.setattr(rag.ricerca, "client_generativo",
                        lambda config: creati.append(config) or GenerativoFinto({"riscrittura": {"query": []}}))
    cerca(DOMANDA, config=conf("base"), embed=EmbedderFinto(), client=indicizzato)
    assert creati == []
    cerca(DOMANDA, config=conf("riscrittura"), embed=EmbedderFinto(), client=indicizzato)
    assert len(creati) == 1


# --- log e CLI (5.3) --------------------------------------------------------------------------------------

def _righe_ricerca(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "rag.ricerca"]


def test_log_una_riga_con_la_traccia(indicizzato, caplog, capsys):
    caplog.set_level("INFO", logger="rag.ricerca")
    genera = GenerativoFinto({"riscrittura": {"query": ["sale massimo"]},
                              "reranking": {"pertinenti": ["d7-s2-c1", "d7-s1-c1"]}})
    cerca(DOMANDA, config=conf("entrambe"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    [riga] = _righe_ricerca(caplog)
    assert riga.startswith('strumento=cerca_linee_guida argomenti={"query": "Quanto sale al giorno?", '
                           '"direttiva": null, "k": null, "contiene_tabella": null} esito=ok codice=- passaggi=2 '
                           'durata_ms=')
    assert ' modalita=entrambe query_generate=["sale massimo"] ' in riga
    assert ' query_usate=["Quanto sale al giorno?","sale massimo"] candidati=' in riga
    assert ' id=["d7-s2-c1","d7-s1-c1"] ' in riga and riga.endswith(" ripieghi=[]")
    chiamate = json.loads(re.search(r" chiamate=(\[.*\]) ripieghi=", riga).group(1))
    assert [(c["fase"], c["esito"], c["token_prompt"]) for c in chiamate] == [("riscrittura", "ok", 100),
                                                                              ("reranking", "ok", 100)]
    assert all("durata_ms" in c for c in chiamate)
    assert capsys.readouterr().out == ""                                          # niente log su stdout


def test_log_con_ripieghi_ed_errori(indicizzato, caplog):
    caplog.set_level("INFO", logger="rag.ricerca")
    genera = GenerativoFinto({"reranking": GenerazioneNonRiuscita("timeout")})
    cerca(DOMANDA, config=conf("reranking"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    cerca("  ", config=conf("reranking"), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    ripiego, errore = _righe_ricerca(caplog)
    assert ' modalita=reranking ' in ripiego and ripiego.endswith(' ripieghi=["reranking"]')
    assert '"motivo":"timeout"' in ripiego
    assert "esito=errore codice=query_vuota passaggi=0" in errore and errore.endswith(" chiamate=[] ripieghi=[]")


def test_log_base_con_lo_stesso_prefisso(config, indicizzato, caplog):
    caplog.set_level("INFO", logger="rag.ricerca")
    cerca(DOMANDA, k=2, config=config, embed=EmbedderFinto(), client=indicizzato)
    [riga] = _righe_ricerca(caplog)
    assert re.match(r'strumento=cerca_linee_guida argomenti=\{.*\} esito=ok codice=- passaggi=2 durata_ms=\d+ '
                    r'modalita=base query_generate=\[\] query_usate=\["Quanto sale al giorno\?"\] candidati=2 '
                    r'esclusi_soglia=0 soglia_bassa=0.00 soglia_alta=0.00 id=\[.*\] chiamate=\[\] ripieghi=\[\]$', riga)


def test_cli_json_in_riscrittura(indicizzato, capsys):
    genera = GenerativoFinto({"riscrittura": {"query": ["sale massimo"]}})
    assert main([DOMANDA, "--json"], config=conf("riscrittura"), embed=EmbedderFinto(), client=indicizzato,
                genera=genera) == 0
    r = json.loads(capsys.readouterr().out)                                      # stdout: solo il JSON
    assert r["modalita"] == "riscrittura" and r["query_usate"][0] == DOMANDA
    assert all("punteggio_rrf" in p for p in r["passaggi"])


# --- soglie e affidabilità (change rag-soglie-affidabilita, 2.1–2.3) ---------------------------------------

from types import SimpleNamespace                                                 # noqa: E402

SOGLIE = {"RICERCA_SOGLIA_BASSA": "0.70", "RICERCA_SOGLIA_ALTA": "0.74"}


def punteggi_fissi(client, monkeypatch, punteggi: dict, altri: float = 0.5) -> None:
    """Qdrant in memoria con punteggi scelti dal test: ogni id ha il suo punteggio (gli altri `altri`); i punti
    sono riordinati e tagliati al limit richiesto, come farebbe Qdrant. Il filtro resta quello reale."""
    originale = client.query_points

    def con_punteggi(*argomenti, **opzioni):
        punti = originale(*argomenti, **{**opzioni, "limit": 1000}).points
        punti = [p.model_copy(update={"score": punteggi.get(p.payload["id"], altri)}) for p in punti]
        punti.sort(key=lambda p: (-p.score, p.payload["id"]))
        return SimpleNamespace(points=punti[:opzioni["limit"]])
    monkeypatch.setattr(client, "query_points", con_punteggi)


def _punteggi(risultato: dict) -> list[tuple]:
    return [(p["id"], p["punteggio"], p["affidabilita"]) for p in risultato["passaggi"]]


def test_esclusione_sotto_soglia_in_base_con_l_ordine_conservato(indicizzato, monkeypatch):
    punteggi_fissi(indicizzato, monkeypatch, {"d7-s1-c1": 0.75, "d7-s2-c1": 0.71, "d7-s3-c1": 0.69})
    r, traccia = cerca_con_traccia(DOMANDA, k=3, config=conf("base", **SOGLIE), embed=EmbedderFinto(),
                                   client=indicizzato)
    assert r["esito"] == "ok" and r["messaggio"] == "Trovati 2 passaggi."
    assert _punteggi(r) == [("d7-s1-c1", 0.75, "alta"), ("d7-s2-c1", 0.71, "media")]
    assert (traccia["candidati"], traccia["esclusi_soglia"]) == (3, 1)


def test_punteggio_uguale_alla_soglia_resta(indicizzato, monkeypatch):
    punteggi_fissi(indicizzato, monkeypatch, {"d7-s1-c1": 0.70, "d7-s2-c1": 0.74})
    r = cerca(DOMANDA, k=3, config=conf("base", **SOGLIE), embed=EmbedderFinto(), client=indicizzato)
    assert _punteggi(r) == [("d7-s2-c1", 0.74, "alta"), ("d7-s1-c1", 0.70, "media")]   # 0.74 = soglia alta: alta


def test_lista_vuota_per_soglia_senza_codice(indicizzato, monkeypatch):
    punteggi_fissi(indicizzato, monkeypatch, {"d7-s1-c1": 0.69})
    r, traccia = cerca_con_traccia("Qual è la ricetta del tiramisù?", config=conf("base", **SOGLIE),
                                   embed=EmbedderFinto(), client=indicizzato)
    assert (r["esito"], r["passaggi"], r["nota"]) == ("nessun_risultato", [], None) and "codice" not in r
    assert r["messaggio"] == ("Nessun passaggio raggiunge la soglia di pertinenza (0.70): le linee guida non "
                              "offrono evidenze sufficienti per questa domanda.")
    assert (traccia["candidati"], traccia["esclusi_soglia"], traccia["id_finali"]) == (5, 5, [])


def test_lista_vuota_per_soglia_con_filtro(indicizzato, monkeypatch):
    punteggi_fissi(indicizzato, monkeypatch, {})
    r = cerca(DOMANDA, direttiva=6, config=conf("base", **SOGLIE), embed=EmbedderFinto(), client=indicizzato)
    assert r["esito"] == "nessun_risultato" and "codice" not in r
    assert r["messaggio"].startswith("Nessun passaggio nella direttiva 6 raggiunge la soglia di pertinenza (0.70)")


def test_due_fasce_e_nota_sull_affidabilita_media(indicizzato, monkeypatch):
    punteggi_fissi(indicizzato, monkeypatch, {"d7-s1-c1": 0.80, "d7-s2-c1": 0.74, "d7-s3-c1": 0.72})
    r = cerca(DOMANDA, k=3, config=conf("base", **SOGLIE), embed=EmbedderFinto(), client=indicizzato)
    assert [a for _, _, a in _punteggi(r)] == ["alta", "alta", "media"]
    assert r["nota"] == ("Affidabilità media (punteggio sotto 0.74, da verificare sulla fonte) per i passaggi: "
                         "d7-s3-c1.")
    campi = list(r["passaggi"][0])
    assert campi[campi.index("punteggio") + 1] == "affidabilita"                  # subito dopo il punteggio


def test_soglie_a_zero_come_prima_e_tutte_alta(indicizzato):
    r = cerca("Qual è la ricetta del tiramisù?", k=5, config=conf("base"), embed=EmbedderFinto(),
              client=indicizzato)
    vettore = EmbedderFinto().vettore("search_query: Qual è la ricetta del tiramisù?")
    attesi = indicizzato.query_points("prova", query=vettore, limit=5, with_payload=True).points
    assert r["esito"] == "ok" and r["nota"] is None
    assert _punteggi(r) == [(p.payload["id"], round(p.score, 4), "alta") for p in attesi]


def test_log_con_esclusi_e_soglie(indicizzato, monkeypatch, caplog):
    caplog.set_level("INFO", logger="rag.ricerca")
    punteggi_fissi(indicizzato, monkeypatch, {"d7-s1-c1": 0.75})
    cerca(DOMANDA, k=2, config=conf("base", **SOGLIE), embed=EmbedderFinto(), client=indicizzato)
    [riga] = _righe_ricerca(caplog)
    assert " candidati=2 esclusi_soglia=1 soglia_bassa=0.70 soglia_alta=0.74 id=[\"d7-s1-c1\"] " in riga


def test_reranker_riceve_solo_i_candidati_ammessi(indicizzato, monkeypatch):
    ammessi = {"d7-s1-c1": 0.80, "d7-s2-c1": 0.75, "d7-s3-c1": 0.72, "d6-s1-c1": 0.70}
    punteggi_fissi(indicizzato, monkeypatch, ammessi)
    genera = GenerativoFinto({"reranking": {"pertinenti": ["d7-s3-c1", "d7-s1-c1"]}})
    r, traccia = cerca_con_traccia(DOMANDA, k=5, config=conf("reranking", **SOGLIE), embed=EmbedderFinto(),
                                   client=indicizzato, genera=genera)
    inviati = [i for i in re.findall(r'<passaggio id="([^"]+)">', genera.prompt("reranking")) if i != "…"]
    assert sorted(inviati) == sorted(ammessi)                                     # "…" è l'esempio del prompt
    assert traccia["candidati"] == 11 and traccia["esclusi_soglia"] == 7
    # ordine del reranker conservato, ciascuno con la propria affidabilità
    assert _punteggi(r) == [("d7-s3-c1", 0.72, "media"), ("d7-s1-c1", 0.80, "alta")]


def test_tutti_sotto_soglia_in_entrambe_solo_la_riscrittura(indicizzato, monkeypatch):
    punteggi_fissi(indicizzato, monkeypatch, {})
    genera = GenerativoFinto({"riscrittura": {"query": ["sale massimo"]}})
    r = cerca(DOMANDA, config=conf("entrambe", **SOGLIE), embed=EmbedderFinto(), client=indicizzato, genera=genera)
    assert genera.fasi() == ["riscrittura"]
    assert r["esito"] == "nessun_risultato" and "soglia di pertinenza (0.70)" in r["messaggio"]
    assert r["query_usate"] == [DOMANDA, "sale massimo"] and "codice" not in r


def test_nota_k_ripieghi_poi_affidabilita(indicizzato, monkeypatch):
    punteggi_fissi(indicizzato, monkeypatch, {"d7-s2-c1": 0.80, "d7-s1-c1": 0.72}, altri=0.69)
    genera = GenerativoFinto({"riscrittura": GenerazioneNonRiuscita("timeout")})
    r = cerca(DOMANDA, k=50, config=conf("riscrittura", **SOGLIE), embed=EmbedderFinto(), client=indicizzato,
              genera=genera)
    assert r["nota"] == ("k ridotto da 50 a 10, il massimo consentito. "
                         "Riscrittura non riuscita (timeout): usata solo la domanda originale. "
                         "Affidabilità media (punteggio sotto 0.74, da verificare sulla fonte) per i passaggi: "
                         "d7-s1-c1.")
