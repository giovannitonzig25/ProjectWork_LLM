"""Controlli di GET /health (spec servizio-agente, "Stato del servizio"), senza LM Studio."""

import asyncio

import httpx
import pytest

from api.stato import componi_stato, controlla_catalogo, controlla_modello
from catalogo import db
from grafo import configurazione


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setenv("LLM_MODELLO", "google/gemma-4-e4b")
    monkeypatch.setenv("LLM_BASE_URL", "http://lm-studio:1234/v1")
    return configurazione.carica()


def _modello(config, gestore):
    return asyncio.run(controlla_modello(config, transport=httpx.MockTransport(gestore)))


def test_modello_presente(config):
    richieste = []

    def lm_studio(request):
        richieste.append(request)
        return httpx.Response(200, json={"data": [{"id": "google/gemma-4-e4b"}, {"id": "altro"}]})

    assert _modello(config, lm_studio) == {"disponibile": True, "nome": "google/gemma-4-e4b",
                                           "messaggio": None}
    assert str(richieste[0].url) == "http://lm-studio:1234/v1/models"  # nessuna generazione


def test_modello_non_tra_quelli_disponibili(config):
    esito = _modello(config, lambda r: httpx.Response(200, json={"data": [{"id": "qwen3.5-4b"}]}))
    assert esito["disponibile"] is False
    assert "google/gemma-4-e4b" in esito["messaggio"]


def test_server_spento(config):
    def spento(request):
        raise httpx.ConnectError("connessione rifiutata")

    esito = _modello(config, spento)
    assert esito["disponibile"] is False and "LM Studio" in esito["messaggio"]


def test_server_in_timeout(config):
    def lento(request):
        raise httpx.ReadTimeout("timeout")

    assert _modello(config, lento)["disponibile"] is False


def test_server_con_errore_http(config):
    esito = _modello(config, lambda r: httpx.Response(500))
    assert esito["disponibile"] is False and "HTTP 500" in esito["messaggio"]


def test_modello_non_configurato(monkeypatch):
    monkeypatch.delenv("LLM_MODELLO", raising=False)
    config = configurazione.carica(richiedi_modello=False)
    esito = _modello(config, lambda r: httpx.Response(200, json={"data": []}))
    assert esito["disponibile"] is False and "LLM_MODELLO" in esito["messaggio"]


def test_lm_studio_spento_davvero(monkeypatch):
    monkeypatch.setenv("LLM_MODELLO", "m")
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9/v1")  # porta senza server
    monkeypatch.setenv("HEALTH_TIMEOUT", "2")
    esito = asyncio.run(controlla_modello(configurazione.carica()))
    assert esito["disponibile"] is False


def test_catalogo_completo(tmp_path):
    percorso = tmp_path / "catalogo.db"
    conn = db.connetti(percorso)
    for categoria in db.CATEGORIE:
        for i in range(13):
            db.upsert(conn, {
                "codice_a_barre": f"{db.CATEGORIE.index(categoria)}{i:012d}", "nome": f"p{i}",
                "marca": None, "categoria": categoria, "nutriscore": None, "energia_kcal": None,
                "grassi": None, "zuccheri": None, "sale": None, "proteine": None,
                "allergens_tags": [], "traces_tags": [], "allergeni_verificabili": True,
                "scaricato_il": "2026-12-01"})
    conn.close()
    assert controlla_catalogo(percorso) == {"completo": True, "prodotti": 52, "messaggio": None}


def test_catalogo_incompleto(catalogo_prova):
    esito = controlla_catalogo(catalogo_prova)
    assert esito["completo"] is False and esito["prodotti"] == 8
    assert "incompleto" in esito["messaggio"]


def test_catalogo_assente_non_viene_creato(tmp_path):
    percorso = tmp_path / "manca" / "catalogo.db"
    esito = controlla_catalogo(percorso)
    assert esito["completo"] is False and esito["prodotti"] == 0
    assert "assente" in esito["messaggio"]
    assert not percorso.exists() and not percorso.parent.exists()


@pytest.mark.parametrize("strumenti, modello, catalogo, atteso", [
    (True, True, True, "ok"),
    (False, True, True, "degradato"),
    (True, False, True, "degradato"),
    (True, True, False, "degradato"),
])
def test_stato_complessivo(strumenti, modello, catalogo, atteso):
    stato = componi_stato({"disponibili": strumenti}, {"disponibile": modello}, {"completo": catalogo})
    assert stato["stato"] == atteso
    assert set(stato) == {"stato", "strumenti", "modello", "catalogo"}
