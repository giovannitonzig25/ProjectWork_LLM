"""Punto d'ingresso del container dell'agente (design api-agente, D9; decisione D18).

    python -m api.avvio

1. Lancia lo script di acquisizione del catalogo. Lo script non fa richieste se il catalogo
   (sul volume Docker) è già completo; altrimenti lo crea o lo completa, rispettando i limiti
   di Open Food Facts.
2. Se l'acquisizione fallisce (rete assente, OFF_USER_AGENT mancante, catalogo incompleto),
   scrive un avviso e prosegue: lo stato del catalogo si legge da GET /health.
3. Avvia il servizio HTTP con uvicorn.

È in Python e non in uno script shell: niente problemi di fine riga (CRLF) da Windows.
"""

import logging
import os

import uvicorn

from api.app import configura_log
from catalogo import acquisizione

log = logging.getLogger("agente.avvio")


def prepara_catalogo(acquisisci=acquisizione.main) -> bool:
    """Esegue l'acquisizione senza mai bloccare l'avvio. True se il catalogo è pronto."""
    try:
        codice = acquisisci([])
    except SystemExit as uscita:  # argparse o un errore di configurazione
        codice = uscita.code
    except Exception:
        log.exception("errore imprevisto durante l'acquisizione del catalogo")
        codice = 1
    if codice != 0:
        log.warning("Catalogo non creato o incompleto (codice %s): il servizio parte comunque. "
                    "Lo stato del catalogo è in GET /health; al prossimo avvio lo script riprende.",
                    codice)
        return False
    return True


def main(acquisisci=acquisizione.main, avvia_server=uvicorn.run) -> None:
    configura_log()
    prepara_catalogo(acquisisci)
    avvia_server("api.app:app", host="0.0.0.0", port=int(os.environ.get("AGENTE_PORTA", "8000")))


if __name__ == "__main__":
    main()
