"""Finti per testare l'API senza PostgreSQL e senza agente (design D8).

- ArchivioFinto ha gli stessi metodi e lo stesso comportamento di db.Archivio, sopra liste
  Python (verificato in test_db.py, che gira su entrambi). Con `spento = True` ogni metodo
  solleva DatabaseNonRaggiungibile, come il vero archivio quando PostgreSQL non risponde.
- AgenteFinto è il gestore di un httpx.MockTransport: registra le richieste a POST /chat e
  restituisce la risposta programmata (corpo, testo illeggibile oppure un'eccezione di rete).
"""

import copy
from datetime import datetime, timedelta, timezone

import httpx

from agente import ClienteAgente
from db import TITOLO_INIZIALE, DatabaseNonRaggiungibile, titolo_da


class ArchivioFinto:
    def __init__(self):
        self.conversazioni: list[dict] = []
        self.messaggi: list[dict] = []  # ogni messaggio ha anche "conversazione_id"
        self.spento = False
        self.schema_creato = False
        self._ultimo_id = 0
        self._ora = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)

    # --- supporto -------------------------------------------------------------------------
    def _controlla(self):
        if self.spento:
            raise DatabaseNonRaggiungibile("database finto spento")

    def _nuovo_id(self) -> int:
        self._ultimo_id += 1
        return self._ultimo_id

    def _adesso(self) -> datetime:
        """Orologio che avanza di un secondo a ogni transazione: niente pareggi negli ordinamenti."""
        self._ora += timedelta(seconds=1)
        return self._ora

    def _trova(self, conversazione_id: int) -> dict | None:
        return next((c for c in self.conversazioni if c["id"] == conversazione_id), None)

    def _messaggio(self, conversazione_id, ruolo, contenuto, fonti, strumenti, allegato, codice_errore, ora):
        messaggio = {"id": self._nuovo_id(), "conversazione_id": conversazione_id, "ruolo": ruolo,
                     "contenuto": contenuto, "fonti": copy.deepcopy(fonti or []),
                     "strumenti": copy.deepcopy(strumenti or []), "allegato": copy.deepcopy(allegato),
                     "codice_errore": codice_errore,
                     "creato_il": ora}
        self.messaggi.append(messaggio)
        return _senza_conversazione(messaggio)

    # --- stessi metodi di db.Archivio -----------------------------------------------------
    def crea_schema(self) -> None:
        self._controlla()
        self.schema_creato = True

    def crea_conversazione(self) -> dict:
        self._controlla()
        ora = self._adesso()
        conversazione = {"id": self._nuovo_id(), "titolo": TITOLO_INIZIALE,
                         "creata_il": ora, "aggiornata_il": ora}
        self.conversazioni.append(conversazione)
        return dict(conversazione)

    def elenca_conversazioni(self) -> list[dict]:
        self._controlla()
        ordinate = sorted(self.conversazioni, key=lambda c: (c["aggiornata_il"], c["id"]), reverse=True)
        return [{"id": c["id"], "titolo": c["titolo"], "aggiornata_il": c["aggiornata_il"]} for c in ordinate]

    def leggi_conversazione(self, conversazione_id: int) -> dict | None:
        self._controlla()
        conversazione = self._trova(conversazione_id)
        if conversazione is None:
            return None
        messaggi = [_senza_conversazione(m) for m in self.messaggi if m["conversazione_id"] == conversazione_id]
        return {**conversazione, "messaggi": messaggi}

    def elimina_conversazione(self, conversazione_id: int) -> bool:
        self._controlla()
        conversazione = self._trova(conversazione_id)
        if conversazione is None:
            return False
        self.conversazioni.remove(conversazione)
        self.messaggi = [m for m in self.messaggi if m["conversazione_id"] != conversazione_id]
        return True

    def rinomina_conversazione(self, conversazione_id: int, titolo: str) -> dict | None:
        self._controlla()
        conversazione = self._trova(conversazione_id)
        if conversazione is None:
            return None
        conversazione["titolo"] = titolo_da(titolo)
        return dict(conversazione)

    def aggiungi_domanda(self, conversazione_id: int, contenuto: str) -> dict | None:
        self._controlla()
        conversazione = self._trova(conversazione_id)
        if conversazione is None:
            return None
        prima = not any(m["conversazione_id"] == conversazione_id and m["ruolo"] == "utente"
                        for m in self.messaggi)
        ora = self._adesso()
        messaggio = self._messaggio(conversazione_id, "utente", contenuto, None, None, None, None, ora)
        if prima and conversazione["titolo"] == TITOLO_INIZIALE:
            conversazione["titolo"] = titolo_da(contenuto)
        conversazione["aggiornata_il"] = ora
        return messaggio

    def aggiungi_risposta(self, conversazione_id: int, ruolo: str, contenuto: str,
                          fonti: list | None = None, strumenti: list | None = None,
                          allegato: dict | None = None, codice_errore: str | None = None) -> dict | None:
        self._controlla()
        conversazione = self._trova(conversazione_id)
        if conversazione is None:
            return None
        ora = self._adesso()
        messaggio = self._messaggio(conversazione_id, ruolo, contenuto, fonti, strumenti, allegato,
                                    codice_errore, ora)
        conversazione["aggiornata_il"] = ora
        return messaggio


def _senza_conversazione(messaggio: dict) -> dict:
    copia = copy.deepcopy(messaggio)
    copia.pop("conversazione_id")
    return copia


class AgenteFinto:
    """Gestore per MockTransport: registra le richieste e restituisce la risposta programmata."""

    def __init__(self, stato=200, corpo=None, testo=None, eccezione=None):
        self.stato, self.corpo, self.testo, self.eccezione = stato, corpo, testo, eccezione
        self.richieste: list[httpx.Request] = []

    def __call__(self, richiesta: httpx.Request) -> httpx.Response:
        self.richieste.append(richiesta)
        if self.eccezione is not None:
            raise self.eccezione(f"simulato: {self.eccezione.__name__}", request=richiesta)
        if self.testo is not None:
            return httpx.Response(self.stato, text=self.testo)
        return httpx.Response(self.stato, json=self.corpo)

    def cliente(self, timeout=620) -> ClienteAgente:
        return ClienteAgente("http://agente:8000", timeout, transport=httpx.MockTransport(self))
