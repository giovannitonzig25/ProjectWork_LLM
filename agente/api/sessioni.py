"""Sessioni MCP aperte una volta sola e condivise tra le richieste (design api-agente, D3).

Le sessioni MCP sono context manager di anyio: vanno chiuse nello stesso task in cui sono
state aperte, altrimenti si ottiene "Attempted to exit cancel scope in a different task".
Il servizio però le apre all'avvio, può riaprirle durante una richiesta (se all'avvio non
sono partite) e le chiude allo spegnimento, cioè in task diversi. Per questo le sessioni
vivono in un task di fondo dedicato:

    apri()  -> avvia il task, che entra in strumenti_mcp() e segnala "pronto" (o l'errore)
    chiudi() -> imposta l'evento di arresto; il task esce da strumenti_mcp() da solo
"""

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from grafo import configurazione
from grafo.strumenti_mcp import StrumentiNonDisponibili, strumenti_mcp

log = logging.getLogger("agente.api")


def _contesto_predefinito() -> AbstractAsyncContextManager[list]:
    # la configurazione si rilegge a ogni apertura: le sessioni non richiedono LLM_MODELLO
    return strumenti_mcp(configurazione.carica(richiedi_modello=False))


class GestoreSessioni:
    """Tiene aperte le sessioni MCP e offre gli strumenti caricati alle richieste."""

    def __init__(self, apri_contesto: Callable[[], AbstractAsyncContextManager[list]] | None = None):
        self._apri_contesto = apri_contesto or _contesto_predefinito
        self._task: asyncio.Task | None = None
        self._arresto: asyncio.Event | None = None
        self._lock = asyncio.Lock()
        self.strumenti: list | None = None
        self.errore: str | None = None

    @property
    def aperto(self) -> bool:
        return self.strumenti is not None

    async def apri(self) -> bool:
        """Apre le sessioni se non sono già aperte. True se gli strumenti sono disponibili."""
        async with self._lock:  # due richieste contemporanee non aprono due volte
            if self.aperto:
                return True
            pronto = asyncio.get_running_loop().create_future()
            self._arresto = asyncio.Event()
            self._task = asyncio.create_task(self._vivi(pronto, self._arresto))
            try:
                self.strumenti = await pronto
            except Exception as errore:
                await self._task  # il task è già terminato: si raccoglie
                self._task = None
                self.errore = str(errore) or type(errore).__name__
                log.error("sessioni MCP non aperte: %s", self.errore)
                return False
            self.errore = None
            log.info("sessioni MCP aperte: %s", ", ".join(s.name for s in self.strumenti))
            return True

    async def _vivi(self, pronto: asyncio.Future, arresto: asyncio.Event) -> None:
        """Corpo del task di fondo: apre, segnala, attende l'arresto, chiude (stesso task)."""
        try:
            async with self._apri_contesto() as strumenti:
                pronto.set_result(list(strumenti))
                await arresto.wait()
        except Exception as errore:
            if not pronto.done():
                pronto.set_exception(errore)
            else:
                log.error("errore alla chiusura delle sessioni MCP: %s", errore)

    async def strumenti_pronti(self) -> list:
        """Gli strumenti caricati; se le sessioni sono chiuse riprova ad aprirle."""
        if self.aperto or await self.apri():
            return self.strumenti
        raise StrumentiNonDisponibili(self.errore)

    async def chiudi(self) -> None:
        """Chiude le sessioni e termina i processi dei server MCP."""
        if self._task is not None:
            self._arresto.set()
            await self._task
            self._task = None
            log.info("sessioni MCP chiuse")
        self.strumenti = None

    def stato(self) -> dict:
        """Stato degli strumenti per GET /health."""
        if self.aperto:
            return {"disponibili": True, "nomi": [s.name for s in self.strumenti], "messaggio": None}
        motivo = self.errore or "sessioni non ancora aperte"
        return {"disponibili": False, "nomi": [],
                "messaggio": f"Gli strumenti non sono disponibili: {motivo}."}
