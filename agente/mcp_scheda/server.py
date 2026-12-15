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
    attivita: Annotated[
        str, Field(description="Livello di attività fisica: sedentaria, moderata oppure attiva."),
    ],
    si_allena: Annotated[
        bool | None,
        Field(description="True se l'utente dice di allenarsi regolarmente (palestra, sport)."),
    ] = None,
    massa_grassa_percentuale: Annotated[
        float | None, Field(description="Massa grassa dichiarata, in % del peso (circa).")
    ] = None,
    massa_grassa_kg: Annotated[
        float | None, Field(description="Massa grassa dichiarata, in kg (circa).")
    ] = None,
    massa_magra_kg: Annotated[
        float | None, Field(description="Massa magra dichiarata, in kg (circa).")
    ] = None,
) -> dict:
    """Calcola, in modo deterministico, il fabbisogno giornaliero di un adulto sano per il
    mantenimento del peso: BMI, dispendio a riposo, fabbisogno (livelli di attività LARN),
    grammi di proteine, grassi e carboidrati e kcal di ogni pasto.
    Il dispendio a riposo usa Mifflin-St Jeor sul peso; con la massa grassa dichiarata (in %,
    in kg o come massa magra), o stimata per chi si allena, usa Katch-McArdle sulla massa magra
    e il campo `composizione` riporta percentuale, massa magra e origine (dichiarata | stimata).
    Campo `esito`: ok | escluso (età, BMI o massa grassa fuori dai limiti: rinviare al medico,
    nessun fabbisogno) | errore (valore non valido, vedi `messaggio`).
    """
    return _esegui("calcola_fabbisogno", strumenti.calcola_fabbisogno, {
        "peso_kg": peso_kg, "altezza_cm": altezza_cm, "eta": eta, "sesso": sesso,
        "attivita": attivita, "si_allena": si_allena,
        "massa_grassa_percentuale": massa_grassa_percentuale,
        "massa_grassa_kg": massa_grassa_kg, "massa_magra_kg": massa_magra_kg,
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
