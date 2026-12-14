"""Client del servizio dell'agente: POST /chat nel formato del contratto 2 (design D5).

`invia` restituisce sempre un esito pronto da salvare come messaggio, mai un'eccezione:

    {"ruolo": "assistente" | "errore", "contenuto": ..., "fonti": [...], "strumenti": [...],
     "allegato": None | {"nome", "tipo", "contenuto_base64"}, "codice_errore": None | "<codice>"}

Il corpo dell'agente si legge con qualsiasi codice HTTP, perché il contratto 2 garantisce lo
stesso formato anche in caso di errore.
"""

import httpx

RUOLI_PER_AGENTE = ("utente", "assistente")
CAMPI_ALLEGATO = ("nome", "tipo", "contenuto_base64")
CONNESSIONE_TIMEOUT = 10  # secondi per aprire la connessione; il timeout lungo vale per la risposta

MESSAGGI_ERRORE = {
    "agente_non_raggiungibile": (
        "L'agente non è raggiungibile: verificare che il servizio dell'agente sia avviato, "
        "poi riprovare."),
    "tempo_scaduto": "L'agente non ha risposto entro {secondi} secondi. Riprovare più tardi.",
    "risposta_agente_non_valida": (
        "L'agente ha restituito una risposta non valida. Riprovare; se il problema continua, "
        "controllare i log dell'agente."),
}


def cronologia_da(messaggi: list[dict]) -> list[dict]:
    """Messaggi salvati -> cronologia del contratto 2: solo utente e assistente, in ordine.
    I messaggi di errore restano nella chat ma non vanno all'agente; i contenuti sono invariati."""
    return [{"ruolo": m["ruolo"], "contenuto": m["contenuto"]}
            for m in messaggi if m["ruolo"] in RUOLI_PER_AGENTE]


def esito_errore(codice: str, messaggio: str) -> dict:
    return {"ruolo": "errore", "contenuto": messaggio, "fonti": [], "strumenti": [], "allegato": None,
            "codice_errore": codice}


class ClienteAgente:
    def __init__(self, url: str, timeout: float, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.timeout = timeout
        self.transport = transport  # nei test: httpx.MockTransport

    def invia(self, cronologia: list[dict]) -> dict:
        """Esegue un turno dell'agente. Può durare minuti: nessuna connessione al DB è aperta."""
        tempi = httpx.Timeout(self.timeout, connect=CONNESSIONE_TIMEOUT)
        try:
            with httpx.Client(base_url=self.url, timeout=tempi, transport=self.transport) as client:
                risposta = client.post("/chat", json={"messaggi": cronologia})
        except (httpx.ConnectError, httpx.ConnectTimeout):  # servizio spento, nome sconosciuto
            return self._errore("agente_non_raggiungibile")
        except httpx.TimeoutException:  # nessuna risposta entro AGENTE_TIMEOUT
            return self._errore("tempo_scaduto")
        except httpx.HTTPError:  # connessione interrotta a metà
            return self._errore("agente_non_raggiungibile")
        return self._leggi(risposta)

    def _leggi(self, risposta: httpx.Response) -> dict:
        try:
            corpo = risposta.json()
        except ValueError:
            return self._errore("risposta_agente_non_valida")
        if not _nel_formato_del_contratto(corpo):
            return self._errore("risposta_agente_non_valida")
        if corpo["errore"] is not None:
            return esito_errore(corpo["errore"]["codice"], corpo["errore"]["messaggio"])
        return {"ruolo": "assistente", "contenuto": corpo["risposta"], "fonti": corpo["fonti"],
                "strumenti": corpo["strumenti"], "allegato": _allegato_da(corpo.get("allegato")),
                "codice_errore": None}

    def _errore(self, codice: str) -> dict:
        return esito_errore(codice, MESSAGGI_ERRORE[codice].format(secondi=round(self.timeout)))


def _allegato_da(allegato) -> dict | None:
    """Il PDF del piano (contratto 2, dal 12/12), se ha i tre campi testuali; altrimenti None.
    Un allegato assente o malformato non rende la risposta un errore: il piano è già nel testo."""
    if isinstance(allegato, dict) and all(isinstance(allegato.get(c), str) for c in CAMPI_ALLEGATO):
        return {c: allegato[c] for c in CAMPI_ALLEGATO}
    return None


def _nel_formato_del_contratto(corpo) -> bool:
    """Uscita del contratto 2: risposta (testo), fonti e strumenti (liste), errore (null o codice+messaggio)."""
    if not isinstance(corpo, dict):
        return False
    if not (isinstance(corpo.get("risposta"), str) and isinstance(corpo.get("fonti"), list)
            and isinstance(corpo.get("strumenti"), list) and "errore" in corpo):
        return False
    errore = corpo["errore"]
    return errore is None or (isinstance(errore, dict) and isinstance(errore.get("codice"), str)
                              and isinstance(errore.get("messaggio"), str))
