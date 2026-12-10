"""Tabella degli alimenti generici per la scheda (change scheda-alimentare).

I valori per 100 g vengono dalle Tabelle di composizione degli alimenti CREA e sono scritti
a mano in config/alimenti.json. Il caricamento li valida: una voce incompleta o con kcal
incoerenti con i macronutrienti blocca l'avvio, con un messaggio che la nomina.
L'esclusione degli allergeni è deterministica, sul campo `allergeni` della voce.
"""

import json
import os
from pathlib import Path

from mcp_prodotti.allergeni import ALLERGENI_UE, nomi_non_riconosciuti, normalizza
from mcp_prodotti.strumenti import parole_ricerca

CARTELLA_AGENTE = Path(__file__).resolve().parent.parent

OK = "ok"
NESSUN_RISULTATO = "nessun_risultato"
ERRORE = "errore"

VALORI = ("energia_kcal", "proteine", "carboidrati", "grassi", "fibre")
CAMPI = ("nome", "gruppo", "stato", "valori_100g", "porzione_g", "frequenza_settimanale",
         "allergeni", "fonte")


class TabellaNonValida(Exception):
    """La tabella non si legge o una voce non è valida: il messaggio nomina la voce."""


def percorso_predefinito() -> Path:
    percorso = Path(os.environ.get("ALIMENTI_PATH", "config/alimenti.json"))
    return percorso if percorso.is_absolute() else CARTELLA_AGENTE / percorso


def _numero(valore) -> bool:
    return isinstance(valore, (int, float)) and not isinstance(valore, bool) and valore >= 0


def _valida_voce(voce: dict, gruppi: list[str], tolleranza: dict) -> None:
    nome = voce.get("nome") or "(senza nome)"
    # frequenza_settimanale è facoltativa: viene dalle Linee guida, non dalle Tabelle CREA
    mancanti = [c for c in CAMPI if c not in voce
                or (voce[c] is None and c != "frequenza_settimanale")]
    valori = voce.get("valori_100g") or {}
    mancanti += [v for v in VALORI if not _numero(valori.get(v))]
    for campo in ("porzione_g", "frequenza_settimanale"):
        if voce.get(campo) is not None and not _numero(voce[campo]):
            mancanti.append(campo)
    if mancanti:
        raise TabellaNonValida(f"alimento '{nome}': campi mancanti o non numerici: "
                               f"{', '.join(dict.fromkeys(mancanti))}")
    if voce["gruppo"] not in gruppi:
        raise TabellaNonValida(f"alimento '{nome}': gruppo '{voce['gruppo']}' sconosciuto "
                               f"(validi: {', '.join(gruppi)})")
    if sconosciuti := nomi_non_riconosciuti(voce["allergeni"]):
        raise TabellaNonValida(f"alimento '{nome}': allergeni non tra i 14 UE: "
                               f"{', '.join(sconosciuti)}")
    stimate = 4 * valori["proteine"] + 4 * valori["carboidrati"] + 9 * valori["grassi"]
    margine = max(tolleranza["assoluta"], tolleranza["relativa"] * valori["energia_kcal"])
    if abs(valori["energia_kcal"] - stimate) > margine:
        raise TabellaNonValida(
            f"alimento '{nome}': {valori['energia_kcal']} kcal per 100 g, ma dai "
            f"macronutrienti risultano circa {stimate:.0f} kcal: controllare i valori")


def carica(percorso: Path | str | None, gruppi: list[str], tolleranza: dict) -> list[dict]:
    """Legge e valida la tabella. Solleva TabellaNonValida al primo problema."""
    percorso = Path(percorso) if percorso else percorso_predefinito()
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
        voci = dati["alimenti"]
    except (OSError, ValueError, KeyError, TypeError) as errore:
        raise TabellaNonValida(f"tabella degli alimenti illeggibile ({percorso}): {errore}") \
            from None
    for voce in voci:
        _valida_voce(voce, gruppi, tolleranza)
    return voci


def _corrisponde(voce: dict, parole: list[str]) -> bool:
    """Come cerca_prodotto: ogni parola della ricerca compare nel nome."""
    testo = normalizza(voce["nome"].replace("'", " "))
    return all(parola in testo for parola in parole)


def cerca_alimento(tabella: list[dict], gruppi: list[str], nome: str | None = None,
                   gruppo: str | None = None,
                   allergeni_da_escludere: list[str] | None = None) -> dict:
    """Alimenti per nome o gruppo, senza quelli che contengono gli allergeni indicati."""
    nome = (nome or "").strip()
    gruppo = normalizza(gruppo or "") or None
    esclusi = allergeni_da_escludere or []
    if not nome and not gruppo:
        return {"esito": ERRORE, "messaggio": (
            "Indicare 'nome' oppure 'gruppo'. Gruppi validi: " + ", ".join(gruppi) + ".")}
    if gruppo and gruppo not in gruppi:
        return {"esito": ERRORE, "messaggio": (
            f"Gruppo '{gruppo}' inesistente. Gruppi validi: {', '.join(gruppi)}.")}
    if sconosciuti := nomi_non_riconosciuti(esclusi):
        return {"esito": ERRORE, "messaggio": (
            f"Allergeni non riconosciuti: {', '.join(sconosciuti)}. "
            f"Nomi validi: {', '.join(ALLERGENI_UE)}.")}

    esclusi = {normalizza(a) for a in esclusi}
    parole = parole_ricerca(nome) if nome else []
    trovati = [
        v for v in tabella
        if (gruppo is None or v["gruppo"] == gruppo)
        and (not parole or _corrisponde(v, parole))
        and not esclusi & {normalizza(a) for a in v["allergeni"]}
    ]
    if not trovati:
        return {"esito": NESSUN_RISULTATO, "alimenti": [], "messaggio": (
            "Nessun alimento della tabella corrisponde alla ricerca"
            + (" senza gli allergeni indicati." if esclusi else "."))}
    return {"esito": OK, "messaggio": f"Trovati {len(trovati)} alimenti.", "alimenti": trovati}
