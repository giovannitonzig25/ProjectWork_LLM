"""Verifica deterministica degli allergeni (design D5, D6).

Il modello sceglie solo QUALI allergeni passare; l'esito lo calcola questo codice
confrontando i tag del prodotto, senza alcuna chiamata al modello.
"""

import unicodedata

# I 14 allergeni del Regolamento UE 1169/2011 -> tag di Open Food Facts
ALLERGENI_UE = {
    "glutine": "en:gluten",
    "crostacei": "en:crustaceans",
    "uova": "en:eggs",
    "pesce": "en:fish",
    "arachidi": "en:peanuts",
    "soia": "en:soybeans",
    "latte": "en:milk",
    "frutta a guscio": "en:nuts",
    "sedano": "en:celery",
    "senape": "en:mustard",
    "sesamo": "en:sesame-seeds",
    "anidride solforosa e solfiti": "en:sulphur-dioxide-and-sulphites",
    "lupini": "en:lupin",
    "molluschi": "en:molluscs",
}

PRESENTE = "presente"
TRACCE = "tracce"
ASSENTE = "assente"
NON_VERIFICABILE = "non verificabile"


def normalizza(testo: str) -> str:
    """Minuscole, senza accenti, spazi singoli: 'Tè  Freddo' -> 'te freddo'."""
    senza_accenti = unicodedata.normalize("NFKD", testo)
    senza_accenti = "".join(c for c in senza_accenti if not unicodedata.combining(c))
    return " ".join(senza_accenti.lower().split())


def nomi_non_riconosciuti(allergeni: list[str]) -> list[str]:
    """Restituisce i nomi che non corrispondono a nessuno dei 14 allergeni UE."""
    return [a for a in allergeni if normalizza(a) not in ALLERGENI_UE]


def verifica(prodotto: dict, allergeni: list[str]) -> list[dict]:
    """Esito per ogni allergene richiesto. I nomi devono essere già validati.

    presente  -> il tag è in allergens_tags
    tracce    -> il tag è solo in traces_tags
    assente   -> il tag non è in nessuno dei due
    non verificabile -> il prodotto non ha dati affidabili sugli allergeni (mai 'assente')
    """
    risultati = []
    for nome in allergeni:
        chiave = normalizza(nome)
        tag = ALLERGENI_UE[chiave]
        if not prodotto["allergeni_verificabili"]:
            esito, campo = NON_VERIFICABILE, None
        elif tag in prodotto["allergens_tags"]:
            esito, campo = PRESENTE, "allergens_tags"
        elif tag in prodotto["traces_tags"]:
            esito, campo = TRACCE, "traces_tags"
        else:
            esito, campo = ASSENTE, "allergens_tags+traces_tags"
        risultati.append({"allergene": chiave, "esito": esito, "campo": campo})
    return risultati
