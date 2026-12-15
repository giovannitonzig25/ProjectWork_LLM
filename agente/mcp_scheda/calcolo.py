"""Calcolo deterministico del fabbisogno per il piano alimentare (change fabbisogno-tabella).

Funzioni pure: nessun numero del piano è calcolato dal modello. Il fabbisogno segue la tabella
di riferimento del gruppo (config/fabbisogno.json, copiata da
docs/tabella_fabbisogno_calorico_completo.md), in quest'ordine:
1. valore centrale della cella per sesso, peso e altezza, più la correzione per età;
2. correzione percentuale per lo stile di vita (livello deciso dal codice da allenamenti a
   settimana e lavoro fisico);
3. correzione percentuale per l'obiettivo.
La composizione dei pasti (config/ripartizione.json) non cambia.

Le kcal stanno sempre sotto la chiave `energia_kcal` e i grammi dei macronutrienti sotto
`proteine`, `grassi`, `carboidrati`: sono le chiavi che il controllo dei valori (D23)
abbina ai nutrienti scritti nella risposta.
"""

import json
import os
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

CARTELLA_AGENTE = Path(__file__).resolve().parent.parent

OK = "ok"
ESCLUSO = "escluso"
ERRORE = "errore"

RINVIO = "Per un piano alimentare in questo caso è opportuno rivolgersi a un medico o a un dietista."
ALTRO_OBIETTIVO = ("Puoi chiedere un piano con un altro obiettivo, oppure rivolgerti a un medico "
                   "o a un dietista.")


def _percorso(variabile: str, predefinito: str) -> Path:
    percorso = Path(os.environ.get(variabile, predefinito))
    return percorso if percorso.is_absolute() else CARTELLA_AGENTE / percorso


def percorso_parametri() -> Path:
    return _percorso("RIPARTIZIONE_PATH", "config/ripartizione.json")


def percorso_tabella() -> Path:
    return _percorso("FABBISOGNO_PATH", "config/fabbisogno.json")


def carica_parametri() -> dict:
    return json.loads(percorso_parametri().read_text(encoding="utf-8"))


def carica_tabella() -> dict:
    return json.loads(percorso_tabella().read_text(encoding="utf-8"))


