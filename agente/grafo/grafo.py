"""Grafo dell'agente, forma B (design D2, D3, D4, D5, D11).

START → router ─fuori_ambito→ rifiuto → END
          └─in_ambito→ modello ─strumenti, passi < max→ strumenti → modello
                          ├─strumenti, passi ≥ max→ limite → controllo_finale → END
                          └─nessuno strumento→ controllo_finale → END

Modello e strumenti si passano a crea_grafo: nei test sono oggetti finti.
"""

import json
import logging
import time
from typing import Annotated, Literal, TypedDict

import openai
from langchain_core.messages import (
    AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage,
)
from langchain_core.tools import ToolException
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

from grafo import citazioni, valori
from grafo.configurazione import Configurazione
from grafo.prompt import (
    RISPOSTA_LIMITE, RISPOSTA_RIFIUTO, SYSTEM_PROMPT_AGENTE, SYSTEM_PROMPT_ROUTER,
)

log = logging.getLogger("agente")

MESSAGGI_PER_ROUTER = 4


class EsitoRouter(BaseModel):
    """Output strutturato del router (Lez. 6 p.4)."""

    categoria: Literal["in_ambito", "fuori_ambito"] = Field(
        description="in_ambito se la richiesta rientra nell'ambito dell'assistente"
    )
    motivo: str = Field(description="Una frase in italiano che spiega la scelta")


