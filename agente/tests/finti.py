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


class _ProfiloFinto:
    """Estrazione del profilo della scheda: restituisce i profili programmati (dict o eccezioni)."""

    def __init__(self, modello):
        self.modello = modello

    async def ainvoke(self, messaggi):
        self.modello.chiamate_profilo.append(messaggi)
        if not self.modello.profili:
            raise AssertionError("ModelloFinto: nessun profilo programmato rimasto")
        profilo = self.modello.profili.pop(0)
        if isinstance(profilo, Exception):
            raise profilo
        return profilo


class ModelloFinto:
    """Restituisce in ordine le risposte programmate e registra cosa riceve."""

    def __init__(self, risposte=(), esiti_router=(), profili=()):
        self.risposte = list(risposte)
        self.esiti_router = list(esiti_router)
        self.profili = list(profili)
        self.chiamate_modello: list[list] = []
        self.chiamate_router: list[list] = []
        self.chiamate_profilo: list[list] = []
        self.strumenti_collegati: list[str] = []

    def bind_tools(self, strumenti):
        self.strumenti_collegati = [s.name for s in strumenti]
        return self

    def with_structured_output(self, schema, **_):
        if getattr(schema, "__name__", "") == "ProfiloUtente":
            return _ProfiloFinto(self)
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


# Formato del Retrieval (feature/rag, change rag-ingestion-baseline, design D14):
# direttiva intera da 1 a 13 e titolo_direttiva a parte.
PASSAGGI_RAG = [
    {"id": "d7-s1-c1", "testo": "Riduci progressivamente l'uso di sale.",
     "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
     "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "COME COMPORTARSI",
     "pagina": 101, "pagina_fine": 101, "pagina_pdf": 102, "punteggio": 0.71,
     "contiene_tabella": False, "qualita_estrazione": "buona"},
]


@tool("cerca_linee_guida")
async def cerca_linee_guida_rag(query: str, direttiva: int | None = None, k: int = 5) -> str:
    """Cerca passaggi nelle Linee guida CREA (finto, formato di feature/rag)."""
    return json.dumps({"esito": "ok", "messaggio": "Trovato 1 passaggio.", "nota": None,
                       "passaggi": PASSAGGI_RAG})


@tool
async def strumento_guasto(valore: str) -> str:
    """Strumento che fallisce sempre con un errore imprevisto."""
    raise RuntimeError("connessione persa con il server")


@tool
async def strumento_validazione(valore: str) -> str:
    """Strumento che segnala un errore di validazione, come un server MCP."""
    raise ToolException("1 validation error: valore deve contenere solo cifre")


# --- tabella degli alimenti di prova (change scheda-alimentare) ------------------------
# Valori scritti a mano per i test: NON sono quelli delle Tabelle CREA.

def voce_alimento(nome, gruppo, kcal, p, c, g, allergeni=(), porzione=80):
    return {"nome": nome, "gruppo": gruppo, "stato": "crudo",
            "valori_100g": {"energia_kcal": kcal, "proteine": p, "carboidrati": c,
                            "grassi": g, "fibre": 1.0},
            "porzione_g": porzione, "frequenza_settimanale": 3, "allergeni": list(allergeni),
            "fonte": {"documento": "tabella di prova", "voce": nome}}


ALIMENTI_PROVA = [
    voce_alimento("Pasta di prova", "cereali", 350, 12, 72, 1.5, ["glutine"]),
    voce_alimento("Riso di prova", "cereali", 340, 7, 78, 0.5),
    voce_alimento("Pane di prova", "cereali", 270, 8, 56, 1.5, ["glutine"], porzione=50),
    voce_alimento("Ceci di prova", "legumi", 330, 20, 50, 6, porzione=50),
    voce_alimento("Pollo di prova", "carne", 110, 23, 0, 1.5, porzione=100),
    voce_alimento("Merluzzo di prova", "pesce", 80, 17, 0, 0.7, ["pesce"], porzione=150),
    voce_alimento("Uovo di prova", "uova", 130, 12.5, 0.5, 8.5, ["uova"], porzione=50),
    voce_alimento("Ricotta di prova", "latticini", 145, 9, 3.5, 11, ["latte"], porzione=100),
    voce_alimento("Zucchine di prova", "verdura", 15, 1.3, 1.5, 0.1, porzione=200),
    voce_alimento("Mela di prova", "frutta", 50, 0.3, 12, 0.2, porzione=150),
    voce_alimento("Olio di prova", "condimenti", 899, 0, 0, 99.9, porzione=10),
]
