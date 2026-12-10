"""Server MCP `prodotti` (trasporto stdio), design D9.

Espone cerca_prodotto e verifica_allergeni delegando a strumenti.py.
Ogni chiamata produce una riga di log su stderr: su stdio lo stdout è del protocollo MCP.

Avvio (dalla cartella agente/):  python -m mcp_prodotti.server
"""

import json
import logging
import sys
import time
from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from mcp_prodotti import strumenti
from mcp_prodotti.allergeni import ALLERGENI_UE

log = logging.getLogger("mcp_prodotti")

mcp = FastMCP("prodotti")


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
def cerca_prodotto(
    nome: Annotated[
        str | None,
        Field(description="Parole del nome o della marca del prodotto, es. 'yogurt greco'."),
    ] = None,
    codice_a_barre: Annotated[
        str | None, Field(description="Codice a barre EAN, solo cifre (da 8 a 14).")
    ] = None,
    categoria: Annotated[
        str | None,
        Field(description="Filtro facoltativo: biscotti, cereali, yogurt oppure bevande."),
    ] = None,
) -> dict:
    """Cerca prodotti alimentari nel catalogo locale (dati Open Food Facts).

    Indicare esattamente uno tra `nome` e `codice_a_barre`. Restituisce per ogni prodotto
    codice a barre, nome, marca, categoria, Nutri-Score e valori per 100 g (energia in kcal,
    grassi, zuccheri, sale, proteine; null se il dato manca).
    Campo `esito`: ok | nessun_risultato (lista vuota) | troppi_risultati (non scegliere:
    elencare i `candidati` e chiedere all'utente quale intende) | errore (vedi `messaggio`).
    """
    return _esegui(
        "cerca_prodotto",
        strumenti.cerca_prodotto,
        {"nome": nome, "codice_a_barre": codice_a_barre, "categoria": categoria},
    )


DESCRIZIONE_VERIFICA = f"""Verifica, in modo deterministico, gli allergeni dichiarati dall'utente su un prodotto.

Serve il codice a barre: se l'utente nomina il prodotto senza codice, ricavalo prima con
`cerca_prodotto` (per nome); non chiederlo all'utente.

Nomi validi degli allergeni: {", ".join(ALLERGENI_UE)}.
Per ogni allergene l'esito è: presente (in allergens_tags) | tracce (in traces_tags) |
assente | non verificabile (dati del prodotto incompleti), con il campo da cui deriva.
Campo `esito`: ok | nessun_risultato (prodotto inesistente) | errore (vedi `messaggio`)."""


# La descrizione elenca i nomi validi presi dalla tabella, così restano allineati.
@mcp.tool(description=DESCRIZIONE_VERIFICA)
def verifica_allergeni(
    codice_a_barre: Annotated[
        str, Field(description="Codice a barre del prodotto, solo cifre (da 8 a 14).")
    ],
    allergeni: Annotated[
        list[str],
        Field(description="Allergeni dichiarati dall'utente, con i nomi italiani UE della descrizione."),
    ],
) -> dict:
    return _esegui(
        "verifica_allergeni",
        strumenti.verifica_allergeni,
        {"codice_a_barre": codice_a_barre, "allergeni": allergeni},
    )


if __name__ == "__main__":
    configura_log()
    mcp.run(transport="stdio", show_banner=False)
