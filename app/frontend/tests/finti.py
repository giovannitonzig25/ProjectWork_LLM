"""Backend finto per testare la pagina con AppTest, senza backend e senza rete (design D7).

BackendFinto ha gli stessi metodi pubblici di backend.ClienteBackend e lavora su liste Python.
- `spento = True`: ogni chiamata solleva ErroreBackend come un backend non raggiungibile;
- `errore_invio = (stato, messaggio)`: `invia` solleva ErroreBackend con quel codice e messaggio;
- `risposta = {...}`: il messaggio che l'"agente" restituisce a ogni invio;
- `al_invio(conversazione_id, testo)`: funzione chiamata durante `invia`, prima di rispondere.
"""

import copy

from backend import ErroreBackend

NON_RAGGIUNGIBILE = "Il backend non è raggiungibile: verificare che il servizio sia avviato."


class BackendFinto:
    def __init__(self):
        self.conversazioni: list[dict] = []  # ognuna con "messaggi"
        self.spento = False
        self.errore_invio: tuple[int, str] | None = None
        self.risposta = {"ruolo": "assistente", "contenuto": "Risposta di prova.", "fonti": [],
                         "strumenti": [], "allegato": None, "codice_errore": None}
        self.al_invio = None
        self.chiamate: list[tuple] = []
        self._ultimo_id = 0
        self._minuto = 0

    # --- supporto -------------------------------------------------------------------------
    def _controlla(self, *chiamata):
        self.chiamate.append(chiamata)
        if self.spento:
            raise ErroreBackend(NON_RAGGIUNGIBILE)

    def _nuovo_id(self) -> int:
        self._ultimo_id += 1
        return self._ultimo_id

    def _adesso(self) -> str:
        self._minuto += 1
        return f"2026-12-05T10:{self._minuto:02d}:00Z"

    def _trova(self, conversazione_id: int) -> dict:
        for c in self.conversazioni:
            if c["id"] == conversazione_id:
                return c
        raise ErroreBackend("Conversazione non trovata.", 404)

    def _messaggio(self, ruolo, contenuto, fonti=None, strumenti=None, codice_errore=None,
                   allegato=None) -> dict:
        return {"id": self._nuovo_id(), "ruolo": ruolo, "contenuto": contenuto,
                "fonti": fonti or [], "strumenti": strumenti or [], "allegato": allegato,
                "codice_errore": codice_errore, "creato_il": self._adesso()}

    def aggiungi(self, titolo: str, messaggi: list[dict] | None = None) -> int:
        """Prepara una conversazione per un test; i messaggi sono dict con almeno ruolo e contenuto."""
        ora = self._adesso()
        conversazione = {"id": self._nuovo_id(), "titolo": titolo, "creata_il": ora, "aggiornata_il": ora,
                         "messaggi": [self._messaggio(m["ruolo"], m["contenuto"], m.get("fonti"),
                                                      m.get("strumenti"), m.get("codice_errore"),
                                                      m.get("allegato"))
                                      for m in (messaggi or [])]}
        self.conversazioni.append(conversazione)
        return conversazione["id"]

    # --- stessi metodi di backend.ClienteBackend ------------------------------------------
    def elenca(self) -> list[dict]:
        self._controlla("elenca")
        ordinate = sorted(self.conversazioni, key=lambda c: (c["aggiornata_il"], c["id"]), reverse=True)
        return [{"id": c["id"], "titolo": c["titolo"], "aggiornata_il": c["aggiornata_il"]} for c in ordinate]

    def leggi(self, conversazione_id: int) -> dict:
        self._controlla("leggi", conversazione_id)
        return copy.deepcopy(self._trova(conversazione_id))

    def crea(self) -> dict:
        self._controlla("crea")
        conversazione_id = self.aggiungi("Nuova conversazione")
        return {k: v for k, v in self._trova(conversazione_id).items() if k != "messaggi"}

    def elimina(self, conversazione_id: int) -> None:
        self._controlla("elimina", conversazione_id)
        self.conversazioni.remove(self._trova(conversazione_id))

    def rinomina(self, conversazione_id: int, titolo: str) -> dict:
        self._controlla("rinomina", conversazione_id, titolo)
        conversazione = self._trova(conversazione_id)
        conversazione["titolo"] = " ".join(titolo.split())[:50]
        return {k: v for k, v in conversazione.items() if k != "messaggi"}

    def invia(self, conversazione_id: int, testo: str) -> dict:
        self._controlla("invia", conversazione_id, testo)
        conversazione = self._trova(conversazione_id)
        if self.al_invio is not None:
            self.al_invio(conversazione_id, testo)
        if self.errore_invio is not None:
            stato, messaggio = self.errore_invio
            raise ErroreBackend(messaggio, stato)
        domanda = self._messaggio("utente", testo)
        if not any(m["ruolo"] == "utente" for m in conversazione["messaggi"]):
            conversazione["titolo"] = testo[:50]
        risposta = self._messaggio(**{k: v for k, v in self.risposta.items()})
        conversazione["messaggi"] += [domanda, risposta]
        conversazione["aggiornata_il"] = risposta["creato_il"]
        return {"domanda": domanda, "risposta": risposta}
