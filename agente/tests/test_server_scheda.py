"""Server MCP `scheda` interrogato con il client fastmcp in memoria (specs/strumenti-scheda)."""

import asyncio
import json
import logging

import pytest
from fastmcp import Client

from mcp_scheda import server, strumenti
from tests.finti import ALIMENTI_PROVA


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


ADULTO = {"peso_kg": 75, "altezza_cm": 178, "eta": 30, "sesso": "m",
          "allenamenti_settimana": 3, "obiettivo": "mantenimento"}


def test_strumenti_esposti():
    strumenti_mcp = {t.name: t for t in _elenco_strumenti()}
    assert set(strumenti_mcp) == {"calcola_fabbisogno", "cerca_alimento"}
    calcola = strumenti_mcp["calcola_fabbisogno"]
    assert "tabella di riferimento" in calcola.description
    assert "Mifflin" not in calcola.description and "Katch" not in calcola.description
    assert set(calcola.inputSchema["required"]) == set(ADULTO)
    assert set(calcola.inputSchema["properties"]) == set(ADULTO) | {"lavoro_fisico"}
    obiettivo = json.dumps(calcola.inputSchema["properties"]["obiettivo"])
    for valore in ("mantenimento", "perdere_peso", "ricomposizione", "massa"):
        assert valore in obiettivo
    cerca = strumenti_mcp["cerca_alimento"]
    assert "frutta a guscio" in cerca.description
    assert set(cerca.inputSchema["properties"]) == {"nome", "gruppo", "allergeni_da_escludere"}


def test_chiamata_calcola_fabbisogno():
    r = _chiama("calcola_fabbisogno", dict(ADULTO, peso_kg=95, altezza_cm=176,
                                           allenamenti_settimana=4, obiettivo="perdere_peso"))
    assert r["esito"] == "ok"
    assert r["calcolo"]["valore_base"] == {"energia_kcal": 2500}
    assert r["fabbisogno"] == {"energia_kcal": 2188}


def test_chiamata_calcola_fabbisogno_con_lavoro_fisico():
    r = _chiama("calcola_fabbisogno", dict(ADULTO, lavoro_fisico=True))
    assert r["esito"] == "ok" and r["livello_attivita"]["id"] == "molto_attivo"


def test_chiamata_calcola_fabbisogno_escluso():
    r = _chiama("calcola_fabbisogno", dict(ADULTO, eta=16))
    assert r["esito"] == "escluso"


def test_chiamata_cerca_alimento(tabella_alimenti_prova):
    r = _chiama("cerca_alimento", {"gruppo": "legumi"})
    assert r["esito"] == "ok"
    assert [a["nome"] for a in r["alimenti"]] == ["Ceci di prova"]


def test_log_della_chiamata(tabella_alimenti_prova, caplog):
    with caplog.at_level(logging.INFO, logger="mcp_scheda"):
        _chiama("cerca_alimento", {"gruppo": "legumi"})
    [riga] = [r.getMessage() for r in caplog.records if r.getMessage().startswith("strumento=")]
    assert "strumento=cerca_alimento" in riga
    assert '"gruppo": "legumi"' in riga
    assert "esito=ok" in riga and "durata_ms=" in riga


def test_server_avviato_con_tabella_non_valida(tmp_path, monkeypatch):
    voci = [dict(ALIMENTI_PROVA[0], valori_100g=dict(ALIMENTI_PROVA[0]["valori_100g"],
                                                       proteine=None))]
    percorso = tmp_path / "alimenti.json"
    percorso.write_text(json.dumps({"alimenti": voci}), encoding="utf-8")
    monkeypatch.setenv("ALIMENTI_PATH", str(percorso))
    r = _chiama("cerca_alimento", {"gruppo": "cereali"})
    assert r["esito"] == "errore"
    assert "Pasta di prova" in r["messaggio"]
    assert _chiama("calcola_fabbisogno", ADULTO)["esito"] == "ok"


def test_errore_imprevisto_senza_traceback(monkeypatch, caplog):
    def guasto(**_):
        raise RuntimeError("disco rotto")

    monkeypatch.setattr(strumenti, "calcola_fabbisogno", guasto)
    with caplog.at_level(logging.INFO, logger="mcp_scheda"):
        r = _chiama("calcola_fabbisogno", ADULTO)
    assert r["esito"] == "errore"
    assert "disco rotto" not in r["messaggio"]
    assert "disco rotto" in caplog.text


def test_tabella_reale_valida():
    """Task 2.5: la tabella reale (config/alimenti.json) si carica con la validazione."""
    from mcp_scheda import alimenti, calcolo

    parametri = calcolo.carica_parametri()
    dati = json.loads(alimenti.percorso_predefinito().read_text(encoding="utf-8"))
    if any(v is None for voce in dati["alimenti"] for v in voce["valori_100g"].values()):
        pytest.skip("tabella degli alimenti non ancora compilata con i valori CREA (task 2.5)")
    tabella = alimenti.carica(None, parametri["gruppi_alimenti"],
                              parametri["tolleranza_kcal_tabella"])
    assert {v["gruppo"] for v in tabella} == set(parametri["gruppi_alimenti"])
