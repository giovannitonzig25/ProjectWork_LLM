"""Passi 2 e 3 della pipeline: pulizia, esclusioni, direttive e sezioni (design D3–D6).

Ingresso: le righe di ogni pagina (rag.estrazione). Uscita: il documento diviso in
13 direttive, ognuna in sezioni con testo pulito e mappa offset -> pagina fisica.
Il parser è scritto per *questo* documento: titoli e regole vengono dall'ispezione
riportata in docs/retrieval.md §1.
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from rag.estrazione import Riga

# Da incrementare a ogni modifica del parsing: entra nell'impronta dei punti (design D9).
VERSIONE_PARSER = "1"

SCARTO_PAGINA = 1  # pagina stampata = pagina fisica - 1 (verificato su 192 pagine)

# Titoli dall'indice del documento (pagina fisica 10): dati del documento, non configurazione.
TITOLI_DIRETTIVE = {
    1: "Controlla il peso e mantieniti sempre attivo",
    2: "Più frutta e verdura",
    3: "Più cereali integrali e legumi",
    4: "Bevi ogni giorno acqua in abbondanza",
    5: "Grassi: scegli quali e limita la quantità",
    6: "Zuccheri, dolci e bevande zuccherate: meno è meglio",
    7: "Il sale? Meno è meglio",
    8: "Bevande alcoliche: il meno possibile",
    9: "Varia la tua alimentazione: come e perché",
    10: "Consigli speciali per…",
    11: "Attenti alle diete e all’uso degli integratori senza basi scientifiche",
    12: "La sicurezza degli alimenti dipende anche da te",
    13: "Sostenibilità delle diete: tutti possiamo contribuire",
}

# Titoli delle pagine separatrici dei gruppi di direttive (pagine con il solo titolo del gruppo).
TITOLI_GRUPPI = (
    "Bilancia i nutrienti e mantieni il peso",
    "Più è meglio",
    "Meno è meglio",
    "Scegli la varietà, la sicurezza e la sostenibilità",
)

# Glifi estratti male dal PDF (docs/retrieval.md §1): cifre e punteggiatura con codici sbagliati.
GLIFI = str.maketrans({"ϰ": "4", "ϭ": "1", "͘": ".", "Ͳ": "-", "\x03": None, "\x9f": "•", "": "•"})

CORPO_TITOLO_DIRETTIVA = 13.0  # pt: i titoli delle direttive sono a 13,9 pt, il testo a 11
CORPO_MINIMO_SEZIONE = 10.5    # pt: esclude le etichette delle figure (10,1 pt)
X_MASSIMA_SEZIONE = 90         # pt: i titoli di sezione stanno sul margine sinistro
STACCO_COLONNE = 20            # pt: oltre, la riga è fatta di colonne (intestazione di tabella)
UNIONE_TITOLO = 6              # pt: due righe di titolo più vicine di così sono un solo titolo
STACCO_PARAGRAFO = 6           # pt: spazio verticale tra righe oltre il quale inizia un paragrafo
CATENA_DIDASCALIA = 30         # pt: righe in grassetto entro questa distanza da una didascalia ne fanno parte
Y_PIE_PAGINA = 780             # pt: sotto questa quota c'è solo il numero di pagina

DECISIONI_AREA = ("escludi", "degradata", "tabella")

DIDASCALIA = re.compile(r"(Tabella|Figura)\s+\d+\.\d+")
FINE_FRASE = re.compile(r"[.!?:;»”)]$")


def normalizza(testo: str) -> str:
    """Corregge i glifi noti e gli spazi; non cambia le parole."""
    return re.sub(r"\s+", " ", testo.translate(GLIFI)).strip()


def chiave(testo: str) -> str:
    """Forma di confronto: minuscole, senza accenti né punteggiatura."""
    senza_accenti = "".join(c for c in unicodedata.normalize("NFKD", testo.casefold())
                            if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", senza_accenti).strip()


def pagina_stampata(pagina_pdf: int) -> int:
    return pagina_pdf - SCARTO_PAGINA


class StrutturaNonRiconosciuta(Exception):
    """Il documento non ha le 13 direttive attese: l'ingestion si ferma prima degli embedding."""


