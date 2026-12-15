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


def test_default_delle_modalita():
    c = carica({})
    assert c.modalita == "base"                                   # comportamento di prima del change
    assert (c.candidati, c.riscrittura_max_query, c.rerank_max_candidati, c.rerank_testo_max) == (15, 3, 10, 800)
    assert c.llm_base_url == c.embedding_base_url == "http://localhost:1234/v1"
    assert (c.llm_api_key, c.llm_modello, c.llm_timeout, c.llm_reasoning) == (
        "lm-studio", "google/gemma-4-e4b", 120, "none")
    assert carica({"RICERCA_MODALITA": "  "}).modalita == "base"  # vuota = default


@pytest.mark.parametrize("modalita", ["base", "riscrittura", "reranking", "entrambe"])
def test_modalita_ammesse(modalita):
    assert carica({"RICERCA_MODALITA": modalita}).modalita == modalita


def test_modalita_non_valida_nomina_variabile_e_valori():
    with pytest.raises(ConfigurazioneNonValida) as errore:
        carica({"RICERCA_MODALITA": "ibrida"})
    for parola in ("RICERCA_MODALITA", "base", "riscrittura", "reranking", "entrambe", "ibrida"):
        assert parola in str(errore.value)


def test_modello_generativo_ripiega_su_llm_modello_poi_sul_default():
    assert carica({"RICERCA_LLM_MODELLO": "m-ricerca", "LLM_MODELLO": "m-agente"}).llm_modello == "m-ricerca"
    assert carica({"LLM_MODELLO": "m-agente"}).llm_modello == "m-agente"
    assert carica({"RICERCA_LLM_MODELLO": " ", "LLM_MODELLO": ""}).llm_modello == "google/gemma-4-e4b"


def test_url_generativo_ripiega_sull_embedding():
    c = carica({"EMBEDDING_BASE_URL": "http://host.docker.internal:1234/v1"})
    assert c.llm_base_url == "http://host.docker.internal:1234/v1"
    assert carica({"RICERCA_LLM_BASE_URL": "http://altro:1234/v1"}).llm_base_url == "http://altro:1234/v1"


def test_reasoning_vuoto_non_inviato():
    assert carica({"RICERCA_LLM_REASONING": ""}).llm_reasoning is None       # presente ma vuota
    assert carica({"RICERCA_LLM_REASONING": " low "}).llm_reasoning == "low"



def test_default_delle_soglie():
    c = carica({})
    assert (c.soglia_bassa, c.soglia_alta) == (0.70, 0.72)  # previsione di D6, da confermare con la calibrazione
    assert c.soglia_bassa <= c.soglia_alta
    assert (carica({"RICERCA_SOGLIA_BASSA": " ", "RICERCA_SOGLIA_ALTA": ""}).soglia_bassa) == 0.70  # vuote = default


def test_soglie_dall_ambiente():
    c = carica({"RICERCA_SOGLIA_BASSA": "0.65", "RICERCA_SOGLIA_ALTA": " 0.74 "})
    assert (c.soglia_bassa, c.soglia_alta) == (0.65, 0.74)
    assert carica({"RICERCA_SOGLIA_BASSA": "1", "RICERCA_SOGLIA_ALTA": "1"}).soglia_alta == 1.0  # estremi ammessi


def test_soglie_a_zero_disattivate():
    c = carica({"RICERCA_SOGLIA_BASSA": "0", "RICERCA_SOGLIA_ALTA": "0"})
    assert (c.soglia_bassa, c.soglia_alta) == (0.0, 0.0)


@pytest.mark.parametrize("ambiente, nome", [
    ({"RICERCA_SOGLIA_BASSA": "alta"}, "RICERCA_SOGLIA_BASSA"),
    ({"RICERCA_SOGLIA_ALTA": "nan"}, "RICERCA_SOGLIA_ALTA"),
    ({"RICERCA_SOGLIA_BASSA": "-0.1"}, "RICERCA_SOGLIA_BASSA"),
    ({"RICERCA_SOGLIA_ALTA": "1.5"}, "RICERCA_SOGLIA_ALTA"),
])
def test_soglia_non_valida_nomina_la_variabile(ambiente, nome):
    with pytest.raises(ConfigurazioneNonValida, match=nome):
        carica(ambiente)


def test_soglia_con_virgola_chiede_il_punto():
    with pytest.raises(ConfigurazioneNonValida) as errore:
        carica({"RICERCA_SOGLIA_ALTA": "0,74"})
    assert "RICERCA_SOGLIA_ALTA" in str(errore.value)
    assert "punto" in str(errore.value)


def test_soglie_invertite_nominano_le_due_variabili():
    with pytest.raises(ConfigurazioneNonValida) as errore:
        carica({"RICERCA_SOGLIA_BASSA": "0.8", "RICERCA_SOGLIA_ALTA": "0.7"})
    assert "RICERCA_SOGLIA_BASSA" in str(errore.value) and "RICERCA_SOGLIA_ALTA" in str(errore.value)

def _leggi_env_example() -> dict:
    """Variabili di .env.example come le leggerebbe docker compose: KEY=VALUE, virgolette tolte."""
    ambiente = {}
    for riga in (CARTELLA_RETRIEVAL.parent / ".env.example").read_text(encoding="utf-8").splitlines():
        if riga.strip() and not riga.lstrip().startswith("#") and "=" in riga:
            nome, valore = riga.split("=", 1)
            valore = valore.strip()
            if len(valore) >= 2 and valore[0] == valore[-1] and valore[0] in "\"'":
                valore = valore[1:-1]
            ambiente[nome.strip()] = valore
    return ambiente


def test_env_example_accettato_con_le_modalita():
    ambiente = _leggi_env_example()
    for nome in ("RICERCA_MODALITA", "RICERCA_CANDIDATI", "RISCRITTURA_MAX_QUERY", "RERANK_MAX_CANDIDATI",
                 "RERANK_TESTO_MAX", "RICERCA_LLM_MODELLO", "RICERCA_LLM_TIMEOUT", "RICERCA_LLM_REASONING",
                 "RICERCA_SOGLIA_BASSA", "RICERCA_SOGLIA_ALTA"):
        assert nome in ambiente
    c = carica(ambiente)
    assert c.modalita == "base" and c.prefisso_domanda == "search_query: "
    assert (c.soglia_bassa, c.soglia_alta) == (carica({}).soglia_bassa, carica({}).soglia_alta)  # uguali ai default


@pytest.mark.parametrize("ambiente, nome", [
    ({"RICERCA_CANDIDATI": "0"}, "RICERCA_CANDIDATI"),
    ({"RISCRITTURA_MAX_QUERY": "0"}, "RISCRITTURA_MAX_QUERY"),
    ({"RERANK_MAX_CANDIDATI": "0"}, "RERANK_MAX_CANDIDATI"),
    ({"RERANK_TESTO_MAX": "99"}, "RERANK_TESTO_MAX"),
    ({"RICERCA_LLM_TIMEOUT": "0"}, "RICERCA_LLM_TIMEOUT"),
    ({"RICERCA_LLM_TIMEOUT": "due minuti"}, "RICERCA_LLM_TIMEOUT"),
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
