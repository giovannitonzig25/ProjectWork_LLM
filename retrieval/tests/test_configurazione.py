import pytest

from rag.configurazione import CARTELLA_RETRIEVAL, ConfigurazioneNonValida, carica


def test_default():
    c = carica({})
    assert c.qdrant_url == "http://localhost:6333"
    assert c.qdrant_collezione == "linee_guida_crea"
    assert c.embedding_modello == "text-embedding-nomic-embed-text-v1.5"
    assert (c.chunk_strategia, c.chunk_dimensione, c.chunk_overlap) == ("sezione", 1200, 200)
    assert (c.k_default, c.k_max) == (5, 10)
    assert c.testo_max == 800  # troncatura dello strumento MCP (change rag-mcp-server)
    assert c.prefisso_documento == "search_document: "
    assert c.prefisso_domanda == "search_query: "
    assert c.embedding_arricchimento == "titoli"  # default scelto dopo la valutazione (docs §8)
    assert c.pdf_path == CARTELLA_RETRIEVAL / "dati/linee-guida-crea-2018.pdf"


def test_valori_dall_ambiente():
    c = carica({"QDRANT_URL": "http://qdrant:6333", "CHUNK_DIMENSIONE": "800", "CHUNK_OVERLAP": "100",
                "EMBEDDING_PREFISSO_DOMANDA": "", "CHUNK_STRATEGIA": "finestra", "EMBEDDING_ARRICCHIMENTO": "nessuno"})
    assert c.qdrant_url == "http://qdrant:6333"
    assert (c.chunk_dimensione, c.chunk_overlap, c.chunk_strategia) == (800, 100, "finestra")
    assert c.prefisso_domanda == ""  # prefisso disattivato di proposito
    assert c.embedding_arricchimento == "nessuno"  # baseline ancora riproducibile
    assert carica({"RICERCA_TESTO_MAX": "1000"}).testo_max == 1000


@pytest.mark.parametrize("ambiente, nome", [
    ({"CHUNK_DIMENSIONE": "mille"}, "CHUNK_DIMENSIONE"),
    ({"CHUNK_OVERLAP": "1200"}, "CHUNK_OVERLAP"),
    ({"RICERCA_K_MAX": "0"}, "RICERCA_K_MAX"),
    ({"CHUNK_STRATEGIA": "casuale"}, "CHUNK_STRATEGIA"),
    ({"EMBEDDING_ARRICCHIMENTO": "tutto"}, "EMBEDDING_ARRICCHIMENTO"),
    ({"RICERCA_TESTO_MAX": "abc"}, "RICERCA_TESTO_MAX"),
    ({"RICERCA_TESTO_MAX": "50"}, "RICERCA_TESTO_MAX"),
])
def test_valore_non_valido_nomina_la_variabile(ambiente, nome):
    with pytest.raises(ConfigurazioneNonValida, match=nome):
        carica(ambiente)
