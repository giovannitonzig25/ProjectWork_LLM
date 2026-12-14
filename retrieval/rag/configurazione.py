"""Configurazione del Retrieval letta da variabili d'ambiente (design D13).

Nessun URL, nome di modello o limite è scritto nel resto del codice: tutto passa da qui.
I percorsi relativi sono risolti rispetto alla cartella retrieval/.
"""

import os
from dataclasses import dataclass
from pathlib import Path

CARTELLA_RETRIEVAL = Path(__file__).resolve().parent.parent

STRATEGIE_CHUNK = ("sezione", "finestra")
# Testo inviato all'embedder: con titoli di direttiva e sezione davanti (default, scelto sui risultati della
# valutazione, docs/retrieval.md §8) oppure solo il chunk ("nessuno", per riprodurre la baseline del §7).
ARRICCHIMENTI = ("nessuno", "titoli")


class ConfigurazioneNonValida(Exception):
    """Una variabile d'ambiente ha un valore non utilizzabile: il messaggio la nomina."""


@dataclass(frozen=True)
class Configurazione:
    pdf_path: Path
    esclusioni_path: Path
    qdrant_url: str
    qdrant_collezione: str
    embedding_base_url: str
    embedding_api_key: str
    embedding_modello: str
    embedding_lotto: int
    prefisso_documento: str
    prefisso_domanda: str
    embedding_arricchimento: str
    chunk_strategia: str
    chunk_dimensione: int
    chunk_overlap: int
    k_default: int
    k_max: int
    testo_max: int  # solo per lo strumento MCP: caratteri massimi del testo di un passaggio


def _percorso(valore: str) -> Path:
    percorso = Path(valore)
    return percorso if percorso.is_absolute() else CARTELLA_RETRIEVAL / percorso


def _intero(ambiente: dict, nome: str, default: int, minimo: int) -> int:
    grezzo = ambiente.get(nome, "").strip() or str(default)
    try:
        valore = int(grezzo)
    except ValueError:
        raise ConfigurazioneNonValida(f"{nome} deve essere un numero intero, trovato {grezzo!r}.") from None
    if valore < minimo:
        raise ConfigurazioneNonValida(f"{nome} deve essere almeno {minimo}, trovato {valore}.")
    return valore


def carica(ambiente: dict | None = None) -> Configurazione:
    """Legge la configurazione da `ambiente` (default: os.environ) e la valida."""
    amb = os.environ if ambiente is None else ambiente
    strategia = amb.get("CHUNK_STRATEGIA", "").strip() or "sezione"
    if strategia not in STRATEGIE_CHUNK:
        raise ConfigurazioneNonValida(
            f"CHUNK_STRATEGIA deve essere uno tra {', '.join(STRATEGIE_CHUNK)}, trovato {strategia!r}."
        )
    arricchimento = amb.get("EMBEDDING_ARRICCHIMENTO", "").strip() or "titoli"
    if arricchimento not in ARRICCHIMENTI:
        raise ConfigurazioneNonValida(
            f"EMBEDDING_ARRICCHIMENTO deve essere uno tra {', '.join(ARRICCHIMENTI)}, trovato {arricchimento!r}."
        )
    dimensione = _intero(amb, "CHUNK_DIMENSIONE", 1200, 100)
    overlap = _intero(amb, "CHUNK_OVERLAP", 200, 0)
    if overlap >= dimensione:
        raise ConfigurazioneNonValida(
            f"CHUNK_OVERLAP ({overlap}) deve essere minore di CHUNK_DIMENSIONE ({dimensione})."
        )
    k_max = _intero(amb, "RICERCA_K_MAX", 10, 1)
    k_default = _intero(amb, "RICERCA_K_DEFAULT", 5, 1)
    if k_default > k_max:
        raise ConfigurazioneNonValida(f"RICERCA_K_DEFAULT ({k_default}) supera RICERCA_K_MAX ({k_max}).")
    return Configurazione(
        pdf_path=_percorso(amb.get("CREA_PDF_PATH", "").strip() or "dati/linee-guida-crea-2018.pdf"),
        esclusioni_path=_percorso(amb.get("ESCLUSIONI_PATH", "").strip() or "config/esclusioni.json"),
        qdrant_url=amb.get("QDRANT_URL", "").strip() or "http://localhost:6333",
        qdrant_collezione=amb.get("QDRANT_COLLEZIONE", "").strip() or "linee_guida_crea",
        embedding_base_url=amb.get("EMBEDDING_BASE_URL", "").strip() or "http://localhost:1234/v1",
        embedding_api_key=amb.get("EMBEDDING_API_KEY", "").strip() or "lm-studio",
        embedding_modello=amb.get("EMBEDDING_MODELLO", "").strip() or "text-embedding-nomic-embed-text-v1.5",
        embedding_lotto=_intero(amb, "EMBEDDING_LOTTO", 32, 1),
        # i prefissi possono essere vuoti di proposito (si disattivano): niente strip né default se presenti
        prefisso_documento=amb.get("EMBEDDING_PREFISSO_DOCUMENTO", "search_document: "),
        prefisso_domanda=amb.get("EMBEDDING_PREFISSO_DOMANDA", "search_query: "),
        embedding_arricchimento=arricchimento,
        chunk_strategia=strategia,
        chunk_dimensione=dimensione,
        chunk_overlap=overlap,
        k_default=k_default,
        k_max=k_max,
        testo_max=_intero(amb, "RICERCA_TESTO_MAX", 800, 100),
    )
