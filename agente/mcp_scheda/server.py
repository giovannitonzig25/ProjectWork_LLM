"""Server MCP `scheda` (trasporto stdio), change scheda-alimentare.

Espone calcola_fabbisogno e cerca_alimento delegando a strumenti.py. Li usa il ramo `scheda`
del grafo, con chiamate in ordine fisso decise dal codice. Ogni chiamata produce una riga di
log su stderr: su stdio lo stdout è del protocollo MCP.

Avvio (dalla cartella agente/):  python -m mcp_scheda.server
"""

import json
import logging
import sys
import time
from typing import Annotated, Literal

from fastmcp import FastMCP
from pydantic import Field

from mcp_prodotti.allergeni import ALLERGENI_UE
from mcp_scheda import strumenti

log = logging.getLogger("mcp_scheda")

mcp = FastMCP("scheda")


def configura_log() -> None:
    """Log su stderr, una riga per evento."""
    gestore = logging.StreamHandler(sys.stderr)
    gestore.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(gestore)
    log.setLevel(logging.INFO)


def _esegui(strumento: str, funzione, argomenti: dict) -> dict:
    """Misura la durata, trasforma gli errori imprevisti in un esito leggibile, scrive il log."""
    inizio = time.perf_counter()
    try:
        risultato = funzione(**argomenti)
    except Exception:
        log.exception("strumento=%s errore imprevisto", strumento)
        risultato = {
            "esito": strumenti.ERRORE,
            "messaggio": "Errore interno dello strumento. Riprovare più tardi.",
        }
    durata_ms = round((time.perf_counter() - inizio) * 1000)
    log.info(
        "strumento=%s argomenti=%s esito=%s durata_ms=%d",
        strumento, json.dumps(argomenti, ensure_ascii=False), risultato["esito"], durata_ms,
    )
    return risultato


@mcp.tool
def calcola_fabbisogno(
    peso_kg: Annotated[float, Field(description="Peso corporeo in kg.")],
    altezza_cm: Annotated[float, Field(description="Altezza in cm.")],
    eta: Annotated[int, Field(description="Età in anni.")],
    sesso: Annotated[Literal["m", "f"], Field(description="'m' oppure 'f'.")],
    allenamenti_settimana: Annotated[
        int, Field(description="Allenamenti a settimana (0 se l'utente non si allena)."),
    ],
    obiettivo: Annotated[
        Literal["mantenimento", "perdere_peso", "ricomposizione", "massa"],
        Field(description="Obiettivo del piano: mantenimento, perdere_peso, ricomposizione "
                          "oppure massa (aumento della massa muscolare)."),
    ],
    lavoro_fisico: Annotated[
        bool | None,
        Field(description="True se il lavoro è fisicamente impegnativo (manuale, sempre in "
                          "piedi); se non indicato vale False."),
    ] = None,
) -> dict:
    """Calcola, in modo deterministico, il fabbisogno giornaliero di un adulto sano con la
    tabella di riferimento del gruppo (config/fabbisogno.json): valore centrale della cella per
    sesso, peso e altezza, correzione per età, correzione per lo stile di vita (livello deciso
    dal codice da allenamenti a settimana e lavoro fisico) e correzione per l'obiettivo.
    Restituisce BMI, `calcolo` (cella, intervallo, valore base, correzione per età),
    `livello_attivita`, `obiettivo`, fabbisogno, grammi di proteine, grassi e carboidrati
    secondo l'obiettivo, kcal di ogni pasto, avvisi e fonte.
    Campo `esito`: ok | escluso (età, BMI, peso e altezza fuori tabella oppure obiettivo non
    adatto: rinviare al medico, nessun fabbisogno) | errore (valore non valido, vedi
    `messaggio`).
    """
    return _esegui("calcola_fabbisogno", strumenti.calcola_fabbisogno, {
        "peso_kg": peso_kg, "altezza_cm": altezza_cm, "eta": eta, "sesso": sesso,
        "allenamenti_settimana": allenamenti_settimana, "obiettivo": obiettivo,
        "lavoro_fisico": lavoro_fisico,
    })


DESCRIZIONE_ALIMENTO = f"""Cerca alimenti generici (pasta, riso, legumi, carne, pesce, verdura, frutta...) nella tabella
dell'assistente, con valori per 100 g dalle Tabelle di composizione degli alimenti CREA.

Indicare `nome` oppure `gruppo`. Con `allergeni_da_escludere` gli alimenti che li contengono
non vengono restituiti. Nomi validi degli allergeni: {", ".join(ALLERGENI_UE)}.
Per ogni alimento: nome, gruppo, stato (crudo, secco...), valori per 100 g (energia_kcal,
proteine, carboidrati, grassi, fibre), porzione_g, frequenza_settimanale, allergeni, fonte.
Campo `esito`: ok | nessun_risultato (lista vuota) | errore (vedi `messaggio`)."""


@mcp.tool(description=DESCRIZIONE_ALIMENTO)
def cerca_alimento(
    nome: Annotated[str | None, Field(description="Parole del nome, es. 'riso integrale'.")] = None,
    gruppo: Annotated[
        str | None,
        Field(description="cereali, legumi, carne, pesce, uova, latticini, verdura, frutta, condimenti."),
    ] = None,
    allergeni_da_escludere: Annotated[
        list[str] | None, Field(description="Allergeni dichiarati, con i nomi italiani UE."),
    ] = None,
) -> dict:
    return _esegui("cerca_alimento", strumenti.cerca_alimento, {
        "nome": nome, "gruppo": gruppo, "allergeni_da_escludere": allergeni_da_escludere,
    })


if __name__ == "__main__":
    configura_log()
    mcp.run(transport="stdio", show_banner=False)
