"""Invio dei messaggi con TestClient, archivio finto e agente finto (specs/invio-messaggi)."""

import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from agente import ClienteAgente
from api import crea_app
from tests.finti import AgenteFinto, ArchivioFinto

RIUSCITA = {
    "risposta": "I **Baiocchi** hanno Nutri-Score D. Verifica sempre l'etichetta.",
    "fonti": [{"id": "lg-2-1", "documento": "Linee guida CREA 2018", "direttiva": "2",
               "sezione": "Grassi", "pagina": 31}],
    "strumenti": [{"nome": "cerca_prodotto", "argomenti": {"nome": "Baiocchi"}, "esito": "ok",
                   "durata_ms": 12}],
    "errore": None,
}
ERRORE_503 = {"risposta": "", "fonti": [], "strumenti": [],
              "errore": {"codice": "modello_non_raggiungibile",
                         "messaggio": "Il modello non risponde: verificare che LM Studio sia avviato."}}


@pytest.fixture
def archivio():
    return ArchivioFinto()


def prepara(archivio, agente: AgenteFinto) -> TestClient:
    return TestClient(crea_app(archivio=archivio, agente=agente.cliente()))


def nuova_chat(client) -> int:
    return client.post("/conversazioni").json()["id"]


def invia(client, conversazione_id, testo):
    return client.post(f"/conversazioni/{conversazione_id}/messaggi", json={"contenuto": testo})


def cronologia_inviata(agente: AgenteFinto, indice=-1) -> list[dict]:
    return json.loads(agente.richieste[indice].content)["messaggi"]


def test_risposta_dell_agente_con_fonti_e_strumenti(archivio):
    agente = AgenteFinto(corpo=RIUSCITA)
    client = prepara(archivio, agente)
    c = nuova_chat(client)
    risposta = invia(client, c, "Che Nutri-Score hanno i Baiocchi?")
    assert risposta.status_code == 201
    corpo = risposta.json()
    assert corpo["domanda"]["ruolo"] == "utente"
    assert corpo["domanda"]["contenuto"] == "Che Nutri-Score hanno i Baiocchi?"
    assert corpo["risposta"]["ruolo"] == "assistente"
    assert corpo["risposta"]["contenuto"] == RIUSCITA["risposta"]
    assert corpo["risposta"]["fonti"] == RIUSCITA["fonti"]
    assert corpo["risposta"]["strumenti"] == RIUSCITA["strumenti"]
    # rileggendo la chat: stessi dati
    messaggi = client.get(f"/conversazioni/{c}").json()["messaggi"]
    assert messaggi[1]["fonti"] == RIUSCITA["fonti"] and messaggi[1]["strumenti"] == RIUSCITA["strumenti"]


ALLEGATO = {"nome": "piano-alimentare.pdf", "tipo": "application/pdf", "contenuto_base64": "JVBERi0xLjQK"}


def test_allegato_salvato_e_restituito(archivio):
    agente = AgenteFinto(corpo={**RIUSCITA, "allegato": ALLEGATO})
    client = prepara(archivio, agente)
    c = nuova_chat(client)
    risposta = invia(client, c, "Mi prepari un piano alimentare?").json()["risposta"]
    assert risposta["allegato"] == ALLEGATO
    assert client.get(f"/conversazioni/{c}").json()["messaggi"][1]["allegato"] == ALLEGATO
    # domande ed errori non hanno allegato
    assert client.get(f"/conversazioni/{c}").json()["messaggi"][0]["allegato"] is None


def test_allegato_non_torna_all_agente(archivio):
    agente = AgenteFinto(corpo={**RIUSCITA, "allegato": ALLEGATO})
    client = prepara(archivio, agente)
    c = nuova_chat(client)
    invia(client, c, "Mi prepari un piano alimentare?")
    invia(client, c, "Grazie, e per la colazione?")
    assert all(set(m) == {"ruolo", "contenuto"} for m in cronologia_inviata(agente))


def test_errore_dell_agente_salvato_come_messaggio(archivio):
    client = prepara(archivio, AgenteFinto(stato=503, corpo=ERRORE_503))
    c = nuova_chat(client)
    risposta = invia(client, c, "Ciao")
    assert risposta.status_code == 201
    errore = risposta.json()["risposta"]
    assert errore["ruolo"] == "errore"
    assert errore["codice_errore"] == "modello_non_raggiungibile"
    assert errore["contenuto"] == ERRORE_503["errore"]["messaggio"]
    assert [m["ruolo"] for m in client.get(f"/conversazioni/{c}").json()["messaggi"]] == ["utente", "errore"]


def test_agente_spento(archivio):
    client = prepara(archivio, AgenteFinto(eccezione=httpx.ConnectError))
    c = nuova_chat(client)
    risposta = invia(client, c, "Ciao")
    assert risposta.status_code == 201
    assert risposta.json()["risposta"]["codice_errore"] == "agente_non_raggiungibile"
    # la domanda è salvata, seguita dal messaggio di errore
    messaggi = client.get(f"/conversazioni/{c}").json()["messaggi"]
    assert [(m["ruolo"], m["contenuto"]) for m in messaggi][0] == ("utente", "Ciao")
    assert messaggi[1]["ruolo"] == "errore"


