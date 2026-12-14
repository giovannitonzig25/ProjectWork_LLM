"""Client generativo con un client OpenAI finto: parametri inviati, validazione del JSON, traduzione degli errori."""

from types import SimpleNamespace

import httpx2
import pytest
from openai import APIConnectionError, APIError, APITimeoutError

from rag.configurazione import carica
from rag.generativo import MAX_TOKEN_RISCRITTURA, GenerazioneNonRiuscita, client_generativo
from tests.finti import GenerativoFinto

SCHEMA = {"type": "object", "properties": {"query": {"type": "array", "items": {"type": "string"}}},
          "required": ["query"], "additionalProperties": False}
MESSAGGI = [{"role": "system", "content": "istruzioni"}, {"role": "user", "content": "domanda"}]
RICHIESTA = httpx2.Request("POST", "http://localhost:1234/v1/chat/completions")


class OpenAIFinto:
    """Solo ciò che usa client_generativo: chat.completions.create, con risposta o eccezione preparata."""

    def __init__(self, contenuto: str | None = None, errore: Exception | None = None, token: int | None = 42):
        self.contenuto, self.errore, self.token = contenuto, errore, token
        self.parametri: dict = {}
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **parametri):
        self.parametri = parametri
        if self.errore:
            raise self.errore
        uso = SimpleNamespace(prompt_tokens=self.token) if self.token is not None else None
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.contenuto))], usage=uso)


def _genera(finto, **ambiente):
    return client_generativo(carica({"RICERCA_LLM_MODELLO": "modello-prova", **ambiente}), client=finto)


def test_parametri_inviati_e_json_valido():
    finto = OpenAIFinto('{"query": ["sale al giorno", "sodio"]}')
    r = _genera(finto)(MESSAGGI, SCHEMA, "riscrittura", MAX_TOKEN_RISCRITTURA)
    assert r.dati == {"query": ["sale al giorno", "sodio"]} and r.token_prompt == 42
    p = finto.parametri
    assert (p["model"], p["messages"], p["temperature"], p["max_tokens"]) == ("modello-prova", MESSAGGI, 0, 200)
    assert p["response_format"] == {"type": "json_schema",
                                    "json_schema": {"name": "riscrittura", "schema": SCHEMA, "strict": True}}
    assert p["reasoning_effort"] == "none"                         # default


def test_reasoning_vuoto_non_inviato_e_token_assenti():
    finto = OpenAIFinto('{"query": []}', token=None)
    r = _genera(finto, RICERCA_LLM_REASONING="")(MESSAGGI, SCHEMA, "riscrittura", 200)
    assert "reasoning_effort" not in finto.parametri and r.token_prompt is None


@pytest.mark.parametrize("contenuto", [None, "", "   ", "non è JSON", '["sale"]', '{"query": "sale"}',
                                       '{"query": [1, 2]}', '{"altro": ["sale"]}'])
def test_contenuto_non_valido(contenuto):
    with pytest.raises(GenerazioneNonRiuscita) as e:
        _genera(OpenAIFinto(contenuto))(MESSAGGI, SCHEMA, "riscrittura", 200)
    assert e.value.motivo == "json_non_valido"


@pytest.mark.parametrize("errore, motivo", [
    (APITimeoutError(RICHIESTA), "timeout"),
    (APIConnectionError(request=RICHIESTA), "errore"),
    (APIError("model not loaded", RICHIESTA, body=None), "errore"),
])
def test_errori_tradotti(errore, motivo):
    with pytest.raises(GenerazioneNonRiuscita) as e:
        _genera(OpenAIFinto(errore=errore))(MESSAGGI, SCHEMA, "riscrittura", 200)
    assert e.value.motivo == motivo and "Traceback" not in str(e.value)


def test_generativo_finto_registra_e_valida():
    finto = GenerativoFinto({"riscrittura": {"query": ["a"]}, "reranking": GenerazioneNonRiuscita("timeout")})
    assert finto(MESSAGGI, SCHEMA, "riscrittura", 200).dati == {"query": ["a"]}
    with pytest.raises(GenerazioneNonRiuscita):
        finto(MESSAGGI, SCHEMA, "reranking", 300)
    assert finto.fasi() == ["riscrittura", "reranking"] and finto.chiamate[1]["max_tokens"] == 300
    assert "istruzioni" in finto.prompt("riscrittura")
    with pytest.raises(GenerazioneNonRiuscita) as e:                # stessa validazione della funzione reale
        GenerativoFinto({"riscrittura": {"query": "a"}})(MESSAGGI, SCHEMA, "riscrittura", 200)
    assert e.value.motivo == "json_non_valido"