@dataclass
class Sezione:
    direttiva: int
    numero: int                 # ordinale nella direttiva, da 1
    titolo: str
    testo: str = ""
    pagine: list[tuple[int, int]] = field(default_factory=list)     # (offset, pagina_pdf) dove inizia ogni pagina
    aree_tabella: list[tuple[int, int]] = field(default_factory=list)   # intervalli [inizio, fine) di testo tabellare
    aree_degradate: list[tuple[int, int]] = field(default_factory=list)

    def pagina_pdf_di(self, offset: int) -> int:
        pagina = self.pagine[0][1]
        for inizio, numero in self.pagine:
            if inizio <= offset:
                pagina = numero
        return pagina


@dataclass
class Direttiva:
    numero: int
    titolo: str
    pagina_pdf_inizio: int
    pagina_pdf_fine: int
    sezioni: list[Sezione] = field(default_factory=list)


@dataclass
class Documento:
    direttive: list[Direttiva]
    esclusioni: list[dict]      # {pagina_pdf, pagina, motivo}: per il riepilogo dell'ingestion


# --- esclusioni configurate ------------------------------------------------------------

def carica_esclusioni(percorso: Path) -> list[dict]:
    """Aree tabellari censite in config/esclusioni.json (design D6). Decisioni:
    "escludi" (testo tolto), "degradata" (tenuto, qualità degradata), "tabella" (tenuto, qualità buona)."""
    percorso = Path(percorso)
    if not percorso.is_file():
        return []
    voci = json.loads(percorso.read_text(encoding="utf-8"))
    for voce in voci:
        if voce.get("decisione") not in DECISIONI_AREA:
            raise ValueError(f"esclusioni: decisione non valida in {voce}")
    return voci


def _area(riga: Riga, esclusioni: list[dict]) -> dict | None:
    centro = (riga.y0 + riga.y1) / 2
    for voce in esclusioni:
        if voce["pagina_pdf"] == riga.pagina_pdf and voce["y0"] <= centro <= voce["y1"]:
            return voce
    return None


# --- pulizia delle pagine --------------------------------------------------------------

def _senza_pie_pagina(righe: list[Riga]) -> list[Riga]:
    return [r for r in righe if not (r.y0 > Y_PIE_PAGINA and r.testo.strip().isdigit())]


def _separatrice(righe: list[Riga]) -> bool:
    testo = chiave(" ".join(r.testo for r in righe))
    return any(testo == chiave(t) for t in TITOLI_GRUPPI)


def _titolo_direttiva(righe: list[Riga]) -> tuple[int, str, int] | None:
    """(numero, titolo dell'indice, righe consumate) se la pagina inizia una direttiva."""
    testa = []
    for r in righe:
        if r.grassetto and r.dimensione >= CORPO_TITOLO_DIRETTIVA:
            testa.append(r)
        else:
            break
    if not testa:
        return None
    m = re.match(r"(\d+)\s*\.\s*(.+)", normalizza(" ".join(r.testo for r in testa)))
    if not m:
        return None
    numero = int(m.group(1))
    if numero in TITOLI_DIRETTIVE and chiave(m.group(2)) == chiave(TITOLI_DIRETTIVE[numero]):
        return numero, TITOLI_DIRETTIVE[numero], len(testa)
    return None


# --- titoli di sezione -------------------------------------------------------------------

def _titolo_sezione_normalizzato(testo: str) -> str:
    testo = normalizza(testo)
    testo = re.sub(r"^(\d+)\s*\.\s*", r"\1. ", testo)          # "2 . La" -> "2. La"
    return re.sub(r"^(\d+)\s+(?=[A-ZÀ-Ý])", r"\1. ", testo)       # "6 Caratteristiche" -> "6. Caratteristiche"


