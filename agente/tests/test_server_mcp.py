"""Server MCP interrogato con il client fastmcp in memoria (nessun processo, nessuna rete)."""

import asyncio
import logging
import sys

from fastmcp import Client

from mcp_prodotti import server, strumenti


def _chiama(nome: str, argomenti: dict) -> dict:
    async def main():
        async with Client(server.mcp) as client:
            risultato = await client.call_tool(nome, argomenti)
            return risultato.structured_content

    return asyncio.run(main())


def _elenco_strumenti():
    async def main():
        async with Client(server.mcp) as client:
            return await client.list_tools()

    return asyncio.run(main())


def test_elenco_strumenti_con_descrizione_e_parametri():
    strumenti_mcp = {t.name: t for t in _elenco_strumenti()}
    assert set(strumenti_mcp) == {"cerca_prodotto", "verifica_allergeni"}

    cerca = strumenti_mcp["cerca_prodotto"]
    assert "catalogo locale" in cerca.description
    assert set(cerca.inputSchema["properties"]) == {"nome", "codice_a_barre", "categoria"}

    verifica = strumenti_mcp["verifica_allergeni"]
    assert "frutta a guscio" in verifica.description
    # rimanda a cerca_prodotto per ricavare il codice da un nome (change procedura-strumenti-prompt)
    assert "ricavalo prima con\n`cerca_prodotto`" in verifica.description
    assert "non chiederlo all'utente" in verifica.description
    assert verifica.inputSchema["required"] == ["codice_a_barre", "allergeni"]
    assert verifica.inputSchema["properties"]["allergeni"]["type"] == "array"


def test_chiamata_cerca_prodotto(catalogo_prova):
    r = _chiama("cerca_prodotto", {"codice_a_barre": "8000000000066"})
    assert r["esito"] == "ok"
    assert r["prodotti"][0]["nome"] == "Yogurt greco bianco"


def test_chiamata_verifica_allergeni(catalogo_prova):
    r = _chiama("verifica_allergeni", {"codice_a_barre": "8000000000028", "allergeni": ["frutta a guscio"]})
    assert r["risultati"][0]["esito"] == "tracce"


def test_errore_imprevisto_senza_traceback(catalogo_prova, monkeypatch, caplog):
    def guasto(**_):
        raise RuntimeError("disco rotto")

    monkeypatch.setattr(strumenti, "cerca_prodotto", guasto)
    with caplog.at_level(logging.INFO, logger="mcp_prodotti"):
        r = _chiama("cerca_prodotto", {"nome": "yogurt"})
    assert r["esito"] == "errore"
    assert "Traceback" not in r["messaggio"] and "disco rotto" not in r["messaggio"]
    assert "disco rotto" in caplog.text  # il dettaglio resta solo nel log


def test_riga_di_log_per_chiamata(catalogo_prova, caplog):
    with caplog.at_level(logging.INFO, logger="mcp_prodotti"):
        _chiama("cerca_prodotto", {"nome": "biscotti"})
    [riga] = [r.getMessage() for r in caplog.records if r.getMessage().startswith("strumento=")]
    assert "strumento=cerca_prodotto" in riga
    assert '"nome": "biscotti"' in riga
    assert "esito=ok" in riga
    assert "durata_ms=" in riga


def test_log_configurato_su_stderr():
    server.configura_log()
    try:
        assert any(getattr(h, "stream", None) is sys.stderr for h in server.log.handlers)
    finally:
        server.log.handlers.clear()