def arrotonda(valore) -> int:
    """All'intero, con la metà per eccesso (2632,5 -> 2633), non all'arrotondamento bancario."""
    return int(Decimal(str(valore)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _errore(messaggio: str) -> dict:
    return {"esito": ERRORE, "messaggio": messaggio}


def _escluso(messaggio: str, indice: float | None = None) -> dict:
    risultato = {"esito": ESCLUSO, "messaggio": messaggio}
    if indice is not None:
        risultato["bmi"] = indice
    return risultato


def _numero(valore) -> bool:
    return isinstance(valore, (int, float)) and not isinstance(valore, bool)


def _valida(parametri: dict, tabella: dict, peso_kg, altezza_cm, eta, sesso,
            allenamenti, obiettivo) -> dict | None:
    """Errore leggibile se un valore non è valido, altrimenti None."""
    nomi = {"peso_kg": "peso (kg)", "altezza_cm": "altezza (cm)", "eta": "età (anni)"}
    valori = {"peso_kg": peso_kg, "altezza_cm": altezza_cm, "eta": eta}
    for campo, (minimo, massimo) in parametri["intervalli_plausibili"].items():
        valore = valori[campo]
        if not _numero(valore) or not minimo <= valore <= massimo:
            return _errore(f"Valore non plausibile per {nomi[campo]}: {valore}. "
                           f"Indicare un valore tra {minimo} e {massimo}.")
    if sesso not in ("m", "f"):
        return _errore(f"Sesso non valido: '{sesso}'. Valori ammessi: 'm' oppure 'f'.")
    massimo = tabella["allenamenti_massimo"]
    if not _numero(allenamenti) or allenamenti != int(allenamenti) \
            or not 0 <= allenamenti <= massimo:
        return _errore(f"Valore non valido per gli allenamenti a settimana: {allenamenti}. "
                       f"Indicare un numero intero tra 0 e {massimo} (0 se non ti alleni).")
    if obiettivo not in tabella["obiettivi"]:
        return _errore(f"Obiettivo sconosciuto: '{obiettivo}'. "
                       f"Valori ammessi: {', '.join(tabella['obiettivi'])}.")
    return None


def bmi(peso_kg: float, altezza_cm: float) -> float:
    return round(peso_kg / (altezza_cm / 100) ** 2, 1)


def _fascia(valore: float, limiti: list) -> int:
    """Indice della prima fascia con limite superiore >= valore (None = fascia aperta)."""
    for indice, limite in enumerate(limiti):
        if limite is None or valore <= limite:
            return indice
    return len(limiti) - 1


def cella(tabella: dict, sesso: str, peso_kg: float, altezza_cm: float) -> tuple[dict, list[str]]:
    """(cella, avvisi). La cella ha le etichette delle fasce e il valore della tabella:
    [min, max], {"minimo": X} oppure None («—»)."""
    t = tabella["tabella"][sesso]
    riga, colonna = _fascia(peso_kg, t["peso_max"]), _fascia(altezza_cm, t["altezza_max"])
    avvisi = []
    if peso_kg < t["peso_min"]:
        avvisi.append(f"Il peso indicato è sotto la prima fascia della tabella di riferimento "
                      f"({t['etichette_peso'][0]}): ho usato la fascia più vicina.")
    if altezza_cm < t["altezza_min"]:
        avvisi.append(f"L'altezza indicata è sotto la prima fascia della tabella di riferimento "
                      f"({t['etichette_altezza'][0]}): ho usato la fascia più vicina.")
    return {"sesso": sesso, "peso": t["etichette_peso"][riga],
            "altezza": t["etichette_altezza"][colonna],
            "valore": t["celle"][riga][colonna]}, avvisi


def correzione_eta(tabella: dict, eta: float) -> int:
    for fascia in tabella["eta"]:
        if fascia["fino_a"] is None or eta <= fascia["fino_a"]:
            return fascia["correzione_kcal"]
    return 0


def livello_attivita(tabella: dict, allenamenti: int, lavoro_fisico: bool) -> dict:
    soglie = tabella["soglie_attivita"]["con_lavoro_fisico" if lavoro_fisico
                                        else "senza_lavoro_fisico"]
    for soglia in soglie:
        if soglia["allenamenti_fino_a"] is None or allenamenti <= soglia["allenamenti_fino_a"]:
            livello = soglia["livello"]
            return {"id": livello, **tabella["livelli_attivita"][livello]}
    raise ValueError("soglie di attività senza fascia aperta")


def _esclusione_obiettivo(tabella: dict, obiettivo: str, indice: float,
                          allenamenti: int) -> str | None:
    """Motivo dell'esclusione per un obiettivo non adatto, oppure None."""
    soglie = tabella["bmi"]
    if obiettivo == "perdere_peso" and indice < soglie["normopeso"][0]:
        return (f"Con un BMI di {indice} (sotto {soglie['normopeso'][0]}, sottopeso) un piano "
                "per perdere peso non è adatto. ")
    if obiettivo in ("massa", "ricomposizione") and allenamenti == 0:
        nome = ("L'aumento della massa muscolare" if obiettivo == "massa"
                else "La ricomposizione corporea")
        return f"{nome} richiede un allenamento regolare, e hai indicato di non allenarti. "
    if obiettivo == "massa" and indice >= soglie["obesita_da"]:
        return (f"Con un BMI di {indice} (da {soglie['obesita_da']} in su) un piano per "
                "aumentare la massa muscolare non è adatto. ")
    return None


def _macronutrienti(parametri: dict, obiettivo: dict, fabbisogno: int, peso_kg: float) -> dict:
    """Ripartizione dell'obiettivo; le proteine non scendono mai sotto il minimo LARN per kg."""
    if "proteine_g_per_kg" in obiettivo:
        proteine = arrotonda(obiettivo["proteine_g_per_kg"] * peso_kg)
    else:
        proteine = arrotonda(fabbisogno * obiettivo["proteine_percentuale_energia"] / 100 / 4)
    proteine = max(proteine, arrotonda(parametri["proteine_g_per_kg"] * peso_kg))
    grassi = arrotonda(fabbisogno * obiettivo["grassi_percentuale"] / 100 / 9)
    carboidrati = arrotonda((fabbisogno - 4 * proteine - 9 * grassi) / 4)
    return {"proteine": proteine, "grassi": grassi, "carboidrati": carboidrati,
            "carboidrati_percentuale": arrotonda(4 * carboidrati / fabbisogno * 100),
            "grassi_percentuale": obiettivo["grassi_percentuale"]}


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


def _avvisi_bmi(tabella: dict, indice: float, obiettivo: str) -> list[str]:
    minimo, massimo = tabella["bmi"]["normopeso"]
    avvisi = []
    if not minimo <= indice < massimo:
        avvisi.append(f"Con un BMI di {indice}, fuori dall'intervallo {minimo}–{massimo} del "
                      "normopeso, ti consiglio di sentire un medico prima di seguire il piano.")
        if obiettivo == "massa" and indice >= massimo:
            avvisi.append("Con un BMI sopra il normopeso conviene valutare prima una fase di "
                          "perdita di peso, e solo dopo l'aumento della massa muscolare.")
    return avvisi


def calcola_fabbisogno(parametri: dict, tabella: dict, peso_kg, altezza_cm, eta, sesso,
                       allenamenti_settimana, obiettivo, lavoro_fisico=None) -> dict:
    sesso = (sesso or "").strip().lower() if isinstance(sesso, str) else sesso
    obiettivo = (obiettivo or "").strip().lower() if isinstance(obiettivo, str) else obiettivo
    if errore := _valida(parametri, tabella, peso_kg, altezza_cm, eta, sesso,
                         allenamenti_settimana, obiettivo):
        return errore
    allenamenti = int(allenamenti_settimana)
    indice = bmi(peso_kg, altezza_cm)

    # esclusioni, nell'ordine del design (D4): età, BMI estremo, cella vuota, obiettivo
    if eta < parametri["eta_minima"]:
        return _escluso(f"Il piano è pensato solo per adulti (almeno {parametri['eta_minima']} "
                        "anni). " + RINVIO)
    soglie = tabella["bmi"]
    if indice < soglie["rinvio_sotto"] or indice >= soglie["rinvio_da"]:
        return _escluso(f"Con un BMI di {indice} (sotto {soglie['rinvio_sotto']} o da "
                        f"{soglie['rinvio_da']} in su) un piano alimentare generico non è "
                        "adatto. " + RINVIO, indice)
    trovata, avvisi = cella(tabella, sesso, peso_kg, altezza_cm)
    if trovata["valore"] is None:
        return _escluso("Peso e altezza indicati sono fuori dalla tabella di riferimento del "
                        "fabbisogno. " + RINVIO, indice)
    if motivo := _esclusione_obiettivo(tabella, obiettivo, indice, allenamenti):
        return _escluso(motivo + ALTRO_OBIETTIVO, indice)

    valore = trovata["valore"]
    if isinstance(valore, dict):
        base = valore["minimo"]
        intervallo = {"minimo": {"energia_kcal": base}}
        avvisi.append(f"Per peso e altezza indicati la tabella di riferimento dà solo un valore "
                      f"minimo ({base} kcal): il tuo fabbisogno potrebbe essere più alto.")
    else:
        base = arrotonda((valore[0] + valore[1]) / 2)
        intervallo = {"minimo": {"energia_kcal": valore[0]},
                      "massimo": {"energia_kcal": valore[1]}}
    eta_kcal = correzione_eta(tabella, eta)
    livello = livello_attivita(tabella, allenamenti, bool(lavoro_fisico))
    scelto = tabella["obiettivi"][obiettivo]
    energia = (Decimal(base + eta_kcal)
               * (100 + Decimal(str(livello["correzione_percentuale"]))) / 100
               * (100 + Decimal(str(scelto["correzione_percentuale"]))) / 100)
    fabbisogno = arrotonda(energia)

    macronutrienti = _macronutrienti(parametri, scelto, fabbisogno, peso_kg)
    avvisi += _avvisi_bmi(tabella, indice, obiettivo)
    perc = macronutrienti["carboidrati_percentuale"]
    if not parametri["carboidrati_percentuale_min"] <= perc <= parametri["carboidrati_percentuale_max"]:
        avvisi.append(
            f"I carboidrati risultano il {perc}% dell'energia, fuori dall'intervallo "
            f"{parametri['carboidrati_percentuale_min']}–{parametri['carboidrati_percentuale_max']}% "
            "dei LARN.")

    return {
        "esito": OK,
        "messaggio": f"Fabbisogno calcolato con la tabella di riferimento, obiettivo: "
                     f"{scelto['nome']}.",
        "bmi": indice,
        "calcolo": {
            "cella": {k: trovata[k] for k in ("sesso", "peso", "altezza")},
            "intervallo": intervallo,
            "valore_base": {"energia_kcal": base},
            "correzione_eta": {"energia_kcal": eta_kcal},
        },
        "livello_attivita": livello,
        "obiettivo": {"id": obiettivo, "nome": scelto["nome"],
                      "correzione_percentuale": scelto["correzione_percentuale"]},
        "fabbisogno": {"energia_kcal": fabbisogno},
        "macronutrienti": macronutrienti,
        "pasti": _pasti(parametri, fabbisogno),
        "avvisi": avvisi,
        "fonte": tabella["fonte"],
    }