def _e_titolo(riga: Riga, testo: str) -> bool:
    if chiave(testo) == "come comportarsi":
        return True  # sempre un titolo, anche dove non è in grassetto (pagina fisica 204)
    return (riga.grassetto
            and riga.x0 < X_MASSIMA_SEZIONE
            and riga.dimensione >= CORPO_MINIMO_SEZIONE
            and riga.stacco_max <= STACCO_COLONNE
            and re.match(r"[A-ZÀ-Ý0-9]", testo) is not None
            and re.search(r"[A-Za-zÀ-ý]{2}", testo) is not None)


# --- costruzione delle sezioni -------------------------------------------------------------

class _Costruttore:
    """Accumula il testo di una direttiva sezione per sezione, ricomponendo paragrafi e parole spezzate."""

    def __init__(self, numero: int, titolo: str):
        self.direttiva = Direttiva(numero, titolo, 0, 0)
        self.corrente: Sezione | None = None
        self.ultima_riga: Riga | None = None

    def apri_sezione(self, titolo: str) -> None:
        precedente = self.corrente
        if precedente is not None and not precedente.testo:
            # titolo di gruppo senza testo proprio (es. "Allattamento" seguito da "COME COMPORTARSI"):
            # diventa il contesto della sezione nuova, altrimenti le "COME COMPORTARSI" non si distinguono
            self.direttiva.sezioni.remove(precedente)
            titolo = f"{precedente.titolo} – {titolo}"
        self.corrente = Sezione(self.direttiva.numero, len(self.direttiva.sezioni) + 1, titolo)
        self.direttiva.sezioni.append(self.corrente)
        self.ultima_riga = None

    def aggiungi(self, riga: Riga, testo: str, tabella: bool, degradata: bool) -> None:
        if self.corrente is None:  # testo prima del primo titolo: sezione col titolo della direttiva
            self.apri_sezione(self.direttiva.titolo)
        s = self.corrente
        if not s.testo:
            separatore = ""
        elif self._continua(riga, testo, s.testo):
            separatore = "" if self._spezzata(s.testo, testo) else " "
            if separatore == "":
                s.testo = s.testo[:-1]  # toglie il trattino a fine riga
        else:
            separatore = "\n\n"
        s.testo += separatore
        inizio = len(s.testo)
        if not s.pagine or s.pagine[-1][1] != riga.pagina_pdf:
            s.pagine.append((inizio, riga.pagina_pdf))
        s.testo += testo
        if tabella:
            s.aree_tabella.append((inizio, len(s.testo)))
        if degradata:
            s.aree_degradate.append((inizio, len(s.testo)))
        self.ultima_riga = riga

    def _continua(self, riga: Riga, testo: str, precedente: str) -> bool:
        """La riga continua il paragrafo precedente?"""
        prec = self.ultima_riga
        if testo.startswith("•") or DIDASCALIA.match(testo) or DIDASCALIA.match(precedente.rsplit("\n\n", 1)[-1]):
            return False
        if prec is None:
            return False
        if prec.pagina_pdf != riga.pagina_pdf:  # cambio pagina: continua se la frase non era finita
            return not FINE_FRASE.search(precedente)
        return riga.y0 - prec.y1 <= STACCO_PARAGRAFO

    @staticmethod
    def _spezzata(precedente: str, testo: str) -> bool:
        return re.search(r"[A-Za-zÀ-ý]-$", precedente) is not None and re.match(r"[a-zà-ý]", testo) is not None


