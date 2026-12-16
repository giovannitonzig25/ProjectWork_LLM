"""L'archivio finto deve restare allineato al vero: stessi metodi pubblici, stesse firme."""

import inspect

import pytest

from db import Archivio, DatabaseNonRaggiungibile
from tests.finti import ArchivioFinto


def metodi_pubblici(classe) -> dict:
    return {nome: inspect.signature(funzione)
            for nome, funzione in inspect.getmembers(classe, inspect.isfunction)
            if not nome.startswith("_")}


def test_stessi_metodi_e_firme():
    assert metodi_pubblici(ArchivioFinto) == metodi_pubblici(Archivio)


def test_finto_spento():
    archivio = ArchivioFinto()
    archivio.spento = True
    with pytest.raises(DatabaseNonRaggiungibile):
        archivio.elenca_conversazioni()
