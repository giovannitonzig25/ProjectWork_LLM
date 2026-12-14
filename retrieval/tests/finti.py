"""Oggetti finti per i test: righe di PDF costruite a mano, embedder deterministico."""

import hashlib
import math

from rag.estrazione import Riga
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
