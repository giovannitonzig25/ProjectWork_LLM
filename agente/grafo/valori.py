"""Controllo deterministico dei valori numerici a fine turno (Spec §4.5, decisione D23).

Ogni quantità con unità di misura della risposta («42,9 g», «510 kcal») deve comparire tra
i numeri dei risultati degli strumenti del turno o dei messaggi precedenti, con la tolleranza
dell'arrotondamento. Se la quantità è abbinata a un nutriente («0 g di zuccheri»), si confronta
solo con i valori di quel nutriente. Come per le citazioni (D14) l'host osserva e registra:
il testo del modello non viene modificato; se ci sono valori non verificati si aggiunge una
nota in fondo.
"""

import json
import re

# numero (virgola o punto decimale) + unità; il numero non deve continuarne uno più lungo
QUANTITA = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s?(kcal|kj|mg|g)\b", re.IGNORECASE)
# «per 100 g», «/100g»: è la base dei valori, non una quantità
BASE = re.compile(r"(?:\bper|/)\s*$", re.IGNORECASE)
NUMERO = re.compile(r"\d+(?:[.,]\d+)?")

# nutrienti: parola nel testo → chiave nei risultati di cerca_prodotto e degli strumenti della
# scheda (carboidrati, fibre). «fibre» è una parola intera: il catalogo ha «Frutta e fibra».
PAROLA_NUTRIENTE = re.compile(r"\b(zuccher\w*|grass\w*|sale|protein\w*|energia|calori\w*"
                              r"|carboidrat\w*|fibre)\b", re.IGNORECASE)
CAMPI = {"zuccher": "zuccheri", "grass": "grassi", "sale": "sale", "protein": "proteine",
         "energia": "energia_kcal", "calori": "energia_kcal", "carboidrat": "carboidrati",
         "fibre": "fibre"}
# «0 g di zuccheri», «**0 g** di zuccheri»
DI_NUTRIENTE = re.compile(r"[\s*]*di\s+[\s*]*" + PAROLA_NUTRIENTE.pattern, re.IGNORECASE)


def _numero(testo: str) -> tuple[float, int]:
    """Valore e numero di cifre decimali di un numero scritto con virgola o punto."""
    testo = testo.replace(",", ".")
    decimali = len(testo.split(".")[1]) if "." in testo else 0
    return float(testo), decimali


def _campo(parola: str) -> str:
    parola = parola.lower()
    return next(campo for radice, campo in CAMPI.items() if parola.startswith(radice))


def _trova(testo: str) -> list[re.Match]:
    """Quantità del testo, esclusa la base «per 100 g»."""
    return [m for m in QUANTITA.finditer(testo) if not BASE.search(testo[:m.start()])]


def estrai(testo: str) -> list[tuple[str, float, int]]:
    """Quantità della risposta come (testo scritto, valore, decimali), nell'ordine."""
    return [(m.group(0), *_numero(m.group(1))) for m in _trova(testo)]


def abbinamento(testo: str, inizio: int, unita: str) -> str | None:
    """Campo del nutriente a cui si riferisce la quantità che inizia in `inizio`, o None.

    In ordine: unità dell'energia; «di <nutriente>» subito dopo; nutriente che precede sulla
    stessa riga senza altre quantità in mezzo (design, decisione 3b).
    """
    if unita.lower() in ("kcal", "kj"):
        return "energia_kcal"
    fine = QUANTITA.match(testo, inizio).end()
    dopo = DI_NUTRIENTE.match(testo, fine)
    if dopo:
        return _campo(dopo.group(1))
    prima = testo[testo.rfind("\n", 0, inizio) + 1:inizio]
    parole = list(PAROLA_NUTRIENTE.finditer(prima))
    if not parole or _trova(prima[parole[-1].end():]):
        return None
    return _campo(parole[-1].group(1))


def _raccogli(dato, chiave: str | None, rif: dict) -> None:
    """Numeri di un risultato JSON: valori numerici per chiave, numeri dentro le stringhe."""
    if isinstance(dato, dict):
        for k, v in dato.items():
            _raccogli(v, k, rif)
    elif isinstance(dato, list):
        for v in dato:
            _raccogli(v, chiave, rif)
    elif isinstance(dato, (int, float)) and not isinstance(dato, bool):
        rif["campi"].setdefault(chiave, []).append(float(dato))
        rif["tutti"].append(float(dato))
    elif isinstance(dato, str):
        numeri = [_numero(n)[0] for n in NUMERO.findall(dato)]
        rif["testi"] += numeri
        rif["tutti"] += numeri


def riferimenti(testi: list[str]) -> dict:
    """Riferimenti dei messaggi precedenti: `campi` (per nome di chiave), `testi`, `tutti`.

    I risultati degli strumenti arrivano come JSON; i messaggi della conversazione sono testo.
    """
    rif = {"campi": {}, "testi": [], "tutti": []}
    for testo in testi:
        try:
            dato = json.loads(testo)
        except ValueError:
            dato = testo
        _raccogli(dato if isinstance(dato, (dict, list)) else testo, None, rif)
    return rif


def verificata(valore: float, decimali: int, valori_rif: list[float]) -> bool:
    """Vera se un riferimento dista al più mezza unità dell'ultima cifra scritta."""
    tolleranza = 0.5 * 10 ** -decimali + 1e-9
    return any(abs(valore - r) <= tolleranza for r in valori_rif)


def verifica(testo: str, rif: dict) -> tuple[int, list[str]]:
    """(numero di quantità verificate, quantità non verificate senza duplicati)."""
    verificati, sconosciuti = 0, []
    for m in _trova(testo):
        valore, decimali = _numero(m.group(1))
        campo = abbinamento(testo, m.start(), m.group(2))
        valori_rif = rif["tutti"] if campo is None else rif["campi"].get(campo, []) + rif["testi"]
        if verificata(valore, decimali, valori_rif):
            verificati += 1
        elif m.group(0) not in sconosciuti:
            sconosciuti.append(m.group(0))
    return verificati, sconosciuti


def nota(sconosciuti: list[str]) -> str:
    """Testo da aggiungere in fondo alla risposta; vuoto se tutti i valori sono verificati."""
    if not sconosciuti:
        return ""
    elenco = ", ".join(sconosciuti)
    if len(sconosciuti) == 1:
        frase = f"Il valore {elenco} non risulta"
    else:
        frase = f"I valori {elenco} non risultano"
    return (f"\n\n> ⚠ {frase} dai dati degli strumenti: "
            "verificare sull'etichetta del prodotto.")


def controlla(risposta: str, testi: list[str]) -> dict:
    """Esegue l'intero controllo: risposta finale con l'eventuale nota ed esito per il log."""
    verificati, sconosciuti = verifica(risposta, riferimenti(testi))
    return {"risposta": risposta + nota(sconosciuti),
            "verificati": verificati, "sconosciuti": sconosciuti}