@pytest.mark.parametrize("testo", ["", "   ", "\n\t"])
def test_contenuto_vuoto(archivio, testo):
    agente = AgenteFinto(corpo=RIUSCITA)
    client = prepara(archivio, agente)
    c = nuova_chat(client)
    assert invia(client, c, testo).status_code == 422
    assert client.get(f"/conversazioni/{c}").json()["messaggi"] == []
    assert agente.richieste == []


def test_conversazione_inesistente(archivio):
    agente = AgenteFinto(corpo=RIUSCITA)
    client = prepara(archivio, agente)
    risposta = invia(client, 999999, "Ciao")
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Conversazione non trovata."
    assert agente.richieste == [] and archivio.messaggi == []


def test_domanda_salvata_prima_della_chiamata(archivio):
    """Mentre l'agente lavora, la domanda è già nel database."""
    visto_durante_la_chiamata = {}

    def gestore(richiesta):
        visto_durante_la_chiamata["messaggi"] = [m["ruolo"] for m in archivio.messaggi]
        return httpx.Response(200, json=RIUSCITA)

    client = TestClient(crea_app(archivio=archivio, agente=ClienteAgente(
        "http://agente:8000", 620, transport=httpx.MockTransport(gestore))))
    invia(client, nuova_chat(client), "Ciao")
    assert visto_durante_la_chiamata["messaggi"] == ["utente"]


def test_cronologia_della_sola_conversazione(archivio):
    agente = AgenteFinto(corpo=RIUSCITA)
    client = prepara(archivio, agente)
    a, b = nuova_chat(client), nuova_chat(client)
    invia(client, a, "Domanda in A")
    invia(client, b, "Prima domanda in B")
    invia(client, b, "Seconda domanda in B")
    assert cronologia_inviata(agente) == [
        {"ruolo": "utente", "contenuto": "Prima domanda in B"},
        {"ruolo": "assistente", "contenuto": RIUSCITA["risposta"]},
        {"ruolo": "utente", "contenuto": "Seconda domanda in B"},
    ]


def test_errore_precedente_escluso_dalla_cronologia(archivio):
    agente = AgenteFinto(stato=503, corpo=ERRORE_503)
    client = prepara(archivio, agente)
    c = nuova_chat(client)
    invia(client, c, "Prima domanda")          # -> messaggio errore
    agente.stato, agente.corpo = 200, RIUSCITA
    invia(client, c, "Seconda domanda")
    assert cronologia_inviata(agente) == [
        {"ruolo": "utente", "contenuto": "Prima domanda"},
        {"ruolo": "utente", "contenuto": "Seconda domanda"},
    ]


def test_titolo_dal_primo_messaggio(archivio):
    client = prepara(archivio, AgenteFinto(corpo=RIUSCITA))
    c = nuova_chat(client)
    primo = "Sono allergico alla frutta a guscio: quale di questi due biscotti posso acquistare?"
    invia(client, c, primo)
    invia(client, c, "Baiocchi e Oreo")
    assert client.get(f"/conversazioni/{c}").json()["titolo"] == primo[:50] + "…"


def test_errore_aggiorna_la_data(archivio):
    agente = AgenteFinto(corpo=RIUSCITA)
    client = prepara(archivio, agente)
    a = nuova_chat(client)
    b = nuova_chat(client)
    assert client.get("/conversazioni").json()[0]["id"] == b
    agente.eccezione = httpx.ConnectError
    invia(client, a, "Ciao")
    assert client.get("/conversazioni").json()[0]["id"] == a


def test_conversazione_eliminata_durante_l_attesa(archivio):
    """Se la chat viene eliminata mentre l'agente risponde, la risposta non ha dove andare: 404."""

    def gestore(richiesta):
        archivio.elimina_conversazione(c)
        return httpx.Response(200, json=RIUSCITA)

    client = TestClient(crea_app(archivio=archivio, agente=ClienteAgente(
        "http://agente:8000", 620, transport=httpx.MockTransport(gestore))))
    c = nuova_chat(client)
    assert invia(client, c, "Ciao").status_code == 404


def test_riga_di_log_per_ogni_invio(archivio, caplog):
    client = prepara(archivio, AgenteFinto(stato=503, corpo=ERRORE_503))
    c = nuova_chat(client)
    with caplog.at_level(logging.INFO, logger="backend.api"):
        invia(client, c, "Testo riservato della domanda")
    righe = [r.getMessage() for r in caplog.records if r.name == "backend.api" and "invio" in r.getMessage()]
    assert len(righe) == 1
    assert f"conversazione={c}" in righe[0] and "esito=modello_non_raggiungibile" in righe[0]
    assert "durata_ms=" in righe[0]
    assert "Testo riservato" not in caplog.text  # nessun contenuto nel log
