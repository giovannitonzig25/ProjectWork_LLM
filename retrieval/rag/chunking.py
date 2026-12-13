"""Passi 3 e 4 della pipeline: sezioni -> chunk con metadati e ID (design D7, D8, D9).

I chunk si costruiscono dentro una sezione, quindi non attraversano mai due sezioni
né due direttive. Ogni chunk è un intervallo [inizio, fine) del testo della sezione:
così pagine, tabelle e qualità si ricavano dagli offset senza copiare metadati a mano.
"""

import hashlib
import re
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from rag.configurazione import Configurazione
from rag.struttura import VERSIONE_PARSER, Documento, Sezione, pagina_stampata

DOCUMENTO_ID = "crea-linee-guida-2018"
DOCUMENTO = "Linee guida per una sana alimentazione (CREA, revisione 2018)"
VERSIONE_DOCUMENTO = "revisione 2018"

# Spazio dei nomi fisso per gli UUIDv5: cambiarlo cambierebbe tutti gli ID dei punti.
NAMESPACE_RAG = uuid.UUID("5b8f1c3e-2d4a-5e6f-8a9b-0c1d2e3f4a5b")

FORMATO_ID = re.compile(r"^d\d+-s\d+-c\d+$")
# Fine frase: . ! ? (eventualmente seguiti da virgolette o parentesi) e spazio prima di maiuscola, cifra o elenco
FINE_FRASE = re.compile(r"(?<=[.!?])[»”\")]?\s+(?=[A-ZÀ-Ý0-9•«“\"(])")
DIDASCALIA_TABELLA = re.compile(r"(?m)^Tabella\s+\d+\.\d+")
CARATTERI_RADDOPPIATI = re.compile(r"(?:([^\s\d])\1){4,}")   # "IIMMCC==" nel testo delle figure


@dataclass(frozen=True)
class Chunk:
    id: str
    uuid: str
    documento_id: str
    documento: str
    versione_documento: str
    direttiva: int
    titolo_direttiva: str
    sezione: str
    numero_sezione: int
    pagina: int
    pagina_fine: int
    pagina_pdf: int
    pagina_pdf_fine: int
    posizione: int
    testo: str
    contiene_tabella: bool
    qualita_estrazione: str
    strategia_chunk: str
    impronta: str

    def payload(self) -> dict:
        """Payload del punto Qdrant: tutti i metadati tranne l'UUID, che è l'ID del punto."""
        dati = asdict(self)
        dati.pop("uuid")
        return dati


def uuid_punto(id_citabile: str) -> str:
    return str(uuid.uuid5(NAMESPACE_RAG, f"{DOCUMENTO_ID}|{VERSIONE_DOCUMENTO}|{id_citabile}"))


def sha256_file(percorso: Path) -> str:
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def calcola_impronta(config: Configurazione) -> str:
    """Identifica un'esecuzione: PDF, parser, esclusioni e chunking (design D9). Se uno cambia,
    i punti con l'impronta precedente diventano obsoleti e vengono rimossi dopo l'upsert."""
    esclusioni = sha256_file(config.esclusioni_path) if config.esclusioni_path.is_file() else "nessuna"
    parti = [sha256_file(config.pdf_path), f"parser={VERSIONE_PARSER}", esclusioni,
             config.chunk_strategia, str(config.chunk_dimensione), str(config.chunk_overlap)]
    if config.embedding_arricchimento != "nessuno":   # così l'impronta della baseline resta quella del §7
        parti.append(f"arricchimento={config.embedding_arricchimento}")
    return hashlib.sha256("|".join(parti).encode()).hexdigest()[:16]


# --- divisione di una sezione ---------------------------------------------------------------

def _unita(testo: str) -> list[tuple[int, int]]:
    """Frasi del testo come intervalli [inizio, fine), senza i separatori; i paragrafi chiudono sempre una frase."""
    unita = []
    for paragrafo in re.finditer(r"[^\n]+(?:\n(?!\n)[^\n]+)*", testo):
        inizio = paragrafo.start()
        for fine_frase in FINE_FRASE.finditer(paragrafo.group()):
            unita.append((inizio, paragrafo.start() + fine_frase.start()))
            inizio = paragrafo.start() + fine_frase.end()
        unita.append((inizio, paragrafo.end()))
    return [(a, b) for a, b in unita if testo[a:b].strip()]


