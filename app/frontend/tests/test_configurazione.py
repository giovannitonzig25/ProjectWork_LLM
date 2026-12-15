import pytest

import configurazione


@pytest.fixture
def ambiente_pulito(monkeypatch):
    for nome in ("BACKEND_URL", "BACKEND_TIMEOUT"):
        monkeypatch.delenv(nome, raising=False)
    return monkeypatch


def test_default(ambiente_pulito):
    c = configurazione.carica()
    assert c.backend_url == "http://backend:8000"
    assert c.backend_timeout == 640


def test_valori_da_ambiente(ambiente_pulito):
    ambiente_pulito.setenv("BACKEND_URL", "http://localhost:8080/")
    ambiente_pulito.setenv("BACKEND_TIMEOUT", "30")
    c = configurazione.carica()
    assert c.backend_url == "http://localhost:8080"  # senza la barra finale
    assert c.backend_timeout == 30
