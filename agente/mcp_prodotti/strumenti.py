"""Logica degli strumenti sui prodotti (design D7, D8).

Funzioni pure sul catalogo locale: restituiscono sempre un dict con `esito` e
`messaggio`, mai eccezioni per i casi previsti. Il trasporto MCP è in server.py.
"""

import os
import re

from catalogo import db
from mcp_prodotti import allergeni as allergeni_mod

OK = "ok"
NESSUN_RISULTATO = "nessun_risultato"
TROPPI_RISULTATI = "troppi_risultati"
ERRORE = "errore"

AVVERTENZA = (
    "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta del prodotto."
)
MSG_CATALOGO_ASSENTE = (
    "Il catalogo prodotti non è disponibile: deve essere generato con lo script di acquisizione."
)
FORMATO_CODICE = re.compile(r"^\d{8,14}$")


def _errore(messaggio: str) -> dict:
    return {"esito": ERRORE, "messaggio": messaggio}


def _codice_non_valido(codice: str) -> dict | None:
    if not FORMATO_CODICE.match(codice):
        return _errore(
            f"Codice a barre non valido: '{codice}'. Deve contenere solo cifre, da 8 a 14."
        )
    return None


def _max_risultati() -> int:
    return int(os.environ.get("CATALOGO_MAX_RISULTATI", "5"))


def _scheda(prodotto: dict) -> dict:
    """Vista di un prodotto restituita al modello: valori per 100 g, None se assenti."""
    return {
        "codice_a_barre": prodotto["codice_a_barre"],
        "nome": prodotto["nome"],
        "marca": prodotto["marca"],
        "categoria": prodotto["categoria"],
        "nutriscore": prodotto["nutriscore"],
        "valori_100g": {
            "energia_kcal": prodotto["energia_kcal"],
            "grassi": prodotto["grassi"],
            "zuccheri": prodotto["zuccheri"],
            "sale": prodotto["sale"],
            "proteine": prodotto["proteine"],
        },
    }


# Parole vuote italiane ignorate nella ricerca per nome (change ricerca-parole-vuote): articoli,
# preposizioni semplici e articolate, congiunzioni. «lo yogurt della Coop» -> «yogurt coop».
PAROLE_VUOTE = frozenset("""
    il lo la i gli le l un uno una
    di a da in con su per tra fra
    del dello della dei degli delle dell
    al allo alla ai agli alle all
    dal dallo dalla dai dagli dalle dall
    nel nello nella nei negli nelle nell
    sul sullo sulla sui sugli sulle sull
    e ed o
""".split())


def parole_ricerca(nome: str) -> list[str]:
    """Parole da cercare: normalizzate, apostrofo come separatore, senza parole vuote.
    Se la ricerca contiene solo parole vuote, le si tiene così come sono."""
    parole = allergeni_mod.normalizza(nome.replace("'", " ").replace("’", " ")).split()
    utili = [p for p in parole if p not in PAROLE_VUOTE]
    return utili or parole


def _corrisponde(prodotto: dict, parole: list[str]) -> bool:
    testo = allergeni_mod.normalizza(f"{prodotto['nome']} {prodotto['marca'] or ''}")
    return all(parola in testo for parola in parole)


def cerca_prodotto(
    nome: str | None = None,
    codice_a_barre: str | None = None,
    categoria: str | None = None,
) -> dict:
    nome = (nome or "").strip()
    codice_a_barre = (codice_a_barre or "").strip()
    categoria = (categoria or "").strip().lower() or None

    if bool(nome) == bool(codice_a_barre):
        return _errore(
            "Indicare esattamente uno tra 'nome' e 'codice_a_barre'."
        )
    if categoria and categoria not in db.CATEGORIE:
        return _errore(
            f"Categoria '{categoria}' inesistente. Valori validi: {', '.join(db.CATEGORIE)}."
        )
    if codice_a_barre and (errore := _codice_non_valido(codice_a_barre)):
        return errore

    try:
        conn = db.apri_in_lettura()
    except db.CatalogoAssente:
        return _errore(MSG_CATALOGO_ASSENTE)
    try:
        if codice_a_barre:
            prodotto = db.per_codice(conn, codice_a_barre)
            trovati = [prodotto] if prodotto and categoria in (None, prodotto["categoria"]) else []
        else:
            parole = parole_ricerca(nome)
            trovati = [p for p in db.per_categoria(conn, categoria) if _corrisponde(p, parole)]
    finally:
        conn.close()

    if not trovati:
        return {
            "esito": NESSUN_RISULTATO,
            "messaggio": "Nessun prodotto del catalogo corrisponde alla ricerca.",
            "prodotti": [],
        }
    massimo = _max_risultati()
    if len(trovati) > massimo:
        return {
            "esito": TROPPI_RISULTATI,
            "messaggio": (
                f"Trovati {len(trovati)} prodotti: troppi per rispondere. Non scegliere un "
                "candidato e non riportare valori nutrizionali o allergeni: elenca i candidati "
                "con nome e codice a barre e chiedi all'utente quale intende, oppure di "
                "precisare nome o marca."
            ),
            "totale": len(trovati),
            "candidati": [
                {"codice_a_barre": p["codice_a_barre"], "nome": p["nome"], "marca": p["marca"]}
                for p in trovati[:massimo]
            ],
        }
    return {
        "esito": OK,
        "messaggio": f"Trovati {len(trovati)} prodotti." if len(trovati) > 1 else "Trovato 1 prodotto.",
        "prodotti": [_scheda(p) for p in trovati],
        "avvertenza": AVVERTENZA,
    }


def verifica_allergeni(codice_a_barre: str, allergeni: list[str]) -> dict:
    codice_a_barre = (codice_a_barre or "").strip()
    richiesti = [a for a in (allergeni or []) if a and a.strip()]

    if errore := _codice_non_valido(codice_a_barre):
        return errore
    if not richiesti:
        return _errore("Indicare almeno un allergene da verificare.")
    if sconosciuti := allergeni_mod.nomi_non_riconosciuti(richiesti):
        return _errore(
            f"Allergeni non riconosciuti: {', '.join(sconosciuti)}. "
            f"Nomi validi: {', '.join(allergeni_mod.ALLERGENI_UE)}."
        )

    try:
        conn = db.apri_in_lettura()
    except db.CatalogoAssente:
        return _errore(MSG_CATALOGO_ASSENTE)
    try:
        prodotto = db.per_codice(conn, codice_a_barre)
    finally:
        conn.close()

    if prodotto is None:
        return {
            "esito": NESSUN_RISULTATO,
            "messaggio": f"Nessun prodotto con codice a barre {codice_a_barre} nel catalogo.",
        }

    # stesso allergene scritto in due modi diversi -> un solo esito
    unici = list(dict.fromkeys(allergeni_mod.normalizza(a) for a in richiesti))
    if prodotto["allergeni_verificabili"]:
        messaggio = "Verifica eseguita sui campi allergeni e tracce del prodotto."
    else:
        messaggio = (
            "I dati sugli allergeni di questo prodotto sono incompleti: non è possibile "
            "verificarli. Controllare l'etichetta."
        )
    return {
        "esito": OK,
        "messaggio": messaggio,
        "prodotto": {
            "codice_a_barre": prodotto["codice_a_barre"],
            "nome": prodotto["nome"],
            "marca": prodotto["marca"],
        },
        "allergeni_verificabili": prodotto["allergeni_verificabili"],
        "risultati": allergeni_mod.verifica(prodotto, unici),
        "avvertenza": AVVERTENZA,
    }
