"""Un turno di conversazione nel formato del contratto 2 (design D7, D9).

    esegui_turno(cronologia) -> {"risposta", "fonti", "strumenti", "errore", "allegato"}

L'agente è stateless: ogni chiamata riceve tutta la cronologia della conversazione
e non conserva nulla. Nessuna eccezione esce da qui: gli errori diventano `errore`.
"""

import asyncio
import logging

import openai
from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError

from grafo import configurazione
from grafo.grafo import crea_grafo, stato_iniziale
from grafo.strumenti_mcp import StrumentiNonDisponibili, strumenti_mcp

log = logging.getLogger("agente")

RUOLI = {"utente": HumanMessage, "assistente": AIMessage}

MESSAGGI_ERRORE = {
    "richiesta_non_valida": (
        "La richiesta non è valida: serve la cronologia della conversazione con l'ultimo "
        "messaggio dell'utente."
    ),
    "modello_non_raggiungibile": (
        "Il modello linguistico non risponde. Verificare che LM Studio sia avviato e che il "
        "modello sia caricato, poi riprovare."
    ),
    "strumenti_non_disponibili": (
        "Gli strumenti dell'assistente non sono disponibili in questo momento. Riprovare più tardi."
    ),
    "tempo_scaduto": (
        "L'assistente ha impiegato troppo tempo a rispondere. Riprovare, magari con una "
        "domanda più semplice."
    ),
    "errore_interno": "Si è verificato un errore interno dell'assistente. Riprovare più tardi.",
}


def risultato_errore(codice: str, messaggio: str | None = None) -> dict:
    return {
        "risposta": "", "fonti": [], "strumenti": [],
        "errore": {"codice": codice, "messaggio": messaggio or MESSAGGI_ERRORE[codice]},
        "allegato": None,
    }


def converti_cronologia(cronologia) -> list | None:
    """Messaggi del contratto 2 -> messaggi LangChain. None se la cronologia non è valida."""
    if not isinstance(cronologia, list) or not cronologia:
        return None
    messaggi = []
    for elemento in cronologia:
        if not isinstance(elemento, dict):
            return None
        classe = RUOLI.get(elemento.get("ruolo"))
        contenuto = elemento.get("contenuto")
        if classe is None or not isinstance(contenuto, str) or not contenuto.strip():
            return None
        messaggi.append(classe(contenuto))
    if not isinstance(messaggi[-1], HumanMessage):
        return None
    return messaggi


def crea_modelli(config: configurazione.Configurazione):
    """Modello dell'agente e modello del router: stesso modello, livello di ragionamento
    configurabile separatamente (LLM_REASONING, LLM_REASONING_ROUTER)."""
    comuni = dict(
        base_url=config.llm_base_url, api_key=config.llm_api_key, model=config.llm_modello,
        temperature=config.llm_temperatura, timeout=config.llm_timeout, max_retries=1,
    )
    def con_reasoning(livello: str | None) -> ChatOpenAI:
        # reasoning_effort si invia solo se configurato: non tutti i modelli lo accettano
        return ChatOpenAI(**comuni, reasoning_effort=livello) if livello else ChatOpenAI(**comuni)

    modello = con_reasoning(config.llm_reasoning)
    if config.llm_reasoning_router == config.llm_reasoning:
        return modello, modello
    return modello, con_reasoning(config.llm_reasoning_router)


async def _esegui(messaggi, modello, modello_router, strumenti, config) -> dict:
    grafo = crea_grafo(modello, strumenti, config, modello_router)
    stato = await grafo.ainvoke(
        stato_iniziale(messaggi),
        config={"recursion_limit": 2 * config.max_passi + 10},  # rete di sicurezza (D3)
    )
    return {
        "risposta": stato["risposta"],
        "fonti": stato.get("fonti", []),
        "strumenti": stato.get("strumenti_usati", []),
        "errore": None,
        "allegato": stato.get("allegato"),  # PDF del piano, solo nel ramo scheda (D27)
    }


async def esegui_turno(cronologia, *, modello=None, modello_router=None, strumenti=None) -> dict:
    """Esegue un turno. Modello e strumenti si possono passare (test); altrimenti si creano
    da configurazione: ChatOpenAI verso LM Studio e sessioni MCP aperte per questo turno."""
    messaggi = converti_cronologia(cronologia)
    if messaggi is None:
        return risultato_errore("richiesta_non_valida")
    try:
        config = configurazione.carica(richiedi_modello=modello is None)
    except configurazione.ConfigurazioneMancante as errore:
        log.error("configurazione: %s", errore)
        return risultato_errore("errore_interno", str(errore))

    async def turno() -> dict:
        nonlocal modello, modello_router
        if modello is None:
            modello, modello_router = crea_modelli(config)
        if strumenti is not None:
            return await _esegui(messaggi, modello, modello_router, strumenti, config)
        async with strumenti_mcp(config) as caricati:
            return await _esegui(messaggi, modello, modello_router, caricati, config)

    try:
        # limite sull'intero turno (D19): superato, il turno si interrompe con un errore chiaro
        return await asyncio.wait_for(turno(), timeout=config.turno_timeout)
    except TimeoutError:
        log.error("turno interrotto: superato TURNO_TIMEOUT di %s s", config.turno_timeout)
        return risultato_errore("tempo_scaduto")
    except openai.APIConnectionError as errore:  # comprende il timeout
        log.error("modello non raggiungibile: %s: %s", type(errore).__name__, errore)
        return risultato_errore("modello_non_raggiungibile")
    except openai.APIStatusError as errore:
        log.error("il server del modello ha risposto HTTP %s: %s", errore.status_code, errore)
        return risultato_errore("modello_non_raggiungibile", (
            f"Il server del modello ha risposto con un errore (HTTP {errore.status_code}). "
            "Verificare che il modello indicato in LLM_MODELLO sia caricato in LM Studio."
        ))
    except StrumentiNonDisponibili as errore:
        log.error("strumenti non disponibili: %s", errore)
        return risultato_errore("strumenti_non_disponibili")
    except GraphRecursionError:
        log.error("limite di ricorsione del grafo superato")
        return risultato_errore("errore_interno")
    except Exception:
        log.exception("errore imprevisto nel turno")  # traceback solo nel log
        return risultato_errore("errore_interno")