class Stato(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    categoria: str
    motivo: str
    passi: int
    strumenti_usati: list[dict]
    passaggi: dict[str, dict]
    ricerche: int
    limite_raggiunto: bool
    risposta: str
    fonti: list[dict]


def stato_iniziale(messaggi: list[AnyMessage]) -> Stato:
    return {
        "messages": messaggi, "passi": 0, "strumenti_usati": [], "passaggi": {},
        "ricerche": 0, "limite_raggiunto": False,
    }


def _testo(contenuto) -> str:
    """Contenuto di un messaggio o di un risultato MCP (stringa o lista di blocchi) come testo."""
    if isinstance(contenuto, str):
        return contenuto
    if isinstance(contenuto, list):
        return "".join(
            b.get("text", "") if isinstance(b, dict) else str(b) for b in contenuto
        )
    return str(contenuto)


def _come_dati(risultato) -> dict:
    """Risultato di uno strumento come dict: gli strumenti MCP restituiscono blocchi di testo JSON."""
    if isinstance(risultato, dict):
        return risultato
    testo = _testo(risultato)
    try:
        dati = json.loads(testo)
    except ValueError:
        return {"esito": "ok", "testo": testo}
    return dati if isinstance(dati, dict) else {"esito": "ok", "dati": dati}


def crea_grafo(modello, strumenti: list, config: Configurazione, modello_router=None):
    """Compila il grafo. `modello_router` permette parametri diversi per il router."""
    per_nome = {s.name: s for s in strumenti}
    modello_con_strumenti = modello.bind_tools(strumenti) if strumenti else modello
    router_strutturato = (modello_router or modello).with_structured_output(EsitoRouter)
    system_router = SYSTEM_PROMPT_ROUTER.format(ambito=config.testo_ambito())

    async def router(stato: Stato) -> dict:
        conversazione = [m for m in stato["messages"] if isinstance(m, (HumanMessage, AIMessage))]
        recenti = conversazione[-MESSAGGI_PER_ROUTER:]
        try:
            esito = await router_strutturato.ainvoke([SystemMessage(system_router), *recenti])
            categoria, motivo = esito.categoria, esito.motivo
        except openai.APIConnectionError:
            raise  # modello non raggiungibile: lo gestisce esegui_turno
        except Exception as errore:  # output non conforme allo schema o richiesta rifiutata
            log.warning("router: output non valido (%s: %s), si prosegue come in_ambito",
                        type(errore).__name__, str(errore)[:200])
            categoria, motivo = "in_ambito", "output del router non valido"
        prossimo = "rifiuto" if categoria == "fuori_ambito" else "modello"
        log.info("router categoria=%s motivo=%s prossimo=%s", categoria, json.dumps(motivo, ensure_ascii=False), prossimo)
        return {"categoria": categoria, "motivo": motivo}

    def dopo_router(stato: Stato) -> str:
        return "rifiuto" if stato["categoria"] == "fuori_ambito" else "modello"

    async def rifiuto(stato: Stato) -> dict:
        testo = RISPOSTA_RIFIUTO.format(motivo=stato["motivo"])
        return {"messages": [AIMessage(testo)], "risposta": testo, "fonti": []}

    async def nodo_modello(stato: Stato) -> dict:
        inizio = time.perf_counter()
        risposta = await modello_con_strumenti.ainvoke(
            [SystemMessage(SYSTEM_PROMPT_AGENTE), *stato["messages"]]
        )
        richieste = [c["name"] for c in getattr(risposta, "tool_calls", []) or []]
        log.info("modello passo=%d strumenti_richiesti=%s durata_ms=%d",
                 stato["passi"], richieste, round((time.perf_counter() - inizio) * 1000))
        return {"messages": [risposta]}

    def dopo_modello(stato: Stato) -> str:
        ultimo = stato["messages"][-1]
        if not getattr(ultimo, "tool_calls", None):
            return "controllo_finale"
        return "strumenti" if stato["passi"] < config.max_passi else "limite"

    async def nodo_strumenti(stato: Stato) -> dict:
        usati = list(stato["strumenti_usati"])
        passaggi = dict(stato["passaggi"])
        ricerche = stato["ricerche"]
        risultati = []
        for richiesta in stato["messages"][-1].tool_calls:
            nome, argomenti, call_id = richiesta["name"], richiesta["args"], richiesta["id"]
            inizio = time.perf_counter()
            strumento = per_nome.get(nome)
            if strumento is None:
                dati = {"esito": "errore", "messaggio": (
                    f"Strumento '{nome}' inesistente. Disponibili: {', '.join(per_nome) or 'nessuno'}."
                )}
            else:
                try:
                    dati = _come_dati(await strumento.ainvoke(argomenti))
                except ToolException as errore:  # errore dello strumento (es. argomenti non validi)
                    dati = {"esito": "errore", "messaggio": f"Errore dello strumento: {errore}"}
                except Exception as errore:  # collegamento perso o guasto imprevisto
                    log.warning("strumento=%s call_id=%s eccezione=%s: %s",
                                nome, call_id, type(errore).__name__, errore)
                    dati = {"esito": "errore", "messaggio": (
                        "Lo strumento non è raggiungibile o non ha risposto correttamente."
                    )}
            if nome == config.nome_strumento_ricerca:
                ricerche += 1
                for passaggio in dati.get("passaggi") or []:
                    if isinstance(passaggio, dict) and "id" in passaggio:
                        passaggi[str(passaggio["id"])] = passaggio
            durata_ms = round((time.perf_counter() - inizio) * 1000)
            esito = dati.get("esito", "ok")
            usati.append({"nome": nome, "argomenti": argomenti, "esito": esito, "durata_ms": durata_ms})
            log.info("strumento=%s call_id=%s argomenti=%s esito=%s durata_ms=%d",
                     nome, call_id, json.dumps(argomenti, ensure_ascii=False), esito, durata_ms)
            risultati.append(ToolMessage(
                content=json.dumps(dati, ensure_ascii=False), tool_call_id=call_id, name=nome,
            ))
        return {
            "messages": risultati, "passi": stato["passi"] + 1, "strumenti_usati": usati,
            "passaggi": passaggi, "ricerche": ricerche,
        }

    async def limite(stato: Stato) -> dict:
        log.warning("limite di passi raggiunto: passi=%d max=%d", stato["passi"], config.max_passi)
        return {"messages": [AIMessage(RISPOSTA_LIMITE)], "limite_raggiunto": True}

    async def controllo_finale(stato: Stato) -> dict:
        testo = _testo(stato["messages"][-1].content)
        esito = citazioni.controlla(testo, stato["passaggi"])
        log.info("citazioni verificate=%d sconosciute=%s ricerche=%d",
                 len(esito["verificate"]), esito["sconosciute"], stato["ricerche"])
        # valori (D23): riferimenti = tutti i messaggi tranne la risposta da controllare
        riferimenti = [_testo(m.content) for m in stato["messages"][:-1]]
        controllo_valori = valori.controlla(esito["risposta"], riferimenti)
        log.info("valori verificati=%d sconosciuti=%s", controllo_valori["verificati"],
                 json.dumps(controllo_valori["sconosciuti"], ensure_ascii=False))
        return {"risposta": controllo_valori["risposta"], "fonti": esito["fonti"]}

    grafo = StateGraph(Stato)
    grafo.add_node("router", router)
    grafo.add_node("rifiuto", rifiuto)
    grafo.add_node("modello", nodo_modello)
    grafo.add_node("strumenti", nodo_strumenti)
    grafo.add_node("limite", limite)
    grafo.add_node("controllo_finale", controllo_finale)

    grafo.add_edge(START, "router")
    grafo.add_conditional_edges("router", dopo_router, ["rifiuto", "modello"])
    grafo.add_edge("rifiuto", END)
    grafo.add_conditional_edges("modello", dopo_modello, ["strumenti", "limite", "controllo_finale"])
    grafo.add_edge("strumenti", "modello")
    grafo.add_edge("limite", "controllo_finale")
    grafo.add_edge("controllo_finale", END)
    return grafo.compile()
