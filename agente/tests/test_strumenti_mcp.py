"""Caricamento degli strumenti dai server MCP reali `prodotti` e `scheda` (stdio, catalogo e
tabella di prova, nessuna rete)."""

import asyncio
import json
import sys

import pytest

from grafo import configurazione
from grafo.strumenti_mcp import StrumentiNonDisponibili, leggi_connessioni, strumenti_mcp


@pytest.fixture
def config(monkeypatch, catalogo_prova, tabella_alimenti_prova):
    monkeypatch.setenv("LLM_MODELLO", "finto")
    return configurazione.carica()


def test_connessioni_completate(config):
    connessioni = leggi_connessioni(config.mcp_config)
    assert list(connessioni) == ["prodotti", "scheda"]
    connessione = connessioni["prodotti"]
    assert connessione["command"] == sys.executable
    assert connessione["cwd"] == str(configurazione.CARTELLA_AGENTE)
    assert "CATALOGO_DB_PATH" in connessione["env"]


def test_carica_e_usa_gli_strumenti_del_server(config):
    async def main():
        async with strumenti_mcp(config) as strumenti:
            per_nome = {s.name: s for s in strumenti}
            assert set(per_nome) == {"cerca_prodotto", "verifica_allergeni",
                                     "calcola_fabbisogno", "cerca_alimento"}
            assert "catalogo locale" in per_nome["cerca_prodotto"].description
            risultato = await per_nome["cerca_prodotto"].ainvoke({"codice_a_barre": "8000000000066"})
            alimento = await per_nome["cerca_alimento"].ainvoke({"gruppo": "legumi"})
            return json.loads(risultato[0]["text"]), json.loads(alimento[0]["text"])

    dati, alimento = asyncio.run(main())
    assert dati["prodotti"][0]["nome"] == "Yogurt greco bianco"
    assert alimento["alimenti"][0]["nome"] == "Ceci di prova"  # ALIMENTI_PATH passa al server


def test_comando_inesistente(monkeypatch, tmp_path, config):
    file_config = tmp_path / "mcp.json"
    file_config.write_text(json.dumps({"rotto": {
        "transport": "stdio", "command": "comando-che-non-esiste-xyz", "args": [],
    }}), encoding="utf-8")
    monkeypatch.setenv("MCP_CONFIG", str(file_config))

    async def main():
        async with strumenti_mcp(configurazione.carica()):
            pass

    with pytest.raises(StrumentiNonDisponibili, match="rotto"):
        asyncio.run(main())


def test_configurazione_illeggibile(monkeypatch, tmp_path, config):
    monkeypatch.setenv("MCP_CONFIG", str(tmp_path / "manca.json"))
    with pytest.raises(StrumentiNonDisponibili, match="illeggibile"):
        leggi_connessioni(configurazione.carica().mcp_config)


def test_nomi_duplicati_tra_server(monkeypatch, tmp_path, config):
    server = {"transport": "stdio", "command": "python", "args": ["-m", "mcp_prodotti.server"]}
    file_config = tmp_path / "mcp.json"
    file_config.write_text(json.dumps({"uno": server, "due": server}), encoding="utf-8")
    monkeypatch.setenv("MCP_CONFIG", str(file_config))

    async def main():
        async with strumenti_mcp(configurazione.carica()):
            pass

    with pytest.raises(StrumentiNonDisponibili, match="stesso nome"):
        asyncio.run(main())
