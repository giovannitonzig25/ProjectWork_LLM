"""Grafo dell'agente, forma B (design D2, D3, D4, D5, D11) con il ramo della scheda (D25).

START ─seguito della richiesta dei dati della scheda→ estrai_profilo
  └→ router ─fuori_ambito→ rifiuto → END
       ├─in_ambito→ modello ─strumenti, passi < max→ strumenti → modello
       │               ├─strumenti, passi ≥ max→ limite → controllo_finale → END
       │               └─nessuno strumento→ controllo_finale → END
       └─scheda→ estrai_profilo ─dati mancanti / rinvio→ risposta_fissa → END
                      └→ componi_scheda ─escluso / non disponibile→ risposta_fissa → END
                              └→ redigi → controllo_finale → allega_pdf → END

Nel ramo scheda gli strumenti li chiama il codice in ordine fisso (grafo/scheda.py); il
modello estrae solo il profilo e scrive l'introduzione dal riepilogo del piano, mentre il
piano a scelta libera (pasti, alternative, settimana tipo, consigli) lo scrive il codice (D27).
Dopo il controllo finale, solo nel ramo scheda, allega_pdf crea il PDF dello stesso piano.
Modello e strumenti si passano a crea_grafo: nei test sono oggetti finti.
"""

import base64
import json
import logging
import time
from datetime import date
from typing import Annotated, Literal, TypedDict

import openai
from langchain_core.messages import (
    AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage,
)
from langchain_core.tools import ToolException
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

from grafo import citazioni, piano_pdf, scheda, valori
from grafo.configurazione import Configurazione
from grafo.prompt import (
    AVVERTENZA_SCHEDA, RINVIO_MEDICO, RISPOSTA_LIMITE, RISPOSTA_RIFIUTO, RISPOSTA_RINVIO_SCHEDA,
    RISPOSTA_SCHEDA_NON_DISPONIBILE, SYSTEM_PROMPT_AGENTE, SYSTEM_PROMPT_PROFILO,
    SYSTEM_PROMPT_ROUTER, SYSTEM_PROMPT_SCHEDA,
)

log = logging.getLogger("agente")

MESSAGGI_PER_ROUTER = 4


