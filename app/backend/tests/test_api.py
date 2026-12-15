"""Endpoint delle conversazioni con TestClient, archivio finto e agente finto (specs/conversazioni)."""

import pytest
from fastapi.testclient import TestClient

from api import crea_app
from tests.finti import AgenteFinto, ArchivioFinto

RISPOSTA = {"risposta": "Ciao!", "fonti": [], "strumenti": [], "errore": None}


@pytest.fixture
def archivio():
    return ArchivioFinto()


@pytest.fixture
def client(archivio):
    app = crea_app(archivio=archivio, agente=AgenteFinto(corpo=RISPOSTA).cliente())
    with TestClient(app) as client:
        yield client


def test_crea_conversazione(client):
    risposta = client.post("/conversazioni")
    assert risposta.status_code == 201
    corpo = risposta.json()
    assert corpo["titolo"] == "Nuova conversazione"
    assert set(corpo) == {"id", "titolo", "creata_il", "aggiornata_il"}
    assert client.get(f"/conversazioni/{corpo['id']}").json()["messaggi"] == []


def test_elenco_vuoto(client):
    risposta = client.get("/conversazioni")
    assert risposta.status_code == 200 and risposta.json() == []


def test_elenco_dalla_piu_recente(client):
    a = client.post("/conversazioni").json()["id"]
    b = client.post("/conversazioni").json()["id"]
    assert [c["id"] for c in client.get("/conversazioni").json()] == [b, a]
    client.post(f"/conversazioni/{a}/messaggi", json={"contenuto": "Domanda in A"})
    elenco = client.get("/conversazioni").json()
    assert [c["id"] for c in elenco] == [a, b]
    assert set(elenco[0]) == {"id", "titolo", "aggiornata_il"}


def test_leggi_conversazione_con_messaggi(client):
    c = client.post("/conversazioni").json()["id"]
    client.post(f"/conversazioni/{c}/messaggi", json={"contenuto": "Ciao"})
    corpo = client.get(f"/conversazioni/{c}").json()
    assert [m["ruolo"] for m in corpo["messaggi"]] == ["utente", "assistente"]
    assert set(corpo["messaggi"][0]) == {"id", "ruolo", "contenuto", "fonti", "strumenti", "allegato",
                                         "codice_errore", "creato_il"}


def test_leggi_conversazione_inesistente(client):
    risposta = client.get("/conversazioni/999999")
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Conversazione non trovata."


def test_elimina_conversazione(client, archivio):
    c = client.post("/conversazioni").json()["id"]
    client.post(f"/conversazioni/{c}/messaggi", json={"contenuto": "Ciao"})
    risposta = client.delete(f"/conversazioni/{c}")
    assert risposta.status_code == 204 and risposta.content == b""
    assert client.get(f"/conversazioni/{c}").status_code == 404
    assert client.get("/conversazioni").json() == []
    assert archivio.messaggi == []


def test_elimina_conversazione_inesistente(client):
    assert client.delete("/conversazioni/999999").status_code == 404


def test_schema_creato_all_avvio(archivio):
    crea_app(archivio=archivio, agente=AgenteFinto(corpo=RISPOSTA).cliente())
    assert archivio.schema_creato


def test_avvio_con_database_spento_poi_riacceso(archivio):
    archivio.spento = True
    app = crea_app(archivio=archivio, agente=AgenteFinto(corpo=RISPOSTA).cliente())  # non solleva
    assert not archivio.schema_creato
    archivio.spento = False
    with TestClient(app) as client:
        assert client.get("/conversazioni").status_code == 200
    assert archivio.schema_creato  # creato alla prima richiesta


def test_database_spento_risponde_503(client, archivio):
    archivio.spento = True
    for risposta in (client.get("/conversazioni"), client.post("/conversazioni"),
                     client.get("/conversazioni/1"), client.delete("/conversazioni/1"),
                     client.post("/conversazioni/1/messaggi", json={"contenuto": "Ciao"})):
        assert risposta.status_code == 503
        assert risposta.json() == {"detail": "Il database non è raggiungibile: riprovare tra poco."}
        assert "Traceback" not in risposta.text


def test_openapi_documenta_gli_schemi(client):
    documento = client.get("/openapi.json").json()
    schemi = documento["components"]["schemas"]
    for nome in ("Conversazione", "RiepilogoConversazione", "ConversazioneConMessaggi",
                 "Messaggio", "NuovoMessaggio", "EsitoInvio", "Dettaglio"):
        assert nome in schemi
    assert set(documento["paths"]) == {"/conversazioni", "/conversazioni/{conversazione_id}",
                                       "/conversazioni/{conversazione_id}/messaggi"}


# --- ridenominazione (Spec §5.3) ----------------------------------------------------------

def test_rinomina_conversazione(client):
    c = client.post("/conversazioni").json()["id"]
    risposta = client.patch(f"/conversazioni/{c}", json={"titolo": "Spesa della settimana"})
    assert risposta.status_code == 200
    assert risposta.json()["titolo"] == "Spesa della settimana"
    assert client.get("/conversazioni").json()[0]["titolo"] == "Spesa della settimana"


def test_rinomina_con_titolo_vuoto(client):
    c = client.post("/conversazioni").json()["id"]
    assert client.patch(f"/conversazioni/{c}", json={"titolo": "   "}).status_code == 422


def test_rinomina_conversazione_inesistente(client):
    risposta = client.patch("/conversazioni/999999", json={"titolo": "Nuovo"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Conversazione non trovata."