def analizza(pagine: list[list[Riga]], esclusioni: list[dict] | None = None) -> Documento:
    """Dalle righe delle pagine alle 13 direttive con le loro sezioni."""
    esclusioni = esclusioni or []
    escluse: list[dict] = []
    direttive: list[Direttiva] = []
    costruttore: _Costruttore | None = None

    def escludi(pagina_pdf: int, motivo: str) -> None:
        escluse.append({"pagina_pdf": pagina_pdf, "pagina": pagina_stampata(pagina_pdf), "motivo": motivo})

    for indice, righe_grezze in enumerate(pagine):
        pagina_pdf = indice + 1
        righe = _senza_pie_pagina(righe_grezze)
        if not righe:
            escludi(pagina_pdf, "pagina vuota")
            continue
        if _separatrice(righe):
            escludi(pagina_pdf, "pagina separatrice di un gruppo di direttive")
            continue
        inizio = _titolo_direttiva(righe)
        if inizio:
            numero, titolo, consumate = inizio
            costruttore = _Costruttore(numero, titolo)
            costruttore.direttiva.pagina_pdf_inizio = pagina_pdf
            direttive.append(costruttore.direttiva)
            righe = righe[consumate:]
        if costruttore is None:
            escludi(pagina_pdf, "pagine iniziali (frontespizio, autori, indice, Presentazione, Preface, Introduzione)")
            continue
        costruttore.direttiva.pagina_pdf_fine = pagina_pdf
        _analizza_pagina(costruttore, righe, esclusioni, escluse)

    trovate = [d.numero for d in direttive]
    if trovate != list(range(1, 14)):
        raise StrutturaNonRiconosciuta(
            f"Attese le direttive da 1 a 13 in ordine, trovate: {trovate}. Il PDF non è quello atteso "
            "o la sua struttura è cambiata: controllare CREA_PDF_PATH e docs/retrieval.md §1."
        )
    for d in direttive:
        d.sezioni = [s for s in d.sezioni if s.testo.strip()]
        for i, s in enumerate(d.sezioni, start=1):
            s.numero = i
    return Documento(direttive, escluse)


def _analizza_pagina(costruttore: _Costruttore, righe: list[Riga], esclusioni: list[dict],
                     escluse: list[dict]) -> None:
    in_didascalia = False        # dopo una didascalia, le righe in grassetto non sono titoli (fino alla prima normale)
    in_tabella = False           # la didascalia era di una tabella
    ultima_didascalia: Riga | None = None
    ultimo_titolo: Riga | None = None
    for riga in righe:
        testo = normalizza(riga.testo)
        if not testo:
            continue
        area = _area(riga, esclusioni)
        if area and area["decisione"] == "escludi":
            voce = {"pagina_pdf": riga.pagina_pdf, "pagina": pagina_stampata(riga.pagina_pdf),
                    "motivo": f"{area['etichetta']}: {area['motivo']}"}
            if voce not in escluse:
                escluse.append(voce)
            continue
        didascalia = DIDASCALIA.match(testo)
        if didascalia:
            in_didascalia, in_tabella = True, didascalia.group(1) == "Tabella"
        elif not riga.grassetto or (ultima_didascalia and riga.y0 - ultima_didascalia.y1 > CATENA_DIDASCALIA):
            in_didascalia = in_tabella = False
        ultima_didascalia = riga if in_didascalia else None
        if not in_didascalia and _e_titolo(riga, testo):
            titolo = _titolo_sezione_normalizzato(testo)
            sezione = costruttore.corrente
            if (ultimo_titolo is not None and sezione is not None and not sezione.testo
                    and riga.y0 - ultimo_titolo.y1 <= UNIONE_TITOLO
                    and chiave(titolo) != "come comportarsi" and chiave(sezione.titolo) != "come comportarsi"):
                sezione.titolo += " " + titolo  # titolo su due righe
            else:
                costruttore.apri_sezione(titolo)
            ultimo_titolo = riga
            continue
        ultimo_titolo = None
        tabellare = in_tabella or area is not None
        costruttore.aggiungi(riga, testo, tabella=tabellare,
                             degradata=area is not None and area["decisione"] == "degradata")
