"""Modello generativo locale per la ricerca avanzata: output JSON vincolato da schema (change rag-advanced-retrieval, D3).

Una funzione generativa riceve messaggi, schema JSON, nome dello schema e `max_tokens`, e restituisce i dati
già validati. Ogni problema (timeout, servizio non raggiungibile, JSON non valido) diventa
`GenerazioneNonRiuscita` con un motivo breve: chi la usa ripiega, non restituisce errori (D7).

Come per l'embedding, la funzione reale chiama LM Studio con l'SDK `openai`; nei test se ne usa una finta
con la stessa firma (tests/finti.py).
"""

import json
from collections.abc import Callable
from dataclasses import dataclass

from openai import APIConnectionError, APIError, APITimeoutError, OpenAI

from rag.configurazione import Configurazione

# max_tokens per fase: costanti, non configurazione (design, Non-Goals)
MAX_TOKEN_RISCRITTURA = 200  # bastano 3 query brevi
MAX_TOKEN_RERANKING = 300    # circa 10 id


@dataclass(frozen=True)
class RispostaGenerativa:
    dati: dict
    token_prompt: int | None  # da usage.prompt_tokens, se il server lo riporta


class GenerazioneNonRiuscita(Exception):
    """Il modello non ha dato una risposta utilizzabile. `motivo`: timeout, errore o json_non_valido."""

    def __init__(self, motivo: str, dettaglio: str = ""):
        super().__init__(f"{motivo}: {dettaglio}" if dettaglio else motivo)
        self.motivo = motivo
        self.dettaglio = dettaglio


# (messaggi, schema JSON, nome dello schema, max_tokens) -> risposta validata
FunzioneGenerativa = Callable[[list[dict], dict, str, int], RispostaGenerativa]


def valida_forma(dati, schema: dict) -> None:
    """Controllo nel codice della forma prevista dagli schemi della ricerca: un oggetto con le chiavi richieste,
    ciascuna lista di stringhe. Anche se il server rispetta lo schema, il codice non si fida."""
    if not isinstance(dati, dict):
        raise GenerazioneNonRiuscita("json_non_valido", "la risposta non è un oggetto JSON")
    for chiave in schema.get("required", []):
        valore = dati.get(chiave)
        if not isinstance(valore, list) or not all(isinstance(v, str) for v in valore):
            raise GenerazioneNonRiuscita("json_non_valido", f"'{chiave}' non è una lista di stringhe")


def client_generativo(config: Configurazione, client: OpenAI | None = None) -> FunzioneGenerativa:
    """Funzione generativa reale su LM Studio. Nessun nuovo tentativo: raddoppierebbe la latenza e il ripiego
    copre già il fallimento. `client` si inietta solo nei test."""
    client = client or OpenAI(base_url=config.llm_base_url, api_key=config.llm_api_key,
                              timeout=config.llm_timeout, max_retries=0)

    def genera(messaggi: list[dict], schema: dict, nome: str, max_tokens: int) -> RispostaGenerativa:
        parametri = {
            "model": config.llm_modello,
            "messages": messaggi,
            "response_format": {"type": "json_schema", "json_schema": {"name": nome, "schema": schema, "strict": True}},
            "temperature": 0,
            "max_tokens": max_tokens,
        }
        if config.llm_reasoning is not None:  # vuota = parametro non inviato, come LLM_REASONING dell'agente
            parametri["reasoning_effort"] = config.llm_reasoning
        try:
            risposta = client.chat.completions.create(**parametri)
        except APITimeoutError:  # prima di APIConnectionError, di cui è una sottoclasse
            raise GenerazioneNonRiuscita("timeout", f"nessuna risposta entro {config.llm_timeout} s") from None
        except APIConnectionError:
            raise GenerazioneNonRiuscita("errore", f"modello non raggiungibile ({config.llm_base_url})") from None
        except APIError as errore:  # es. modello non caricato
            raise GenerazioneNonRiuscita("errore", f"richiesta rifiutata per {config.llm_modello}: {errore.message}") from None
        contenuto = risposta.choices[0].message.content if risposta.choices else None
        if not contenuto or not contenuto.strip():  # capita con il ragionamento attivo
            raise GenerazioneNonRiuscita("json_non_valido", "risposta vuota")
        try:
            dati = json.loads(contenuto)
        except json.JSONDecodeError:
            raise GenerazioneNonRiuscita("json_non_valido", "il testo non è JSON") from None
        valida_forma(dati, schema)
        uso = getattr(risposta, "usage", None)
        return RispostaGenerativa(dati, getattr(uso, "prompt_tokens", None))

    return genera
