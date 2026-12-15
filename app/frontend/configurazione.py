"""Configurazione del frontend letta da variabili d'ambiente (nessun valore nel codice)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Configurazione:
    backend_url: str        # indirizzo del backend, senza barra finale
    backend_timeout: float  # secondi di attesa; più dei 620 s che il backend aspetta l'agente


def carica() -> Configurazione:
    return Configurazione(
        backend_url=os.environ.get("BACKEND_URL", "http://backend:8000").strip().rstrip("/"),
        backend_timeout=float(os.environ.get("BACKEND_TIMEOUT", "640")),
    )
