import pytest

import configurazione

VARIABILI = ["DATABASE_URL", "AGENTE_URL", "AGENTE_TIMEOUT"]


@pytest.fixture
def ambiente_pulito(monkeypatch):
    for nome in VARIABILI:
        monkeypatch.delenv(nome, raising=False)
    return monkeypatch


def test_default(ambiente_pulito):
    ambiente_pulito.setenv("DATABASE_URL", "postgresql://u:p@localhost:5432/chat")
    c = configurazione.carica()
    assert c.database_url == "postgresql://u:p@localhost:5432/chat"
    assert c.agente_url == "http://agente:8000"
    assert c.agente_timeout == 620


def test_database_url_mancante_nomina_la_variabile(ambiente_pulito):
    with pytest.raises(configurazione.ConfigurazioneMancante, match="DATABASE_URL"):
        configurazione.carica()


def test_database_url_vuota_conta_come_mancante(ambiente_pulito):
    ambiente_pulito.setenv("DATABASE_URL", "   ")
    with pytest.raises(configurazione.ConfigurazioneMancante, match="DATABASE_URL"):
        configurazione.carica()


def test_valori_da_ambiente(ambiente_pulito):
    ambiente_pulito.setenv("DATABASE_URL", "postgresql://u:p@db:5432/chat")
    ambiente_pulito.setenv("AGENTE_URL", "http://localhost:8001/")
    ambiente_pulito.setenv("AGENTE_TIMEOUT", "30")
    c = configurazione.carica()
    assert c.agente_url == "http://localhost:8001"  # senza la barra finale
    assert c.agente_timeout == 30
