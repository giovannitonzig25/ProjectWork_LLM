"""Calcolo deterministico del fabbisogno per la scheda alimentare (change scheda-alimentare).

Funzioni pure: nessun numero della scheda è calcolato dal modello. I parametri (livelli di
attività, percentuali dei pasti, soglie) stanno in config/ripartizione.json, con le fonti.

Le kcal stanno sempre sotto la chiave `energia_kcal` e i grammi dei macronutrienti sotto
`proteine`, `grassi`, `carboidrati`: sono le chiavi che il controllo dei valori (D23)
abbina ai nutrienti scritti nella risposta.
"""

import json
import os
from pathlib import Path

CARTELLA_AGENTE = Path(__file__).resolve().parent.parent

OK = "ok"
ESCLUSO = "escluso"
ERRORE = "errore"

RINVIO = "Per un piano alimentare in questo caso è opportuno rivolgersi a un medico o a un dietista."


def percorso_parametri() -> Path:
    percorso = Path(os.environ.get("RIPARTIZIONE_PATH", "config/ripartizione.json"))
    return percorso if percorso.is_absolute() else CARTELLA_AGENTE / percorso


def carica_parametri() -> dict:
    return json.loads(percorso_parametri().read_text(encoding="utf-8"))


def _errore(messaggio: str) -> dict:
    return {"esito": ERRORE, "messaggio": messaggio}


def _valida(parametri: dict, peso_kg, altezza_cm, eta, sesso, attivita) -> dict | None:
    """Errore leggibile se un valore non è valido, altrimenti None."""
    nomi = {"peso_kg": "peso (kg)", "altezza_cm": "altezza (cm)", "eta": "età (anni)"}
    valori = {"peso_kg": peso_kg, "altezza_cm": altezza_cm, "eta": eta}
    for campo, (minimo, massimo) in parametri["intervalli_plausibili"].items():
        valore = valori[campo]
        if not isinstance(valore, (int, float)) or isinstance(valore, bool) \
                or not minimo <= valore <= massimo:
            return _errore(f"Valore non plausibile per {nomi[campo]}: {valore}. "
                           f"Indicare un valore tra {minimo} e {massimo}.")
    if sesso not in ("m", "f"):
        return _errore(f"Sesso non valido: '{sesso}'. Valori ammessi: 'm' oppure 'f'.")
    livelli = parametri["livelli_attivita"]
    if attivita not in livelli:
        return _errore(f"Livello di attività sconosciuto: '{attivita}'. "
                       f"Valori ammessi: {', '.join(livelli)}.")
    return None


def bmi(peso_kg: float, altezza_cm: float) -> float:
    return round(peso_kg / (altezza_cm / 100) ** 2, 1)


def dispendio_a_riposo(peso_kg: float, altezza_cm: float, eta: float, sesso: str) -> float:
    """Mifflin-St Jeor (1990): +5 per gli uomini, -161 per le donne."""
    costante = 5 if sesso == "m" else -161
    return round(10 * peso_kg + 6.25 * altezza_cm - 5 * eta + costante, 1)


def _pasti(parametri: dict, fabbisogno: int) -> dict:
    """kcal di ogni pasto; l'ultimo prende il resto, così la somma è esatta."""
    nomi = list(parametri["pasti"])
    pasti = {n: {"percentuale": parametri["pasti"][n],
                 "energia_kcal": round(fabbisogno * parametri["pasti"][n] / 100)}
             for n in nomi[:-1]}
    assegnate = sum(p["energia_kcal"] for p in pasti.values())
    pasti[nomi[-1]] = {"percentuale": parametri["pasti"][nomi[-1]],
                       "energia_kcal": fabbisogno - assegnate}
    return pasti


def calcola_fabbisogno(parametri: dict, peso_kg, altezza_cm, eta, sesso, attivita) -> dict:
    sesso = (sesso or "").strip().lower()
    attivita = (attivita or "").strip().lower()
    if errore := _valida(parametri, peso_kg, altezza_cm, eta, sesso, attivita):
        return errore

    indice = bmi(peso_kg, altezza_cm)
    if eta < parametri["eta_minima"]:
        return {"esito": ESCLUSO, "messaggio": (
            f"La scheda è pensata solo per adulti (almeno {parametri['eta_minima']} anni). "
            + RINVIO)}
    if not parametri["bmi_minimo"] <= indice < parametri["bmi_massimo"]:
        return {"esito": ESCLUSO, "bmi": indice, "messaggio": (
            f"Con un BMI di {indice} (fuori dall'intervallo {parametri['bmi_minimo']}–"
            f"{parametri['bmi_massimo']}) una scheda di mantenimento non è adatta. " + RINVIO)}

    riposo = dispendio_a_riposo(peso_kg, altezza_cm, eta, sesso)
    laf = parametri["livelli_attivita"][attivita]
    fabbisogno = round(riposo * laf)
    # quota dell'energia, mai sotto il minimo LARN per kg di peso
    proteine = max(round(parametri["proteine_g_per_kg"] * peso_kg),
                   round(fabbisogno * parametri["proteine_percentuale"] / 100 / 4))
    grassi = round(fabbisogno * parametri["grassi_percentuale"] / 100 / 9)
    carboidrati = round((fabbisogno - 4 * proteine - 9 * grassi) / 4)
    perc_carboidrati = round(4 * carboidrati / fabbisogno * 100)

    avvisi = []
    if not parametri["carboidrati_percentuale_min"] <= perc_carboidrati \
            <= parametri["carboidrati_percentuale_max"]:
        avvisi.append(
            f"I carboidrati risultano il {perc_carboidrati}% dell'energia, fuori dall'intervallo "
            f"{parametri['carboidrati_percentuale_min']}–{parametri['carboidrati_percentuale_max']}% "
            "dei LARN.")

    return {
        "esito": OK,
        "messaggio": "Fabbisogno calcolato per il mantenimento del peso.",
        "bmi": indice,
        "dispendio_a_riposo": {"energia_kcal": riposo},
        "livello_attivita": laf,
        "fabbisogno": {"energia_kcal": fabbisogno},
        "macronutrienti": {
            "proteine": proteine, "grassi": grassi, "carboidrati": carboidrati,
            "carboidrati_percentuale": perc_carboidrati,
            "grassi_percentuale": parametri["grassi_percentuale"],
        },
        "pasti": _pasti(parametri, fabbisogno),
        "avvisi": avvisi,
    }
