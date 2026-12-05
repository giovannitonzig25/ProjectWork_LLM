"""Configurazione del backend letta da variabili d'ambiente (nessun valore nel codice)."""

import os
from dataclasses import dataclass


class ConfigurazioneMancante(Exception):
    """Manca una variabile obbligatoria: il messaggio la nomina."""


@dataclass(frozen=True)
class Configurazione:
    database_url: str     # es. postgresql://utente:password@postgres:5432/chat
    agente_url: str       # indirizzo del servizio dell'agente, senza barra finale
    agente_timeout: float  # secondi di attesa per POST /chat (contratto 2: almeno 620)


def carica() -> Configurazione:
    """Legge la configurazione. DATABASE_URL è obbligatoria."""
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise ConfigurazioneMancante(
            "Database non configurato: impostare la variabile DATABASE_URL "
            "(es. postgresql://utente:password@localhost:5432/chat)."
        )
    return Configurazione(
        database_url=database_url,
        agente_url=os.environ.get("AGENTE_URL", "http://agente:8000").strip().rstrip("/"),
        agente_timeout=float(os.environ.get("AGENTE_TIMEOUT", "620")),
    )
