"""Configurazione dell'agente letta da variabili d'ambiente (nessun valore nel codice).

I percorsi relativi sono risolti rispetto alla cartella agente/.
"""

import os
from dataclasses import dataclass
from pathlib import Path

CARTELLA_AGENTE = Path(__file__).resolve().parent.parent


class ConfigurazioneMancante(Exception):
    """Manca una variabile obbligatoria: il messaggio la nomina."""


def _percorso(valore: str) -> Path:
    percorso = Path(valore)
    return percorso if percorso.is_absolute() else CARTELLA_AGENTE / percorso


@dataclass(frozen=True)
class Configurazione:
    llm_base_url: str
    llm_api_key: str
    llm_modello: str
    llm_temperatura: float
    llm_timeout: float                 # secondi per una singola chiamata al modello
    turno_timeout: float               # secondi per l'intero turno (router + modello + strumenti)
    health_timeout: float              # secondi per il controllo del modello in /health
    llm_reasoning: str | None          # reasoning_effort del modello dell'agente
    llm_reasoning_router: str | None   # reasoning_effort del router (default: come l'agente)
    max_passi: int
    mcp_config: Path
    ambito_path: Path
    nome_strumento_ricerca: str
    strumenti_scheda: frozenset[str]   # usati solo dal ramo scheda, non legati al modello
    scheda_max_chiamate: int           # tetto delle chiamate agli strumenti nel ramo scheda
    ripartizione_path: Path            # parametri e composizione dei pasti della scheda

    def testo_ambito(self) -> str:
        return self.ambito_path.read_text(encoding="utf-8")


def carica(richiedi_modello: bool = True) -> Configurazione:
    """Legge la configurazione. Se richiesto, LLM_MODELLO è obbligatorio."""
    modello = os.environ.get("LLM_MODELLO", "").strip()
    if richiedi_modello and not modello:
        raise ConfigurazioneMancante(
            "Modello non configurato: impostare la variabile LLM_MODELLO "
            "(es. qwen3.5-4b oppure google/gemma-4-e2b)."
        )
    # vuoto = parametro non inviato; "none" spegne il ragionamento (Lez. 8 p.16)
    reasoning = os.environ.get("LLM_REASONING", "").strip() or None
    return Configurazione(
        llm_base_url=os.environ.get("LLM_BASE_URL", "http://localhost:1234/v1"),
        llm_api_key=os.environ.get("LLM_API_KEY", "lm-studio"),
        llm_modello=modello,
        llm_temperatura=float(os.environ.get("LLM_TEMPERATURA", "0")),
        llm_timeout=float(os.environ.get("LLM_TIMEOUT", "300")),
        turno_timeout=float(os.environ.get("TURNO_TIMEOUT", "600")),
        health_timeout=float(os.environ.get("HEALTH_TIMEOUT", "5")),
        llm_reasoning=reasoning,
        llm_reasoning_router=os.environ.get("LLM_REASONING_ROUTER", "").strip() or reasoning,
        max_passi=int(os.environ.get("MAX_PASSI", "5")),
        mcp_config=_percorso(os.environ.get("MCP_CONFIG", "config/mcp_server.json")),
        ambito_path=_percorso(os.environ.get("AMBITO_PATH", "config/ambito.txt")),
        nome_strumento_ricerca=os.environ.get("NOME_STRUMENTO_RICERCA", "cerca_linee_guida"),
        strumenti_scheda=frozenset(
            n.strip() for n in os.environ.get(
                "STRUMENTI_SCHEDA", "calcola_fabbisogno,cerca_alimento").split(",") if n.strip()
        ),
        scheda_max_chiamate=int(os.environ.get("SCHEDA_MAX_CHIAMATE", "40")),
        ripartizione_path=_percorso(os.environ.get("RIPARTIZIONE_PATH", "config/ripartizione.json")),
    )
