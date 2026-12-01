"""Punto d'ingresso del container (spec container-agente): il servizio parte sempre."""

import pytest

from api import avvio


class ServerFinto:
    def __init__(self):
        self.chiamate = []

    def __call__(self, applicazione, **opzioni):
        self.chiamate.append((applicazione, opzioni))


def _fallisce_con(eccezione):
    def acquisisci(argv):
        raise eccezione
    return acquisisci


@pytest.mark.parametrize("acquisisci", [
    lambda argv: 0,                         # catalogo già completo o appena creato
    lambda argv: 1,                         # acquisizione interrotta / catalogo incompleto
    lambda argv: 2,                         # OFF_USER_AGENT mancante
    _fallisce_con(RuntimeError("rete")),    # errore imprevisto
    _fallisce_con(SystemExit(2)),           # argparse
])
def test_il_servizio_parte_comunque(acquisisci, monkeypatch):
    monkeypatch.delenv("AGENTE_PORTA", raising=False)
    server = ServerFinto()
    avvio.main(acquisisci=acquisisci, avvia_server=server)
    assert server.chiamate == [("api.app:app", {"host": "0.0.0.0", "port": 8000})]


def test_avviso_se_il_catalogo_non_e_pronto(caplog):
    assert avvio.prepara_catalogo(lambda argv: 1) is False
    assert "il servizio parte comunque" in caplog.text


def test_acquisizione_lanciata_senza_argomenti():
    ricevuti = []
    assert avvio.prepara_catalogo(lambda argv: ricevuti.append(argv) or 0) is True
    assert ricevuti == [[]]  # niente --aggiorna: nessuna richiesta se il catalogo è completo


def test_porta_da_ambiente(monkeypatch):
    monkeypatch.setenv("AGENTE_PORTA", "9000")
    server = ServerFinto()
    avvio.main(acquisisci=lambda argv: 0, avvia_server=server)
    assert server.chiamate[0][1]["port"] == 9000
