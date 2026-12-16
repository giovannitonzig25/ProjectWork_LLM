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
# Modalità di ricerca (change rag-advanced-retrieval, D1): "base" è la ricerca vettoriale di prima, senza
# modello generativo; le altre aggiungono riscrittura della domanda, reranking listwise o entrambi.
MODALITA = ("base", "riscrittura", "reranking", "entrambe")
MODELLO_GENERATIVO_DEFAULT = "google/gemma-4-e4b"  # lo stesso dell'agente
# Soglie sulla similarità coseno (change rag-soglie-affidabilita, D5), calibrate il 15/12/2026 con il criterio
# D6 (python -m rag.calibrazione, docs/retrieval.md §11). La bassa è vincolata dalla fonte del girovita con
# filtro (0.706), la alta dalla domanda senza risposta sugli insetti (0.751). Valgono per nomic-embed v1.5 con
# arricchimento "titoli" in modalità base: chi cambia modello, prefissi o arricchimento le ricalibra.
SOGLIA_BASSA_DEFAULT = 0.70
SOGLIA_ALTA_DEFAULT = 0.76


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
    # ricerca avanzata (D10): modalità e modello generativo locale
    modalita: str
    candidati: int               # candidati per ricerca vettoriale nelle modalità avanzate (effettivi: almeno k)
    riscrittura_max_query: int   # query usate, originale compresa
    rerank_max_candidati: int
    rerank_testo_max: int        # caratteri di ogni candidato nel prompt del reranking
    llm_base_url: str
    llm_api_key: str
    llm_modello: str
    llm_timeout: int             # secondi
    llm_reasoning: str | None    # None = parametro reasoning_effort non inviato
    # soglie sul punteggio (D5): sotto la bassa il passaggio è escluso, sotto la alta è "media"; 0 e 0 = nessuna soglia
    soglia_bassa: float
    soglia_alta: float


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


def _soglia(ambiente: dict, nome: str, default: float) -> float:
    """Decimale tra 0 e 1, con il punto come separatore (la virgola ha un messaggio dedicato)."""
    grezzo = ambiente.get(nome, "").strip()
    if not grezzo:
        return default
    if "," in grezzo:
        raise ConfigurazioneNonValida(
            f"{nome} usa la virgola ({grezzo!r}): scrivi il decimale con il punto, ad esempio 0.70."
        )
    try:
        valore = float(grezzo)
    except ValueError:
        raise ConfigurazioneNonValida(f"{nome} deve essere un numero decimale tra 0 e 1, trovato {grezzo!r}.") from None
    if not 0 <= valore <= 1:  # falso anche per nan
        raise ConfigurazioneNonValida(f"{nome} deve essere tra 0 e 1, trovato {grezzo!r}.")
    return valore


def formatta_soglia(valore: float) -> str:
    """Soglia leggibile nei messaggi e nei nomi dei file: due decimali (0.70), di più solo se servono (0.705)."""
    return f"{valore:.2f}" if round(valore, 2) == valore else f"{valore:g}"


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
    modalita = amb.get("RICERCA_MODALITA", "").strip() or "base"
    if modalita not in MODALITA:
        raise ConfigurazioneNonValida(
            f"RICERCA_MODALITA deve essere uno tra {', '.join(MODALITA)}, trovato {modalita!r}."
        )
    soglia_bassa = _soglia(amb, "RICERCA_SOGLIA_BASSA", SOGLIA_BASSA_DEFAULT)
    soglia_alta = _soglia(amb, "RICERCA_SOGLIA_ALTA", SOGLIA_ALTA_DEFAULT)
    if soglia_bassa > soglia_alta:
        raise ConfigurazioneNonValida(
            f"RICERCA_SOGLIA_BASSA ({soglia_bassa}) deve essere minore o uguale a RICERCA_SOGLIA_ALTA ({soglia_alta})."
        )
    embedding_base_url = amb.get("EMBEDDING_BASE_URL", "").strip() or "http://localhost:1234/v1"
    # come LLM_REASONING dell'agente: assente -> "none", presente ma vuota -> parametro non inviato
    reasoning = amb.get("RICERCA_LLM_REASONING", "none").strip() or None
    return Configurazione(
        pdf_path=_percorso(amb.get("CREA_PDF_PATH", "").strip() or "dati/linee-guida-crea-2018.pdf"),
        esclusioni_path=_percorso(amb.get("ESCLUSIONI_PATH", "").strip() or "config/esclusioni.json"),
        qdrant_url=amb.get("QDRANT_URL", "").strip() or "http://localhost:6333",
        qdrant_collezione=amb.get("QDRANT_COLLEZIONE", "").strip() or "linee_guida_crea",
        embedding_base_url=embedding_base_url,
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
        # validate in tutte le modalità: una configurazione sbagliata emerge subito, anche in base
        modalita=modalita,
        candidati=_intero(amb, "RICERCA_CANDIDATI", 15, 1),
        riscrittura_max_query=_intero(amb, "RISCRITTURA_MAX_QUERY", 3, 1),
        rerank_max_candidati=_intero(amb, "RERANK_MAX_CANDIDATI", 10, 1),
        rerank_testo_max=_intero(amb, "RERANK_TESTO_MAX", 800, 100),
        llm_base_url=amb.get("RICERCA_LLM_BASE_URL", "").strip() or embedding_base_url,
        llm_api_key=amb.get("RICERCA_LLM_API_KEY", "").strip() or "lm-studio",
        # nel container dell'agente basta LLM_MODELLO: stesso modello, configurato una volta
        llm_modello=(amb.get("RICERCA_LLM_MODELLO", "").strip() or amb.get("LLM_MODELLO", "").strip()
                     or MODELLO_GENERATIVO_DEFAULT),
        llm_timeout=_intero(amb, "RICERCA_LLM_TIMEOUT", 120, 1),
        llm_reasoning=reasoning,
        soglia_bassa=soglia_bassa,
        soglia_alta=soglia_alta,
    )
