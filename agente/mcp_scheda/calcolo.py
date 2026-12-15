"""Calcolo deterministico del fabbisogno per la scheda alimentare (change scheda-alimentare).

Funzioni pure: nessun numero della scheda è calcolato dal modello. Con la massa grassa
dichiarata, o stimata per chi si allena, il dispendio a riposo viene dalla massa magra
(Katch-McArdle) e l'esclusione guarda la massa grassa invece del solo BMI. I parametri (livelli di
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


def dispendio_da_massa_magra(parametri: dict, massa_magra_kg: float) -> float:
    """Katch-McArdle: costante + coefficiente x massa magra (kg)."""
    km = parametri["composizione_corporea"]["katch_mcardle"]
    return round(km["costante"] + km["coefficiente"] * massa_magra_kg, 1)


def _numero(valore) -> bool:
    return isinstance(valore, (int, float)) and not isinstance(valore, bool)


def composizione_corporea(parametri: dict, peso_kg, sesso, si_allena=None,
                          massa_grassa_percentuale=None, massa_grassa_kg=None,
                          massa_magra_kg=None) -> tuple[dict | None, dict | None]:
    """(composizione, errore). La percentuale di massa grassa viene, in ordine, da quella
    dichiarata, dai kg di massa grassa, dalla massa magra; se l'utente non dichiara nulla ma si
    allena, dal default della configurazione (origine «stimata»). Senza nessuno dei due casi la
    composizione è None e il calcolo resta quello sul peso totale."""
    cc = parametri["composizione_corporea"]
    dichiarati = {"massa grassa (%)": massa_grassa_percentuale,
                  "massa grassa (kg)": massa_grassa_kg, "massa magra (kg)": massa_magra_kg}
    for nome, valore in dichiarati.items():
        if valore is not None and (not _numero(valore) or valore <= 0):
            return None, _errore(f"Valore non valido per la {nome}: {valore}. "
                                 "Indicare un numero positivo, oppure ometterlo.")
    origine = "dichiarata"
    if massa_grassa_percentuale is not None:
        percentuale = massa_grassa_percentuale
    elif massa_grassa_kg is not None:
        percentuale = massa_grassa_kg / peso_kg * 100
    elif massa_magra_kg is not None:
        percentuale = (peso_kg - massa_magra_kg) / peso_kg * 100
    elif si_allena:
        percentuale, origine = cc["default_percentuale"][sesso], "stimata"
    else:
        return None, None
    percentuale = round(percentuale, 1)
    minimo, massimo = cc["intervallo_percentuale"]
    if not minimo <= percentuale <= massimo:
        return None, _errore(
            f"Valore non plausibile per la massa grassa: {percentuale}% del peso. Indicare una "
            f"percentuale tra {minimo} e {massimo}, oppure i kg di massa grassa o di massa magra "
            "coerenti con il peso.")
    return {"massa_grassa_percentuale": percentuale,
            "massa_magra_kg": round(peso_kg * (1 - percentuale / 100), 1),
            "origine": origine}, None


AVVISO_STIMATA = (
    "Composizione corporea stimata per chi si allena (massa grassa {percentuale}%): per un "
    "calcolo più preciso indica la tua percentuale di massa grassa, misurata ad esempio con "
    "bioimpedenza o plicometria.")


def _esclusione(parametri: dict, indice: float, sesso: str, composizione: dict | None) -> str | None:
    """Motivo dell'esclusione per BMI o massa grassa, oppure None."""
    minimo, massimo = parametri["bmi_minimo"], parametri["bmi_massimo"]
    if indice < minimo or (composizione is None and indice >= massimo):
        return (f"Con un BMI di {indice} (fuori dall'intervallo {minimo}–{massimo}) una scheda "
                "di mantenimento non è adatta. ")
    if composizione is None:
        return None
    cc = parametri["composizione_corporea"]
    percentuale, soglia = composizione["massa_grassa_percentuale"], cc["soglia_obesita"][sesso]
    if percentuale >= soglia:
        return (f"Con una massa grassa del {percentuale}% (dal {soglia}% si parla di obesità "
                "secondo le fasce dell'American Council on Exercise) una scheda di mantenimento "
                "non è adatta. ")
    if composizione["origine"] == "stimata" and indice >= cc["bmi_tetto_stimata"]:
        return (f"Con un BMI di {indice} la sola stima della massa grassa non basta per una "
                "scheda di mantenimento: indica la tua massa grassa misurata (bioimpedenza o "
                "plicometria). ")
    return None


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


def calcola_fabbisogno(parametri: dict, peso_kg, altezza_cm, eta, sesso, attivita,
                       si_allena=None, massa_grassa_percentuale=None, massa_grassa_kg=None,
                       massa_magra_kg=None) -> dict:
    sesso = (sesso or "").strip().lower()
    attivita = (attivita or "").strip().lower()
    if errore := _valida(parametri, peso_kg, altezza_cm, eta, sesso, attivita):
        return errore
    composizione, errore = composizione_corporea(
        parametri, peso_kg, sesso, si_allena, massa_grassa_percentuale, massa_grassa_kg,
        massa_magra_kg)
    if errore:
        return errore

    indice = bmi(peso_kg, altezza_cm)
    if eta < parametri["eta_minima"]:
        return {"esito": ESCLUSO, "messaggio": (
            f"La scheda è pensata solo per adulti (almeno {parametri['eta_minima']} anni). "
            + RINVIO)}
    if motivo := _esclusione(parametri, indice, sesso, composizione):
        return {"esito": ESCLUSO, "bmi": indice, "messaggio": motivo + RINVIO}

    if composizione:
        riposo = dispendio_da_massa_magra(parametri, composizione["massa_magra_kg"])
        formula = "Katch-McArdle (massa magra)"
    else:
        riposo = dispendio_a_riposo(peso_kg, altezza_cm, eta, sesso)
        formula = "Mifflin-St Jeor"
    laf = parametri["livelli_attivita"][attivita]
    fabbisogno = round(riposo * laf)
    # quota dell'energia, mai sotto il minimo LARN per kg di peso
    proteine = max(round(parametri["proteine_g_per_kg"] * peso_kg),
                   round(fabbisogno * parametri["proteine_percentuale"] / 100 / 4))
    grassi = round(fabbisogno * parametri["grassi_percentuale"] / 100 / 9)
    carboidrati = round((fabbisogno - 4 * proteine - 9 * grassi) / 4)
    perc_carboidrati = round(4 * carboidrati / fabbisogno * 100)

    avvisi = []
    if composizione and composizione["origine"] == "stimata":
        avvisi.append(AVVISO_STIMATA.format(percentuale=composizione["massa_grassa_percentuale"]))
    if not parametri["carboidrati_percentuale_min"] <= perc_carboidrati \
            <= parametri["carboidrati_percentuale_max"]:
        avvisi.append(
            f"I carboidrati risultano il {perc_carboidrati}% dell'energia, fuori dall'intervallo "
            f"{parametri['carboidrati_percentuale_min']}–{parametri['carboidrati_percentuale_max']}% "
            "dei LARN.")

    risultato = {
        "esito": OK,
        "messaggio": "Fabbisogno calcolato per il mantenimento del peso.",
        "bmi": indice,
        "dispendio_a_riposo": {"energia_kcal": riposo, "formula": formula},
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
    if composizione:
        risultato["composizione"] = composizione
    return risultato
