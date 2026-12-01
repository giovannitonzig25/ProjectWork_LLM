import pytest

from grafo import configurazione

VARIABILI = [
    "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODELLO", "LLM_TEMPERATURA", "LLM_TIMEOUT",
    "LLM_REASONING_ROUTER", "MAX_PASSI", "MCP_CONFIG", "AMBITO_PATH", "NOME_STRUMENTO_RICERCA",
]


@pytest.fixture
def ambiente_pulito(monkeypatch):
    for nome in VARIABILI:
        monkeypatch.delenv(nome, raising=False)
    return monkeypatch


def test_default(ambiente_pulito):
    ambiente_pulito.setenv("LLM_MODELLO", "modello-prova")
    c = configurazione.carica()
    assert c.llm_base_url == "http://localhost:1234/v1"
    assert c.llm_temperatura == 0
    assert c.llm_reasoning_router is None
    assert c.max_passi == 5
    assert c.nome_strumento_ricerca == "cerca_linee_guida"
    assert c.mcp_config == configurazione.CARTELLA_AGENTE / "config" / "mcp_server.json"
    assert "IN AMBITO" in c.testo_ambito()


def test_modello_mancante_nomina_la_variabile(ambiente_pulito):
    with pytest.raises(configurazione.ConfigurazioneMancante, match="LLM_MODELLO"):
        configurazione.carica()


def test_modello_non_richiesto(ambiente_pulito):
    assert configurazione.carica(richiedi_modello=False).llm_modello == ""


def test_valori_da_ambiente(ambiente_pulito, tmp_path):
    ambiente_pulito.setenv("LLM_MODELLO", "m")
    ambiente_pulito.setenv("MAX_PASSI", "3")
    ambiente_pulito.setenv("LLM_REASONING_ROUTER", "none")
    ambiente_pulito.setenv("AMBITO_PATH", str(tmp_path / "a.txt"))
    c = configurazione.carica()
    assert (c.max_passi, c.llm_reasoning_router, c.ambito_path) == (3, "none", tmp_path / "a.txt")
