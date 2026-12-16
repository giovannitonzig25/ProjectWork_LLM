"""Logica degli strumenti della scheda (change scheda-alimentare).

Come mcp_prodotti/strumenti.py: restituiscono sempre un dict con `esito` e `messaggio`, mai
eccezioni per i casi previsti. Parametri e tabella si rileggono a ogni chiamata (sono file
piccoli): una tabella non valida rende non disponibile solo `cerca_alimento`, il server resta
avviato e gli altri strumenti dell'agente continuano a funzionare.
"""

from mcp_scheda import alimenti, calcolo

ERRORE = "errore"


def _parametri() -> dict | None:
    try:
        return calcolo.carica_parametri()
    except (OSError, ValueError):
        return None


MSG_PARAMETRI = "I parametri della scheda non sono disponibili (config/ripartizione.json)."
MSG_TABELLA = ("La tabella del fabbisogno non è disponibile (config/fabbisogno.json).")


def calcola_fabbisogno(peso_kg: float, altezza_cm: float, eta: int, sesso: str,
                       allenamenti_settimana: int, obiettivo: str,
                       lavoro_fisico: bool | None = None) -> dict:
    parametri = _parametri()
    if parametri is None:
        return {"esito": ERRORE, "messaggio": MSG_PARAMETRI}
    try:
        tabella = calcolo.carica_tabella()
    except (OSError, ValueError):
        return {"esito": ERRORE, "messaggio": MSG_TABELLA}
    return calcolo.calcola_fabbisogno(parametri, tabella, peso_kg, altezza_cm, eta, sesso,
                                      allenamenti_settimana, obiettivo, lavoro_fisico)


def cerca_alimento(nome: str | None = None, gruppo: str | None = None,
                   allergeni_da_escludere: list[str] | None = None) -> dict:
    parametri = _parametri()
    if parametri is None:
        return {"esito": ERRORE, "messaggio": MSG_PARAMETRI}
    gruppi = parametri["gruppi_alimenti"]
    try:
        tabella = alimenti.carica(None, gruppi, parametri["tolleranza_kcal_tabella"])
    except alimenti.TabellaNonValida as errore:
        return {"esito": ERRORE,
                "messaggio": f"La tabella degli alimenti non è disponibile: {errore}."}
    return alimenti.cerca_alimento(tabella, gruppi, nome, gruppo, allergeni_da_escludere)
