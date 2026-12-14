"""Gestore delle sessioni MCP del servizio (spec servizio-agente), con il server `prodotti` reale."""

import asyncio
import json

import pytest

from api.sessioni import GestoreSessioni
from grafo.strumenti_mcp import StrumentiNonDisponibili


@pytest.fixture
def ambiente(monkeypatch, catalogo_prova):
    return monkeypatch


@pytest.fixture
def config_rotta(tmp_path):
    file_config = tmp_path / "mcp.json"
    file_config.write_text(json.dumps({"rotto": {
        "transport": "stdio", "command": "comando-che-non-esiste-xyz", "args": []}}), encoding="utf-8")
    return str(file_config)


def test_apre_una_volta_e_riusa_le_sessioni(ambiente):
    async def main():
        gestore = GestoreSessioni()
        assert await gestore.apri()
        task = gestore._task
        primi = await gestore.strumenti_pronti()
        secondi = await gestore.strumenti_pronti()
        stato = gestore.stato()
        # stessi oggetti e stesso task: il server non è stato riavviato
        assert primi is secondi and gestore._task is task
        risultato = await {s.name: s for s in primi}["cerca_prodotto"].ainvoke(
            {"codice_a_barre": "8000000000066"})
        await gestore.chiudi()
        return stato, json.loads(risultato[0]["text"]), task

    stato, dati, task = asyncio.run(main())
    assert stato == {"disponibili": True, "nomi": ["cerca_prodotto", "verifica_allergeni",
                               "calcola_fabbisogno", "cerca_alimento", "cerca_linee_guida"],
                     "messaggio": None}
    assert dati["prodotti"][0]["nome"] == "Yogurt greco bianco"
    assert task.done() and task.exception() is None


def test_server_non_avviabile(ambiente, config_rotta):
    ambiente.setenv("MCP_CONFIG", config_rotta)

    async def main():
        gestore = GestoreSessioni()
        assert not await gestore.apri()
        with pytest.raises(StrumentiNonDisponibili, match="rotto"):
            await gestore.strumenti_pronti()
        stato = gestore.stato()
        await gestore.chiudi()
        return stato

    stato = asyncio.run(main())
    assert stato["disponibili"] is False and stato["nomi"] == []
    assert "rotto" in stato["messaggio"]


def test_riapre_quando_il_server_torna_disponibile(ambiente, config_rotta):
    async def main():
        ambiente.setenv("MCP_CONFIG", config_rotta)
        gestore = GestoreSessioni()
        assert not await gestore.apri()
        ambiente.delenv("MCP_CONFIG")  # configurazione corretta: torna quella predefinita
        strumenti = await gestore.strumenti_pronti()
        assert gestore.stato()["disponibili"] and gestore.errore is None
        await gestore.chiudi()
        return [s.name for s in strumenti]

    assert asyncio.run(main()) == ["cerca_prodotto", "verifica_allergeni",
                                   "calcola_fabbisogno", "cerca_alimento", "cerca_linee_guida"]


def test_aperte_in_un_task_e_chiuse_in_un_altro(ambiente, caplog):
    """Il caso del servizio: apertura durante una richiesta, chiusura allo spegnimento."""
    async def main():
        gestore = GestoreSessioni()
        await asyncio.create_task(gestore.strumenti_pronti())  # "richiesta"
        await gestore.chiudi()  # "spegnimento", in un altro task
        return gestore

    gestore = asyncio.run(main())
    assert not gestore.aperto and gestore._task is None
    # un errore "cancel scope in a different task" verrebbe registrato nel log
    assert not [r for r in caplog.records if r.levelname == "ERROR"]


def test_due_aperture_contemporanee_avviano_un_solo_task(ambiente):
    aperture = []

    class ContestoFinto:
        async def __aenter__(self):
            aperture.append(1)
            await asyncio.sleep(0.05)
            return []

        async def __aexit__(self, *eccezione):
            return False

    async def main():
        gestore = GestoreSessioni(apri_contesto=ContestoFinto)
        await asyncio.gather(gestore.strumenti_pronti(), gestore.strumenti_pronti())
        await gestore.chiudi()

    asyncio.run(main())
    assert aperture == [1]
