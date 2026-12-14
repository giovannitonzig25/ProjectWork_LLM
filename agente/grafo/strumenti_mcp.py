"""Strumenti caricati dai server MCP elencati in configurazione (design D8).

Una sessione stdio per server, aperta all'inizio del turno e chiusa alla fine
(Lez. 5 p.22: durata della connessione gestita esplicitamente). Il catalogo degli
strumenti arriva dai server, nessuno schema è scritto a mano (Lez. 5 p.20).
"""

import json
import os
import sys
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from grafo.configurazione import CARTELLA_AGENTE, Configurazione


class StrumentiNonDisponibili(Exception):
    """Un server MCP non è configurato correttamente o non si avvia."""


def leggi_connessioni(percorso: Path) -> dict[str, dict]:
    """Legge mcp_server.json e completa i campi: interprete corrente, cartella, ambiente.

    Un `cwd` relativo è risolto rispetto ad agente/: `../retrieval` indica la cartella del
    Retrieval sia nel repository sia nel container (/app/agente → /app/retrieval)."""
    try:
        server = json.loads(Path(percorso).read_text(encoding="utf-8"))
    except (OSError, ValueError) as errore:
        raise StrumentiNonDisponibili(f"configurazione MCP illeggibile ({percorso}): {errore}") from None
    connessioni = {}
    for nome, connessione in server.items():
        connessione = dict(connessione)
        if connessione.get("command") == "python":
            connessione["command"] = sys.executable  # stesso interprete (e venv) dell'agente
        cartella = Path(connessione.get("cwd") or CARTELLA_AGENTE)
        connessione["cwd"] = str(cartella if cartella.is_absolute() else (CARTELLA_AGENTE / cartella).resolve())
        connessione.setdefault("env", dict(os.environ))
        connessioni[nome] = connessione
    return connessioni


def _eccezione_originale(errore: BaseException) -> BaseException:
    """Le sessioni MCP usano gruppi di task anyio, che avvolgono le eccezioni in un
    ExceptionGroup: si risale alla prima eccezione vera, così chi chiama può riconoscerla."""
    while isinstance(errore, BaseExceptionGroup) and errore.exceptions:
        errore = errore.exceptions[0]
    return errore


@asynccontextmanager
async def strumenti_mcp(config: Configurazione) -> AsyncIterator[list]:
    """Apre una sessione per ogni server configurato e restituisce tutti gli strumenti.

    Le eccezioni sollevate dentro il blocco `async with` (es. dal grafo) escono
    senza l'involucro ExceptionGroup.
    """
    try:
        async with _sessioni(config) as strumenti:
            yield strumenti
    except BaseExceptionGroup as gruppo:
        raise _eccezione_originale(gruppo) from None


@asynccontextmanager
async def _sessioni(config: Configurazione) -> AsyncIterator[list]:
    connessioni = leggi_connessioni(config.mcp_config)
    client = MultiServerMCPClient(connessioni)
    async with AsyncExitStack() as sessioni:
        strumenti = []
        for nome in connessioni:
            try:
                sessione = await sessioni.enter_async_context(client.session(nome))
                # handle_tool_errors=False: gli errori arrivano come ToolException (design, task 1.1)
                strumenti += await load_mcp_tools(sessione, handle_tool_errors=False)
            except Exception as errore:
                raise StrumentiNonDisponibili(
                    f"server MCP '{nome}' non avviabile: {type(errore).__name__}: {errore}"
                ) from None
        nomi = [s.name for s in strumenti]
        doppi = sorted({n for n in nomi if nomi.count(n) > 1})
        if doppi:  # due server non devono esporre strumenti con lo stesso nome (Lez. 5 p.29)
            raise StrumentiNonDisponibili(f"strumenti con lo stesso nome su più server: {doppi}")
        yield strumenti
