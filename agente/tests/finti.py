"""Modello e strumenti finti per testare il grafo senza LM Studio (design D10).

Le classi fake di langchain-core non supportano bind_tools, quindi qui c'è un modello
minimo con risposte programmate.
"""

import asyncio
import json

import httpx
import openai
from langchain_core.messages import AIMessage
from langchain_core.tools import ToolException, tool


def chiamata(nome: str, argomenti: dict, id_: str = "call_1") -> AIMessage:
    """AIMessage del modello che richiede uno strumento."""
    return AIMessage(content="", tool_calls=[{"name": nome, "args": argomenti, "id": id_}])


def errore_connessione() -> openai.APIConnectionError:
    return openai.APIConnectionError(request=httpx.Request("POST", "http://localhost:1234/v1"))


class EsitoRouterFinto:
    def __init__(self, categoria: str, motivo: str = "motivo di prova"):
        self.categoria = categoria
        self.motivo = motivo


class _RouterFinto:
    def __init__(self, modello):
        self.modello = modello

    async def ainvoke(self, messaggi):
        self.modello.chiamate_router.append(messaggi)
        if not self.modello.esiti_router:
            return EsitoRouterFinto("in_ambito")
        esito = self.modello.esiti_router.pop(0)
        if isinstance(esito, Exception):
            raise esito
        return esito


class ModelloFinto:
    """Restituisce in ordine le risposte programmate e registra cosa riceve."""

    def __init__(self, risposte=(), esiti_router=()):
        self.risposte = list(risposte)
        self.esiti_router = list(esiti_router)
        self.chiamate_modello: list[list] = []
        self.chiamate_router: list[list] = []
        self.strumenti_collegati: list[str] = []

    def bind_tools(self, strumenti):
        self.strumenti_collegati = [s.name for s in strumenti]
        return self

    def with_structured_output(self, schema, **_):
        return _RouterFinto(self)

    async def ainvoke(self, messaggi):
        self.chiamate_modello.append(messaggi)
        if not self.risposte:
            raise AssertionError("ModelloFinto: nessuna risposta programmata rimasta")
        risposta = self.risposte.pop(0)
        if isinstance(risposta, Exception):
            raise risposta
        return risposta


class ModelloLento(ModelloFinto):
    """Come ModelloFinto, ma ogni risposta arriva dopo `attesa` secondi (limite del turno)."""

    def __init__(self, attesa: float, risposte=(), esiti_router=()):
        super().__init__(risposte, esiti_router)
        self.attesa = attesa

    async def ainvoke(self, messaggi):
        await asyncio.sleep(self.attesa)
        return await super().ainvoke(messaggi)


# --- strumenti finti --------------------------------------------------------

PASSAGGI_FINTI = [
    {"id": "12.3", "testo": "Consumare almeno 5 porzioni di frutta e verdura al giorno.",
     "direttiva": "frutta-verdura", "sezione": "Quanta frutta e verdura", "pagina": 41,
     "punteggio": 0.82},
    {"id": "12.4", "testo": "Variare i colori di frutta e verdura.",
     "direttiva": "frutta-verdura", "sezione": "Varietà", "pagina": 42, "punteggio": 0.71},
]


@tool
async def cerca_linee_guida(query: str, direttiva: str | None = None, k: int = 3) -> str:
    """Cerca passaggi nelle Linee guida CREA (finto, conforme al contratto 1)."""
    return json.dumps({"passaggi": PASSAGGI_FINTI, "nota": None})


@tool
async def strumento_guasto(valore: str) -> str:
    """Strumento che fallisce sempre con un errore imprevisto."""
    raise RuntimeError("connessione persa con il server")


@tool
async def strumento_validazione(valore: str) -> str:
    """Strumento che segnala un errore di validazione, come un server MCP."""
    raise ToolException("1 validation error: valore deve contenere solo cifre")