def dividi_per_frasi(testo: str, dimensione: int, overlap: int) -> list[tuple[int, int]]:
    """Strategia "sezione": chunk di frasi intere fino a `dimensione` caratteri; ogni chunk
    successivo riparte con le ultime frasi intere del precedente, fino a `overlap` caratteri."""
    if len(testo.strip()) <= dimensione:
        return [(0, len(testo))]
    unita = _unita(testo)
    intervalli, i = [], 0
    while i < len(unita):
        j = i
        while j + 1 < len(unita) and unita[j + 1][1] - unita[i][0] <= dimensione:
            j += 1
        intervalli.append((unita[i][0], unita[j][1]))  # una frase più lunga del massimo resta intera
        if j + 1 >= len(unita):
            break
        k = j + 1  # prima frase del chunk successivo: si arretra finché l'overlap lo consente
        while k - 1 > i and unita[j][1] - unita[k - 1][0] <= overlap:
            k -= 1
        i = k
    return intervalli


def dividi_a_finestra(testo: str, dimensione: int, overlap: int) -> list[tuple[int, int]]:
    """Strategia "finestra": finestre fisse di caratteri con overlap, per i confronti (Lez. 7)."""
    passo = dimensione - overlap
    return [(a, min(a + dimensione, len(testo))) for a in range(0, max(len(testo) - overlap, 1), passo)]


# --- metadati -----------------------------------------------------------------------------

def _sovrappone(aree: list[tuple[int, int]], a: int, b: int) -> bool:
    return any(x < b and a < y for x, y in aree)


def _chunk(sezione: Sezione, titolo_direttiva: str, a: int, b: int, n: int, posizione: int,
           strategia: str, impronta: str) -> Chunk | None:
    grezzo = sezione.testo[a:b]
    a += len(grezzo) - len(grezzo.lstrip())
    b -= len(grezzo) - len(grezzo.rstrip())
    testo = sezione.testo[a:b]
    if not testo:
        return None
    id_citabile = f"d{sezione.direttiva}-s{sezione.numero}-c{n}"
    pdf_inizio, pdf_fine = sezione.pagina_pdf_di(a), sezione.pagina_pdf_di(b - 1)
    degradata = _sovrappone(sezione.aree_degradate, a, b) or CARATTERI_RADDOPPIATI.search(testo) is not None
    return Chunk(
        id=id_citabile, uuid=uuid_punto(id_citabile),
        documento_id=DOCUMENTO_ID, documento=DOCUMENTO, versione_documento=VERSIONE_DOCUMENTO,
        direttiva=sezione.direttiva, titolo_direttiva=titolo_direttiva,
        sezione=sezione.titolo, numero_sezione=sezione.numero,
        pagina=pagina_stampata(pdf_inizio), pagina_fine=pagina_stampata(pdf_fine),
        pagina_pdf=pdf_inizio, pagina_pdf_fine=pdf_fine,
        posizione=posizione, testo=testo,
        contiene_tabella=_sovrappone(sezione.aree_tabella, a, b) or DIDASCALIA_TABELLA.search(testo) is not None,
        qualita_estrazione="degradata" if degradata else "buona",
        strategia_chunk=strategia, impronta=impronta,
    )


def genera_chunk(documento: Documento, strategia: str, dimensione: int, overlap: int,
                 impronta: str) -> list[Chunk]:
    dividi = dividi_per_frasi if strategia == "sezione" else dividi_a_finestra
    chunk: list[Chunk] = []
    for direttiva in documento.direttive:
        for sezione in direttiva.sezioni:
            n = 0
            for a, b in dividi(sezione.testo, dimensione, overlap):
                c = _chunk(sezione, direttiva.titolo, a, b, n + 1, len(chunk), strategia, impronta)
                if c:
                    n += 1
                    chunk.append(c)
    return chunk
