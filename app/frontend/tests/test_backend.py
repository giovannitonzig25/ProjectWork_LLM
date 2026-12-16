"""ClienteBackend con httpx.MockTransport: niente rete, niente backend (design D4, D7)."""

import json

import httpx
import pytest

from backend import ClienteBackend, ErroreBackend

CONVERSAZIONE = {"id": 1, "titolo": "Nuova conversazione", "creata_il": "2026-12-05T10:00:00Z",
                 "aggiornata_il": "2026-12-05T10:00:00Z"}


class BackendHTTPFinto:
    """Gestore per MockTransport: registra le richieste e risponde come programmato."""

    def __init__(self, stato=200, corpo=None, testo=None, eccezione=None):
        self.stato, self.corpo, self.testo, self.eccezione = stato, corpo, testo, eccezione
        self.richieste: list[httpx.Request] = []

    def __call__(self, richiesta):
        self.richieste.append(richiesta)
        if self.eccezione is not None:
            raise self.eccezione("simulato", request=richiesta)
        if self.testo is not None:
            return httpx.Response(self.stato, text=self.testo)
        if self.stato == 204:
            return httpx.Response(204)
        return httpx.Response(self.stato, json=self.corpo)

    def cliente(self, timeout=640):
        return ClienteBackend("http://backend:8000", timeout, transport=httpx.MockTransport(self))


def richiesta(finto):
    r = finto.richieste[-1]
    return r.method, str(r.url), (json.loads(r.content) if r.content else None)


def test_elenca():
    finto = BackendHTTPFinto(corpo=[{"id": 1, "titolo": "A", "aggiornata_il": "2026-12-05T10:00:00Z"}])
    assert finto.cliente().elenca()[0]["titolo"] == "A"
    assert richiesta(finto) == ("GET", "http://backend:8000/conversazioni", None)


def test_leggi():
    finto = BackendHTTPFinto(corpo={**CONVERSAZIONE, "messaggi": []})
    assert finto.cliente().leggi(1)["messaggi"] == []
    assert richiesta(finto) == ("GET", "http://backend:8000/conversazioni/1", None)


def test_crea():
    finto = BackendHTTPFinto(stato=201, corpo=CONVERSAZIONE)
    assert finto.cliente().crea()["id"] == 1
    assert richiesta(finto)[:2] == ("POST", "http://backend:8000/conversazioni")


def test_elimina():
    finto = BackendHTTPFinto(stato=204)
    assert finto.cliente().elimina(7) is None
    assert richiesta(finto) == ("DELETE", "http://backend:8000/conversazioni/7", None)


def test_rinomina():
    finto = BackendHTTPFinto(corpo={**CONVERSAZIONE, "titolo": "Spesa"})
    assert finto.cliente().rinomina(7, "Spesa")["titolo"] == "Spesa"
    assert richiesta(finto) == ("PATCH", "http://backend:8000/conversazioni/7", {"titolo": "Spesa"})


def test_invia():
    esito = {"domanda": {"ruolo": "utente"}, "risposta": {"ruolo": "assistente"}}
    finto = BackendHTTPFinto(stato=201, corpo=esito)
    assert finto.cliente().invia(3, "Ciao") == esito
    assert richiesta(finto) == ("POST", "http://backend:8000/conversazioni/3/messaggi", {"contenuto": "Ciao"})


def test_timeout_configurato():
    finto = BackendHTTPFinto(corpo=[])
    finto.cliente(timeout=640).elenca()
    assert finto.richieste[0].extensions["timeout"]["read"] == 640


def test_backend_non_raggiungibile():
    with pytest.raises(ErroreBackend, match="non è raggiungibile") as errore:
        BackendHTTPFinto(eccezione=httpx.ConnectError).cliente().elenca()
    assert "simulato" not in errore.value.messaggio


def test_tempo_scaduto():
    with pytest.raises(ErroreBackend, match="entro 640 secondi"):
        BackendHTTPFinto(eccezione=httpx.ReadTimeout).cliente(timeout=640).invia(1, "Ciao")


def test_errore_con_detail_del_backend():
    finto = BackendHTTPFinto(stato=503, corpo={"detail": "Il database non è raggiungibile: riprovare tra poco."})
    with pytest.raises(ErroreBackend) as errore:
        finto.cliente().elenca()
    assert errore.value.messaggio == "Il database non è raggiungibile: riprovare tra poco."
    assert errore.value.stato == 503


def test_404_conserva_lo_stato():
    finto = BackendHTTPFinto(stato=404, corpo={"detail": "Conversazione non trovata."})
    with pytest.raises(ErroreBackend) as errore:
        finto.cliente().leggi(9)
    assert errore.value.stato == 404


def test_risposta_illeggibile():
    with pytest.raises(ErroreBackend) as errore:
        BackendHTTPFinto(stato=502, testo="<html>Bad Gateway</html>").cliente().elenca()
    assert "<html>" not in errore.value.messaggio and "502" in errore.value.messaggio


def test_detail_non_testuale():
    finto = BackendHTTPFinto(stato=422, corpo={"detail": [{"loc": ["body"], "msg": "x"}]})
    with pytest.raises(ErroreBackend) as errore:
        finto.cliente().invia(1, "  ")
    assert "422" in errore.value.messaggio and "loc" not in errore.value.messaggio
