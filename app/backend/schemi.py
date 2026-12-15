"""Modelli di richieste e risposte del backend: generano il documento OpenAPI (/docs, /openapi.json),
che è il contratto del frontend (Lez. 6 step 8).

`fonti` e `strumenti` restano liste di oggetti liberi: si salvano e si restituiscono esattamente
come li manda l'agente (formati nel contratto 2 di docs/contratti.md). `allegato` ha invece un
modello, perché il frontend ne usa i tre campi per il pulsante di download.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class RiepilogoConversazione(BaseModel):
    id: int
    titolo: str
    aggiornata_il: datetime = Field(description="Data dell'ultimo messaggio (o della creazione).")


class Conversazione(BaseModel):
    id: int
    titolo: str = Field(description='"Nuova conversazione", poi l\'inizio del primo messaggio.')
    creata_il: datetime
    aggiornata_il: datetime


class Allegato(BaseModel):
    nome: str = Field(examples=["piano-alimentare.pdf"])
    tipo: str = Field(description="Tipo MIME.", examples=["application/pdf"])
    contenuto_base64: str = Field(description="Il file codificato in base64.")


class Messaggio(BaseModel):
    id: int
    ruolo: Literal["utente", "assistente", "errore"] = Field(
        description="`errore`: l'agente non ha risposto; `contenuto` spiega il motivo in italiano.")
    contenuto: str = Field(description="Testo; per l'assistente è Markdown.")
    fonti: list[dict] = Field(description="Fonti citate e verificate (contratto 2); vuota se non ce ne sono.")
    strumenti: list[dict] = Field(description="Strumenti usati dall'agente nel turno (contratto 2).")
    allegato: Allegato | None = Field(
        description="Il PDF del piano alimentare, solo nelle risposte che contengono un piano; altrimenti null.")
    codice_errore: str | None = Field(description="Solo per i messaggi `errore`, es. `modello_non_raggiungibile`.")
    creato_il: datetime


class ConversazioneConMessaggi(Conversazione):
    messaggi: list[Messaggio] = Field(description="In ordine cronologico.")


class NuovoTitolo(BaseModel):
    titolo: str = Field(description="Nuovo titolo, non vuoto: spazi ridotti, al massimo 50 caratteri.",
                        examples=["Spesa della settimana"])

    @field_validator("titolo")
    @classmethod
    def non_vuoto(cls, valore: str) -> str:
        if not valore.strip():
            raise ValueError("il titolo non può essere vuoto")
        return valore


class NuovoMessaggio(BaseModel):
    contenuto: str = Field(description="Domanda dell'utente, non vuota.",
                           examples=["Posso mangiare i Baiocchi? Sono allergico alla frutta a guscio."])

    @field_validator("contenuto")
    @classmethod
    def non_vuoto(cls, valore: str) -> str:
        if not valore.strip():
            raise ValueError("il messaggio non può essere vuoto")
        return valore


class EsitoInvio(BaseModel):
    domanda: Messaggio = Field(description="La domanda salvata (ruolo `utente`).")
    risposta: Messaggio = Field(description="La risposta salvata: ruolo `assistente` oppure `errore`.")


class Dettaglio(BaseModel):
    detail: str = Field(description="Messaggio d'errore in italiano.")
