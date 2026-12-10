import pytest

from grafo import configurazione

VARIABILI = [
    "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODELLO", "LLM_TEMPERATURA", "LLM_TIMEOUT",
    "LLM_REASONING", "LLM_REASONING_ROUTER", "MAX_PASSI", "TURNO_TIMEOUT", "HEALTH_TIMEOUT", "MCP_CONFIG", "AMBITO_PATH", "NOME_STRUMENTO_RICERCA",
    "STRUMENTI_SCHEDA", "SCHEDA_MAX_CHIAMATE", "RIPARTIZIONE_PATH",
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
    assert (c.llm_timeout, c.turno_timeout, c.health_timeout) == (300, 600, 5)
    assert c.nome_strumento_ricerca == "cerca_linee_guida"
    assert c.mcp_config == configurazione.CARTELLA_AGENTE / "config" / "mcp_server.json"
    assert "IN AMBITO" in c.testo_ambito()
    assert c.strumenti_scheda == {"calcola_fabbisogno", "cerca_alimento"}
    assert c.scheda_max_chiamate == 40
    assert c.ripartizione_path == configurazione.CARTELLA_AGENTE / "config" / "ripartizione.json"


def test_strumenti_scheda_da_ambiente(ambiente_pulito):
    ambiente_pulito.setenv("LLM_MODELLO", "m")
    ambiente_pulito.setenv("STRUMENTI_SCHEDA", " calcola_fabbisogno , ")
    ambiente_pulito.setenv("SCHEDA_MAX_CHIAMATE", "7")
    c = configurazione.carica()
    assert (c.strumenti_scheda, c.scheda_max_chiamate) == ({"calcola_fabbisogno"}, 7)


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


def test_timeout_da_ambiente(ambiente_pulito):
    ambiente_pulito.setenv("LLM_MODELLO", "m")
    ambiente_pulito.setenv("LLM_TIMEOUT", "30")
    ambiente_pulito.setenv("TURNO_TIMEOUT", "1.5")
    ambiente_pulito.setenv("HEALTH_TIMEOUT", "2")
    c = configurazione.carica()
    assert (c.llm_timeout, c.turno_timeout, c.health_timeout) == (30, 1.5, 2)


def test_reasoning_router_eredita_quello_dell_agente(ambiente_pulito):
    ambiente_pulito.setenv("LLM_MODELLO", "m")
    ambiente_pulito.setenv("LLM_REASONING", "none")
    c = configurazione.carica()
    assert (c.llm_reasoning, c.llm_reasoning_router) == ("none", "none")
    ambiente_pulito.setenv("LLM_REASONING_ROUTER", "low")
    assert configurazione.carica().llm_reasoning_router == "low"


@pytest.mark.parametrize("reasoning, atteso", [("none", "none"), ("", None)])
def test_reasoning_effort_inviato_solo_se_configurato(ambiente_pulito, reasoning, atteso):
    """La richiesta HTTP verso LM Studio contiene reasoning_effort solo se impostato."""
    import json

    import httpx
    from langchain_core.messages import HumanMessage

    from grafo.turno import crea_modelli

    ricevuti = []

    def finto_lm_studio(request):
        ricevuti.append(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "ok"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    ambiente_pulito.setenv("LLM_MODELLO", "m")
    ambiente_pulito.setenv("LLM_REASONING", reasoning)
    modello, router = crea_modelli(configurazione.carica())
    # stesso modello, ma con un client HTTP finto al posto di LM Studio
    campi = modello.model_dump(exclude={"client", "async_client", "root_client", "root_async_client"})
    finto = modello.__class__(**campi, http_client=httpx.Client(transport=httpx.MockTransport(finto_lm_studio)))
    finto.invoke([HumanMessage("ciao")])
    assert ricevuti[0].get("reasoning_effort") == atteso
    assert router is not None
