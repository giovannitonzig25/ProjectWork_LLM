"""Client del backend: le sei chiamate HTTP usate dalla pagina (design D4).

Ogni metodo restituisce i dati del backend oppure solleva ErroreBackend con un messaggio in
italiano da mostrare all'utente: nessun dettaglio tecnico o traceback arriva alla pagina.
"""

import httpx

CONNESSIONE_TIMEOUT = 10  # secondi per aprire la connessione; il timeout lungo vale per la risposta


class ErroreBackend(Exception):
    def __init__(self, messaggio: str, stato: int | None = None):
        super().__init__(messaggio)
        self.messaggio = messaggio
        self.stato = stato  # codice HTTP, se il backend ha risposto


class ClienteBackend:
    def __init__(self, url: str, timeout: float, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.timeout = timeout
        self.transport = transport  # nei test: httpx.MockTransport

    def elenca(self) -> list[dict]:
        return self._richiesta("GET", "/conversazioni")

    def leggi(self, conversazione_id: int) -> dict:
        return self._richiesta("GET", f"/conversazioni/{conversazione_id}")

    def crea(self) -> dict:
        return self._richiesta("POST", "/conversazioni")

    def elimina(self, conversazione_id: int) -> None:
        self._richiesta("DELETE", f"/conversazioni/{conversazione_id}")

    def rinomina(self, conversazione_id: int, titolo: str) -> dict:
        return self._richiesta("PATCH", f"/conversazioni/{conversazione_id}", {"titolo": titolo})

    def invia(self, conversazione_id: int, testo: str) -> dict:
        """Può durare minuti: il backend aspetta il turno dell'agente."""
        return self._richiesta("POST", f"/conversazioni/{conversazione_id}/messaggi", {"contenuto": testo})

    def _richiesta(self, metodo: str, percorso: str, corpo: dict | None = None):
        tempi = httpx.Timeout(self.timeout, connect=CONNESSIONE_TIMEOUT)
        try:
            with httpx.Client(base_url=self.url, timeout=tempi, transport=self.transport) as client:
                risposta = client.request(metodo, percorso, json=corpo)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise ErroreBackend("Il backend non è raggiungibile: verificare che il servizio sia avviato.") from None
        except httpx.TimeoutException:
            raise ErroreBackend(f"Il backend non ha risposto entro {round(self.timeout)} secondi.") from None
        except httpx.HTTPError:
            raise ErroreBackend("La comunicazione con il backend si è interrotta: riprovare.") from None
        if risposta.status_code >= 400:
            raise ErroreBackend(_messaggio_errore(risposta), risposta.status_code)
        if risposta.status_code == 204:
            return None
        try:
            return risposta.json()
        except ValueError:
            raise ErroreBackend("Il backend ha restituito una risposta non valida.") from None


def _messaggio_errore(risposta: httpx.Response) -> str:
    """Il `detail` in italiano del backend, se c'è; altrimenti un messaggio generico."""
    try:
        detail = risposta.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, str) and detail:
        return detail
    return f"Il backend ha risposto con un errore (HTTP {risposta.status_code})."
