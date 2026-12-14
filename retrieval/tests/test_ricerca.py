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
         "pagina_pdf", "punteggio", "contiene_tabella", "qualita_estrazione"}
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
    return carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto"})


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
                     "EMBEDDING_ARRICCHIMENTO": "titoli"})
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
