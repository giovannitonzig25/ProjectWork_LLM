"""Servizio HTTP dell'agente (Lez. 6 step 6): POST /chat e GET /health.

Avvio locale, dalla cartella agente/:   uvicorn api.app:app --port 8001
Nel container lo avvia api.avvio sulla porta 8000 (rete interna di compose).

Il servizio è sottile: la logica del turno è in grafo.turno.esegui_turno. Qui ci sono solo
trasporto, codici HTTP, sessioni MCP condivise e stato. Formati: contratto 2.
"""

import logging
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api import stato
from api.schemi import RichiestaChat, RispostaChat, StatoServizio
from api.sessioni import GestoreSessioni
from grafo import configurazione
from grafo.strumenti_mcp import StrumentiNonDisponibili
from grafo.turno import converti_cronologia, esegui_turno, risultato_errore

log = logging.getLogger("agente.api")

# codice di errore del contratto 2 -> stato HTTP (design api-agente, D5)
STATO_HTTP = {
    "richiesta_non_valida": 422,
    "modello_non_raggiungibile": 503,
    "strumenti_non_disponibili": 503,
    "tempo_scaduto": 504,
    "errore_interno": 500,
}

RISPOSTE_ERRORE = {stato_http: {"model": RispostaChat, "description": "Errore nel formato del contratto 2"}
                   for stato_http in sorted(set(STATO_HTTP.values()))}


def configura_log() -> None:
    """Log su stderr, una riga per evento. Non fa nulla se il log è già configurato (es. test)."""
    logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for rumoroso in ("httpx", "mcp", "openai"):
        logging.getLogger(rumoroso).setLevel(logging.WARNING)


def stato_http(risultato: dict) -> int:
    errore = risultato.get("errore")
    return 200 if errore is None else STATO_HTTP.get(errore["codice"], 500)


def crea_app(*, esegui=esegui_turno, gestore: GestoreSessioni | None = None,
             controlla_modello=stato.controlla_modello, controlla_catalogo=stato.controlla_catalogo,
             carica_config=lambda: configurazione.carica(richiedi_modello=False)) -> FastAPI:
    """Costruisce l'applicazione. Le dipendenze si possono sostituire nei test."""
    gestore = gestore or GestoreSessioni()

    @asynccontextmanager
    async def ciclo_di_vita(app: FastAPI):
        configura_log()
        await gestore.apri()  # se fallisce il servizio parte comunque e riprova alla richiesta
        yield
        await gestore.chiudi()

    app = FastAPI(
        title="Agente Traccia C",
        description="Assistente per la spesa e l'alimentazione. Formati: contratto 2 in docs/contratti.md.",
        version="1.0",
        lifespan=ciclo_di_vita,
    )

    @app.exception_handler(RequestValidationError)
    async def richiesta_malformata(request, errore: RequestValidationError):
        # nel log solo la posizione dei campi errati, non il contenuto dei messaggi
        log.info("chat richiesta malformata campi=%s", [e.get("loc") for e in errore.errors()])
        return JSONResponse(risultato_errore("richiesta_non_valida"), status_code=422)

    @app.post("/chat", response_model=RispostaChat, responses=RISPOSTE_ERRORE,
              summary="Esegue un turno di conversazione")
    async def chat(richiesta: RichiestaChat):
        """Riceve la cronologia della conversazione e restituisce risposta, fonti, strumenti ed
        errore. Un turno può durare alcuni minuti (limite: TURNO_TIMEOUT)."""
        inizio = time.perf_counter()
        cronologia = [m.model_dump() for m in richiesta.messaggi]
        try:
            if converti_cronologia(cronologia) is None:  # prima di aprire sessioni o chiamare il modello
                risultato = risultato_errore("richiesta_non_valida")
            else:
                strumenti = await gestore.strumenti_pronti()
                risultato = await esegui(cronologia, strumenti=strumenti)
        except StrumentiNonDisponibili as errore:
            log.error("strumenti non disponibili: %s", errore)
            risultato = risultato_errore("strumenti_non_disponibili")
        except Exception:
            log.exception("errore imprevisto in /chat")  # traceback solo nel log
            risultato = risultato_errore("errore_interno")
        codice = stato_http(risultato)
        esito = risultato["errore"]["codice"] if risultato["errore"] else "ok"
        log.info("chat messaggi=%d esito=%s http=%d durata_ms=%d", len(cronologia), esito, codice,
                 round((time.perf_counter() - inizio) * 1000))
        return JSONResponse(risultato, status_code=codice)

    @app.get("/health", response_model=StatoServizio, summary="Stato di agente, strumenti, modello e catalogo")
    async def health():
        """Sempre HTTP 200: `stato` è `ok` se tutto è disponibile, altrimenti `degradato`.
        Non genera testo con il modello."""
        config = carica_config()
        return stato.componi_stato(gestore.stato(), await controlla_modello(config), controlla_catalogo())

    return app


app = crea_app()
