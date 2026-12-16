"""Il backend finto deve restare allineato al vero client: stessi metodi pubblici, stesse firme."""

import inspect

import pytest

from backend import ClienteBackend, ErroreBackend
from tests.finti import BackendFinto


def metodi_pubblici(classe) -> dict:
    return {nome: inspect.signature(funzione)
            for nome, funzione in inspect.getmembers(classe, inspect.isfunction)
            if not nome.startswith("_")}


def test_stessi_metodi_e_firme():
    finto = metodi_pubblici(BackendFinto)
    finto.pop("aggiungi")  # solo per preparare i test
    assert finto == metodi_pubblici(ClienteBackend)


def test_finto_spento():
    backend = BackendFinto()
    backend.spento = True
    with pytest.raises(ErroreBackend, match="non è raggiungibile"):
        backend.elenca()


def test_errore_invio_503():
    backend = BackendFinto()
    c = backend.aggiungi("Chat")
    backend.errore_invio = (503, "Il database non è raggiungibile: riprovare tra poco.")
    with pytest.raises(ErroreBackend) as errore:
        backend.invia(c, "Ciao")
    assert errore.value.stato == 503