class EsitoRouter(BaseModel):
    """Output strutturato del router (Lez. 6 p.4)."""

    categoria: Literal["in_ambito", "fuori_ambito", "scheda"] = Field(
        description="in_ambito se la richiesta rientra nell'ambito dell'assistente, scheda se "
                    "chiede una scheda o un piano alimentare personale"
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
    # ramo scheda (D25)
    profilo: dict
    esito_profilo: dict
    testo_fisso: str
    bozza: dict
    introduzione: str   # testo del modello, senza titolo: serve anche al PDF (D27)
    note: str           # note dei controlli finali aggiunte in fondo: vanno anche nel PDF
    allegato: dict | None  # PDF del piano {nome, tipo, contenuto_base64} (contratto 2)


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


def passaggi_citabili(dati: dict) -> dict[str, dict]:
    """Passaggi di un risultato di cerca_linee_guida indicizzati per id (citazioni, D14)."""
    return {str(p["id"]): p for p in dati.get("passaggi") or []
            if isinstance(p, dict) and "id" in p}


async def esegui_strumento(per_nome: dict, nome: str, argomenti: dict,
                           call_id: str) -> tuple[dict, dict]:
    """Esegue una chiamata a uno strumento: risultato come dict e voce del registro
    (nome, argomenti, esito, durata_ms), con una riga di log. Gli errori diventano un esito
    `errore` leggibile, mai un'eccezione. Usata dal ciclo e dal ramo della scheda."""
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
    durata_ms = round((time.perf_counter() - inizio) * 1000)
    esito = dati.get("esito", "ok")
    log.info("strumento=%s call_id=%s argomenti=%s esito=%s durata_ms=%d",
             nome, call_id, json.dumps(argomenti, ensure_ascii=False), esito, durata_ms)
    return dati, {"nome": nome, "argomenti": argomenti, "esito": esito, "durata_ms": durata_ms}


def crea_grafo(modello, strumenti: list, config: Configurazione, modello_router=None):
    """Compila il grafo. `modello_router` permette parametri diversi per il router."""
    tutti = {s.name: s for s in strumenti}  # il ramo scheda li usa tutti, per nome
    # il ciclo dell'assistente non riceve gli strumenti della scheda (STRUMENTI_SCHEDA)
    strumenti_ciclo = [s for s in strumenti if s.name not in config.strumenti_scheda]
    per_nome = {s.name: s for s in strumenti_ciclo}
    modello_con_strumenti = modello.bind_tools(strumenti_ciclo) if strumenti_ciclo else modello
    router_strutturato = (modello_router or modello).with_structured_output(EsitoRouter)
    profilo_strutturato = (modello_router or modello).with_structured_output(scheda.ProfiloUtente)
    system_router = SYSTEM_PROMPT_ROUTER.format(ambito=config.testo_ambito())

    def _conversazione(stato: Stato) -> list:
        return [m for m in stato["messages"] if isinstance(m, (HumanMessage, AIMessage))]

    def ingresso(stato: Stato) -> str:
        """Seguito deterministico: se l'assistente aveva chiesto i dati della scheda, il turno
        torna nel ramo scheda senza chiamare il router (spec router-ambito)."""
        conversazione = _conversazione(stato)
        precedente = conversazione[-2] if len(conversazione) >= 2 else None
        if isinstance(precedente, AIMessage) and \
                _testo(precedente.content).startswith(scheda.RICHIESTA_DATI_PREFISSO):
            log.info("router categoria=scheda motivo=%s prossimo=estrai_profilo",
                     json.dumps("seguito della richiesta dei dati per la scheda", ensure_ascii=False))
            return "estrai_profilo"
        return "router"

    async def router(stato: Stato) -> dict:
        recenti = _conversazione(stato)[-MESSAGGI_PER_ROUTER:]
        try:
            esito = await router_strutturato.ainvoke([SystemMessage(system_router), *recenti])
            categoria, motivo = esito.categoria, esito.motivo
        except openai.APIConnectionError:
            raise  # modello non raggiungibile: lo gestisce esegui_turno
        except Exception as errore:  # output non conforme allo schema o richiesta rifiutata
            log.warning("router: output non valido (%s: %s), si prosegue come in_ambito",
                        type(errore).__name__, str(errore)[:200])
            categoria, motivo = "in_ambito", "output del router non valido"
        prossimo = {"fuori_ambito": "rifiuto", "scheda": "estrai_profilo"}.get(categoria, "modello")
        log.info("router categoria=%s motivo=%s prossimo=%s", categoria, json.dumps(motivo, ensure_ascii=False), prossimo)
        return {"categoria": categoria, "motivo": motivo}

    def dopo_router(stato: Stato) -> str:
        return {"fuori_ambito": "rifiuto", "scheda": "estrai_profilo"}.get(stato["categoria"],
                                                                          "modello")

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
            dati, registro = await esegui_strumento(per_nome, nome, argomenti, call_id)
            if nome == config.nome_strumento_ricerca:
                ricerche += 1
                passaggi.update(passaggi_citabili(dati))
            usati.append(registro)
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
        risposta = controllo_valori["risposta"]
        aggiornamento = {"fonti": esito["fonti"]}
        if stato.get("bozza") is not None:  # ramo scheda: avvertenza fissa aggiunta dal codice
            # i due controlli aggiungono le loro note in fondo al testo: le stesse vanno nel PDF
            aggiornamento["note"] = risposta[len(testo):]
            risposta += AVVERTENZA_SCHEDA
        return {"risposta": risposta, **aggiornamento}

    def dopo_controllo(stato: Stato) -> Literal["allega_pdf", "__end__"]:
        return "allega_pdf" if stato.get("bozza") is not None else END

    async def allega_pdf(stato: Stato) -> dict:
        """PDF dello stesso piano della chat (D27). Se non riesce, il piano resta in chat e
        l'allegato è nullo: il turno non fallisce per il PDF."""
        inizio = time.perf_counter()
        try:
            contenuto = piano_pdf.crea_pdf(stato["bozza"], stato.get("introduzione", ""),
                                           date.today(), note=stato.get("note", ""))
        except Exception as errore:
            log.warning("pdf non creato (%s: %s): il piano resta solo in chat",
                        type(errore).__name__, str(errore)[:200])
            return {"allegato": None}
        # nel log solo nome e dimensione, mai il contenuto (design 9)
        log.info("pdf creato nome=%s byte=%d durata_ms=%d", piano_pdf.NOME_FILE, len(contenuto),
                 round((time.perf_counter() - inizio) * 1000))
        return {"allegato": {"nome": piano_pdf.NOME_FILE, "tipo": "application/pdf",
                             "contenuto_base64": base64.b64encode(contenuto).decode("ascii")}}

    # --- ramo scheda (D25) ---------------------------------------------------------------

    async def estrai_profilo(stato: Stato) -> dict:
        inizio = time.perf_counter()
        try:
            profilo = await profilo_strutturato.ainvoke(
                [SystemMessage(SYSTEM_PROMPT_PROFILO), *_conversazione(stato)])
            if not isinstance(profilo, scheda.ProfiloUtente):
                profilo = scheda.ProfiloUtente.model_validate(profilo)
        except openai.APIConnectionError:
            raise  # modello non raggiungibile: lo gestisce esegui_turno
        except Exception as errore:  # output non valido: profilo vuoto, si chiedono i dati
            log.warning("scheda: profilo non valido (%s: %s), si chiedono i dati",
                        type(errore).__name__, str(errore)[:200])
            profilo = scheda.ProfiloUtente()
        esito = scheda.controlla_profilo(profilo)
        log.info("scheda profilo=%s esito=%s durata_ms=%d",
                 json.dumps(profilo.model_dump(), ensure_ascii=False), esito["esito"],
                 round((time.perf_counter() - inizio) * 1000))
        if esito["esito"] == "rinvio":
            return {"testo_fisso": RISPOSTA_RINVIO_SCHEDA.format(
                motivo=f"{esito['motivo']} {RINVIO_MEDICO}")}
        if esito["esito"] == "chiedi":
            return {"testo_fisso": esito["testo"]}
        return {"profilo": profilo.model_dump(), "esito_profilo": esito}

    def dopo_testo_fisso(alternativa: str):
        def scegli(stato: Stato) -> str:
            return "risposta_fissa" if stato.get("testo_fisso") else alternativa
        return scegli

    async def risposta_fissa(stato: Stato) -> dict:
        testo = stato["testo_fisso"]
        return {"messages": [AIMessage(testo)], "risposta": testo, "fonti": []}

    async def componi_scheda(stato: Stato) -> dict:
        def non_disponibile(motivo: str, **altro) -> dict:
            log.warning("scheda non disponibile: %s", motivo)
            return {"testo_fisso": RISPOSTA_SCHEDA_NON_DISPONIBILE.format(motivo=motivo), **altro}

        mancanti = sorted(config.strumenti_scheda - set(tutti))
        if mancanti:
            return non_disponibile(f"strumenti non configurati: {', '.join(mancanti)}")
        try:
            parametri = json.loads(config.ripartizione_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return non_disponibile("parametri della scheda illeggibili")
        if errore := scheda.errore_configurazione(parametri):
            return non_disponibile(errore)

        usati = list(stato["strumenti_usati"])
        conteggio = {"chiamate": 0, "ricerche": stato["ricerche"]}
        passaggi = dict(stato["passaggi"])

        async def chiama(nome: str, argomenti: dict) -> dict:
            if conteggio["chiamate"] >= config.scheda_max_chiamate:
                log.warning("scheda: raggiunto SCHEDA_MAX_CHIAMATE=%d", config.scheda_max_chiamate)
                raise scheda.LimiteChiamate()
            conteggio["chiamate"] += 1
            dati, registro = await esegui_strumento(tutti, nome, argomenti,
                                                    f"scheda_{conteggio['chiamate']}")
            usati.append(registro)
            if nome == config.nome_strumento_ricerca:
                conteggio["ricerche"] += 1
                passaggi.update(passaggi_citabili(dati))
            return dati

        ricerca = config.nome_strumento_ricerca if config.nome_strumento_ricerca in tutti else None
        risultato = await scheda.componi(scheda.ProfiloUtente(**stato["profilo"]),
                                         stato["esito_profilo"], parametri, chiama, ricerca)
        registro = {"strumenti_usati": usati, "passaggi": passaggi,
                    "ricerche": conteggio["ricerche"]}
        if risultato["esito"] == "escluso":
            return {"testo_fisso": RISPOSTA_RINVIO_SCHEDA.format(motivo=risultato["motivo"]),
                    **registro}
        if risultato["esito"] != "ok":
            return non_disponibile(risultato["motivo"], **registro)
        bozza = risultato["bozza"]
        log.info("scheda composta pasti=%d chiamate=%d incompleta=%s",
                 len(bozza["piano"]["pasti"]), conteggio["chiamate"], bozza["incompleta"])
        # la bozza resta nello stato come riferimento per il controllo dei valori (D23)
        messaggio = ToolMessage(content=scheda.bozza_json(bozza), tool_call_id="bozza_scheda",
                                name="bozza_scheda")
        return {"messages": [messaggio], "bozza": bozza, **registro}

    async def redigi(stato: Stato) -> dict:
        """Il modello scrive l'introduzione dal riepilogo; titolo, pasti, settimana tipo e
        consigli li scrive il codice (D26, D27): gli alimenti non entrano nel contesto del
        modello."""
        inizio = time.perf_counter()
        riepilogo = json.dumps(scheda.riepilogo(stato["bozza"]), ensure_ascii=False)
        risposta = await modello.ainvoke([SystemMessage(SYSTEM_PROMPT_SCHEDA),
                                          HumanMessage(riepilogo)])
        log.info("scheda redatta durata_ms=%d", round((time.perf_counter() - inizio) * 1000))
        introduzione = scheda.introduzione_pulita(_testo(risposta.content))
        testo = "\n\n".join([scheda.TITOLO_PIANO, introduzione,
                              scheda.markdown_piano(stato["bozza"])])
        return {"messages": [AIMessage(testo)], "introduzione": introduzione}

    grafo = StateGraph(Stato)
    grafo.add_node("router", router)
    grafo.add_node("rifiuto", rifiuto)
    grafo.add_node("modello", nodo_modello)
    grafo.add_node("strumenti", nodo_strumenti)
    grafo.add_node("limite", limite)
    grafo.add_node("controllo_finale", controllo_finale)
    grafo.add_node("estrai_profilo", estrai_profilo)
    grafo.add_node("risposta_fissa", risposta_fissa)
    grafo.add_node("componi_scheda", componi_scheda)
    grafo.add_node("redigi", redigi)
    grafo.add_node("allega_pdf", allega_pdf)

    grafo.add_conditional_edges(START, ingresso, ["router", "estrai_profilo"])
    grafo.add_conditional_edges("router", dopo_router, ["rifiuto", "modello", "estrai_profilo"])
    grafo.add_conditional_edges("estrai_profilo", dopo_testo_fisso("componi_scheda"),
                                ["risposta_fissa", "componi_scheda"])
    grafo.add_conditional_edges("componi_scheda", dopo_testo_fisso("redigi"),
                                ["risposta_fissa", "redigi"])
    grafo.add_edge("risposta_fissa", END)
    grafo.add_edge("redigi", "controllo_finale")
    grafo.add_edge("rifiuto", END)
    grafo.add_conditional_edges("modello", dopo_modello, ["strumenti", "limite", "controllo_finale"])
    grafo.add_edge("strumenti", "modello")
    grafo.add_edge("limite", "controllo_finale")
    grafo.add_conditional_edges("controllo_finale", dopo_controllo, ["allega_pdf", END])
    grafo.add_edge("allega_pdf", END)
    return grafo.compile()
