"""Schemi del contratto 2 (docs/contratti.md) per la documentazione OpenAPI e la validazione di base.

Le regole sulla cronologia (contenuto non vuoto, ultimo messaggio dell'utente) restano in
grafo.turno.converti_cronologia, unica fonte di verità per API e riga di comando.
"""

from typing import Literal

from pydantic import BaseModel, Field


class Messaggio(BaseModel):
    ruolo: Literal["utente", "assistente"]
    contenuto: str = Field(description="Testo del messaggio, non vuoto.")


class RichiestaChat(BaseModel):
    messaggi: list[Messaggio] = Field(
        description="Cronologia della sola conversazione corrente; l'ultimo messaggio è dell'utente.")

    model_config = {"json_schema_extra": {"examples": [{"messaggi": [
        {"ruolo": "utente", "contenuto": "Sono allergico alla frutta a guscio."},
        {"ruolo": "assistente", "contenuto": "Ne terrò conto. Quale prodotto ti interessa?"},
        {"ruolo": "utente", "contenuto": "Posso mangiare i Baiocchi?"},
    ]}]}}


class Fonte(BaseModel):
    id: str
    documento: str | None = None
    direttiva: int | str | None = Field(
        None, description="Come la restituisce la ricerca: numero da 1 a 13 (formato del Retrieval) o testo.")
    titolo_direttiva: str | None = Field(None, description="Titolo della direttiva, se la ricerca lo fornisce.")
    sezione: str | None = None
    pagina: int | str | None = None


class StrumentoUsato(BaseModel):
    nome: str
    argomenti: dict
    esito: Literal["ok", "nessun_risultato", "troppi_risultati", "errore"]
    durata_ms: int


class Errore(BaseModel):
    codice: Literal["richiesta_non_valida", "modello_non_raggiungibile", "strumenti_non_disponibili",
                    "tempo_scaduto", "errore_interno"]
    messaggio: str = Field(description="Messaggio in italiano, da mostrare nella conversazione.")


class Allegato(BaseModel):
    nome: str = Field(description="Nome del file da proporre al download, es. piano-alimentare.pdf.")
    tipo: str = Field(description="Tipo MIME, es. application/pdf.")
    contenuto_base64: str = Field(description="Contenuto del file codificato in base64.")


class RispostaChat(BaseModel):
    risposta: str = Field(description="Testo Markdown; vuoto se c'è un errore.")
    fonti: list[Fonte] = Field(description="Solo i passaggi citati e verificati.")
    strumenti: list[StrumentoUsato] = Field(description="Strumenti eseguiti nel turno, in ordine.")
    errore: Errore | None
    allegato: Allegato | None = Field(
        None, description="PDF del piano alimentare, solo nelle risposte che contengono un piano; "
                          "null in tutte le altre (aggiunta compatibile del contratto 2).")


class StatoStrumenti(BaseModel):
    disponibili: bool
    nomi: list[str]
    messaggio: str | None


class StatoModello(BaseModel):
    disponibile: bool
    nome: str | None
    messaggio: str | None


class StatoCatalogo(BaseModel):
    completo: bool
    prodotti: int
    messaggio: str | None


class StatoServizio(BaseModel):
    stato: Literal["ok", "degradato"]
    strumenti: StatoStrumenti
    modello: StatoModello
    catalogo: StatoCatalogo
