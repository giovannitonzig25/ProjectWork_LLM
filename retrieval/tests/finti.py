"""Oggetti finti per i test: righe di PDF costruite a mano, embedder deterministico, modello generativo."""

import hashlib
import math
from types import SimpleNamespace

from rag.estrazione import Riga
from rag.generativo import RispostaGenerativa, valida_forma
from rag.struttura import TITOLI_DIRETTIVE


def riga(pagina: int, testo: str, y: float, grassetto: bool = False, dimensione: float = 11.0,
         x: float = 50.0, stacco: float = 0.0) -> Riga:
    return Riga(pagina, testo, grassetto, dimensione, x, y, y + 13.5, stacco)


def piede(pagina: int) -> Riga:
    """Numero di pagina stampato a piè di pagina (pagina fisica - 1)."""
    return riga(pagina, str(pagina - 1), 798, dimensione=9.1)


def documento_minimo(corpo: dict[int, list[Riga]] | None = None, salta: tuple[int, ...] = ()) -> list[list[Riga]]:
    """13 direttive su pagine consecutive (direttiva n alla pagina fisica n + 2), precedute da
    una pagina vuota e da una d'introduzione. `corpo[n]` sostituisce il testo della direttiva n."""
    corpo = corpo or {}
    pagine: list[list[Riga]] = [[], [riga(2, "INTRODUZIONE", 70, True), riga(2, "Testo introduttivo.", 100), piede(2)]]
    for n, titolo in TITOLI_DIRETTIVE.items():
        p = n + 2
        if n in salta:
            pagine.append([riga(p, "Testo senza titolo di direttiva.", 100), piede(p)])
            continue
        righe = [riga(p, f"{n}. {titolo.upper()}", 70, True, 13.9, x=200)]
        righe += corpo.get(n, [riga(p, "COME COMPORTARSI", 103, True), riga(p, f"Consiglio della direttiva {n}.", 117)])
        righe.append(piede(p))
        pagine.append(righe)
    return pagine


class EmbedderFinto:
    """Embedder deterministico senza servizi: vettore da parole hashate, normalizzato.
    Registra i testi ricevuti e il numero di chiamate (una per lotto)."""

    def __init__(self, dimensione: int = 16, modello: str = "modello-finto", guasto: Exception | None = None):
        self.dimensione = dimensione
        self.modello = modello
        self.guasto = guasto
        self.chiamate: list[list[str]] = []

    def vettore(self, testo: str) -> list[float]:
        v = [0.0] * self.dimensione
        for parola in testo.lower().split():
            h = int(hashlib.md5(parola.strip(".,;:?!").encode()).hexdigest(), 16)
            v[h % self.dimensione] += 1.0
        norma = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norma for x in v]

    def __call__(self, testi: list[str]) -> list[list[float]]:
        if self.guasto:
            raise self.guasto
        self.chiamate.append(list(testi))
        return [self.vettore(t) for t in testi]


class GenerativoFinto:
    """Modello generativo senza servizi, con la firma di FunzioneGenerativa.

    `risposte` associa a ogni fase (il nome dello schema: "riscrittura" o "reranking") i dati da restituire
    oppure un'eccezione da sollevare (es. GenerazioneNonRiuscita("timeout")). I dati passano dalla stessa
    validazione della funzione reale. Registra messaggi, schema e max_tokens di ogni chiamata."""

    def __init__(self, risposte: dict | None = None, token_prompt: int | None = 100):
        self.risposte = risposte or {}
        self.token_prompt = token_prompt
        self.chiamate: list[dict] = []

    def __call__(self, messaggi: list[dict], schema: dict, nome: str, max_tokens: int) -> RispostaGenerativa:
        self.chiamate.append({"fase": nome, "messaggi": messaggi, "schema": schema, "max_tokens": max_tokens})
        risposta = self.risposte[nome]  # una fase non preparata è un errore del test
        if isinstance(risposta, Exception):
            raise risposta
        valida_forma(risposta, schema)
        return RispostaGenerativa(risposta, self.token_prompt)

    def fasi(self) -> list[str]:
        return [c["fase"] for c in self.chiamate]

    def prompt(self, fase: str) -> str:
        """Tutto il testo inviato nell'ultima chiamata della fase."""
        chiamata = [c for c in self.chiamate if c["fase"] == fase][-1]
        return "\n".join(m["content"] for m in chiamata["messaggi"])


def punteggi_fissi(client, monkeypatch, punteggi: dict, altri: float = 0.5) -> None:
    """Qdrant in memoria con punteggi scelti dal test: ogni id ha il suo punteggio (gli altri `altri`); i punti
    sono riordinati e tagliati al limit richiesto, come farebbe Qdrant. Il filtro resta quello reale."""
    originale = client.query_points

    def con_punteggi(*argomenti, **opzioni):
        punti = originale(*argomenti, **{**opzioni, "limit": 1000}).points
        punti = [p.model_copy(update={"score": punteggi.get(p.payload["id"], altri)}) for p in punti]
        punti.sort(key=lambda p: (-p.score, p.payload["id"]))
        return SimpleNamespace(points=punti[:opzioni["limit"]])
    monkeypatch.setattr(client, "query_points", con_punteggi)
