"""Backend dell'Applicazione (Lez. 6 step 7): unico punto di contatto del frontend.

Avvio, dalla cartella app/backend/ (crea_app è una factory: legge la configurazione all'avvio):

    uvicorn api:crea_app --factory --port 8080

Tutto sincrono (design D3): FastAPI esegue ogni endpoint `def` in un thread, quindi un turno
lungo dell'agente occupa un solo thread e le altre richieste restano servite.
"""

import logging
import sys
import time

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse

import configurazione
from agente import ClienteAgente, cronologia_da
from db import Archivio, DatabaseNonRaggiungibile
from schemi import (Conversazione, ConversazioneConMessaggi, Dettaglio, EsitoInvio, NuovoMessaggio,
                    NuovoTitolo, RiepilogoConversazione)

log = logging.getLogger("backend.api")

NON_TROVATA = "Conversazione non trovata."
DATABASE_SPENTO = "Il database non è raggiungibile: riprovare tra poco."

ERRORE_404 = {404: {"model": Dettaglio, "description": NON_TROVATA}}
ERRORE_503 = {503: {"model": Dettaglio, "description": DATABASE_SPENTO}}


def configura_log() -> None:
    """Log su stderr, una riga per evento. Non fa nulla se il log è già configurato (es. test)."""
    logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)


def crea_app(*, archivio=None, agente=None) -> FastAPI:
    """Costruisce l'applicazione. Nei test archivio e agente si sostituiscono con i finti."""
    configura_log()
    if archivio is None or agente is None:
        config = configurazione.carica()  # ConfigurazioneMancante se manca DATABASE_URL
        archivio = archivio or Archivio(config.database_url)
        agente = agente or ClienteAgente(config.agente_url, config.agente_timeout)

    schema = {"pronto": False}

    def prepara_schema() -> None:
        """Crea le tabelle se mancano. Se il DB è spento all'avvio, riprova alla richiesta successiva."""
        if not schema["pronto"]:
            archivio.crea_schema()
            schema["pronto"] = True

    try:
        prepara_schema()
    except DatabaseNonRaggiungibile as errore:
        log.warning("database non raggiungibile all'avvio, nuovo tentativo alla prima richiesta: %s", errore)

    app = FastAPI(
        title="Backend Traccia C",
        description="Conversazioni dell'assistente per la spesa e l'alimentazione. "
                    "Un invio può durare alcuni minuti: è il tempo di un turno dell'agente.",
        version="1.0",
    )

    @app.exception_handler(DatabaseNonRaggiungibile)
    def database_spento(request, errore: DatabaseNonRaggiungibile):
        log.error("database non raggiungibile: %s", errore)  # dettagli solo nel log
        return JSONResponse({"detail": DATABASE_SPENTO}, status_code=503)

    @app.post("/conversazioni", status_code=201, response_model=Conversazione, responses=ERRORE_503,
              summary="Crea una conversazione vuota")
    def crea_conversazione():
        prepara_schema()
        return archivio.crea_conversazione()

    @app.get("/conversazioni", response_model=list[RiepilogoConversazione], responses=ERRORE_503,
             summary="Elenca le conversazioni, dalla più recente")
    def elenca_conversazioni():
        prepara_schema()
        return archivio.elenca_conversazioni()

    @app.get("/conversazioni/{conversazione_id}", response_model=ConversazioneConMessaggi,
             responses={**ERRORE_404, **ERRORE_503}, summary="Legge una conversazione con i messaggi")
    def leggi_conversazione(conversazione_id: int):
        prepara_schema()
        conversazione = archivio.leggi_conversazione(conversazione_id)
        if conversazione is None:
            raise HTTPException(404, NON_TROVATA)
        return conversazione

    @app.patch("/conversazioni/{conversazione_id}", response_model=Conversazione,
               responses={**ERRORE_404, **ERRORE_503}, summary="Rinomina una conversazione")
    def rinomina_conversazione(conversazione_id: int, richiesta: NuovoTitolo):
        """Cambia il titolo; l'ordine dell'elenco non cambia. Dopo una ridenominazione il primo
        messaggio non sovrascrive più il titolo."""
        prepara_schema()
        conversazione = archivio.rinomina_conversazione(conversazione_id, richiesta.titolo)
        if conversazione is None:
            raise HTTPException(404, NON_TROVATA)
        return conversazione

    @app.delete("/conversazioni/{conversazione_id}", status_code=204,
                responses={**ERRORE_404, **ERRORE_503}, summary="Elimina una conversazione e i suoi messaggi")
    def elimina_conversazione(conversazione_id: int):
        prepara_schema()
        if not archivio.elimina_conversazione(conversazione_id):
            raise HTTPException(404, NON_TROVATA)
        return Response(status_code=204)

    @app.post("/conversazioni/{conversazione_id}/messaggi", status_code=201, response_model=EsitoInvio,
              responses={**ERRORE_404, **ERRORE_503}, summary="Invia una domanda all'agente")
    def invia_messaggio(conversazione_id: int, richiesta: NuovoMessaggio):
        """Salva la domanda, chiama l'agente con la cronologia della sola conversazione, salva e
        restituisce la risposta. Se l'agente fallisce, la risposta è un messaggio `errore`
        (sempre HTTP 201). Può durare fino a circa 10 minuti."""
        inizio = time.perf_counter()
        prepara_schema()
        # 1. transazione breve: salva la domanda (e il titolo, se è la prima)
        domanda = archivio.aggiungi_domanda(conversazione_id, richiesta.contenuto)
        if domanda is None:
            raise HTTPException(404, NON_TROVATA)
        # 2. cronologia e chiamata all'agente, senza connessioni al DB aperte
        conversazione = archivio.leggi_conversazione(conversazione_id)
        if conversazione is None:
            raise HTTPException(404, NON_TROVATA)
        esito = agente.invia(cronologia_da(conversazione["messaggi"]))
        # 3. transazione breve: salva la risposta o l'errore
        risposta = archivio.aggiungi_risposta(conversazione_id, **esito)
        durata_ms = round((time.perf_counter() - inizio) * 1000)
        log.info("invio conversazione=%d esito=%s durata_ms=%d",
                 conversazione_id, esito["codice_errore"] or "ok", durata_ms)
        if risposta is None:  # conversazione eliminata durante l'attesa
            raise HTTPException(404, NON_TROVATA)
        return {"domanda": domanda, "risposta": risposta}

    return app
