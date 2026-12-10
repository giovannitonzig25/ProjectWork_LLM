"""Catalogo SQLite di prova, con prodotti scritti a mano per coprire i casi delle spec.

I codici a barre sono finti (prefisso 800000000) e non corrispondono a prodotti reali.
"""

import pytest

from catalogo import db


def _p(codice, nome, marca, categoria, nutriscore, valori, allergeni, tracce, verificabili=True):
    energia, grassi, zuccheri, sale, proteine = valori
    return {
        "codice_a_barre": codice,
        "nome": nome,
        "marca": marca,
        "categoria": categoria,
        "nutriscore": nutriscore,
        "energia_kcal": energia,
        "grassi": grassi,
        "zuccheri": zuccheri,
        "sale": sale,
        "proteine": proteine,
        "allergens_tags": allergeni,
        "traces_tags": tracce,
        "allergeni_verificabili": verificabili,
        "scaricato_il": "2026-11-30",
    }


PRODOTTI_PROVA = [
    # frutta a guscio presente negli ingredienti
    _p("8000000000011", "Frollini alle nocciole", "Forno Uno", "biscotti", "d",
       (495, 22.0, 24.0, 0.5, 7.0), ["en:gluten", "en:nuts", "en:eggs"], []),
    # frutta a guscio solo nelle tracce
    _p("8000000000028", "Biscotti secchi classici", "Forno Due", "biscotti", "c",
       (430, 12.0, 20.0, 0.6, 8.0), ["en:gluten", "en:milk"], ["en:nuts"]),
    # nessuna frutta a guscio, dati verificabili
    _p("8000000000035", "Biscotti integrali", "Forno Tre", "biscotti", "b",
       (440, 14.0, 18.0, 0.7, 9.0), ["en:gluten"], []),
    # dati sugli allergeni non verificabili e zuccheri mancanti
    _p("8000000000042", "Cereali croccanti", "Campo Verde", "cereali", None,
       (380, 3.0, None, 0.9, 10.0), [], [], verificabili=False),
    _p("8000000000059", "Fiocchi d'avena", "Campo Verde", "cereali", "a",
       (370, 7.0, 1.0, 0.0, 13.0), ["en:gluten"], []),
    # due yogurt dal nome simile
    _p("8000000000066", "Yogurt greco bianco", "Latteria Alpina", "yogurt", "a",
       (95, 5.0, 3.5, 0.1, 9.0), ["en:milk"], []),
    _p("8000000000073", "Yogurt greco al miele", "Latteria Alpina", "yogurt", "c",
       (130, 4.5, 14.0, 0.1, 7.5), ["en:milk"], []),
    # nome con accento
    _p("8000000000080", "Tè freddo al limone", "Bevi Bene", "bevande", "e",
       (32, 0.0, 7.8, 0.0, 0.0), [], []),
]


@pytest.fixture
def catalogo_prova(tmp_path, monkeypatch):
    """Crea il catalogo di prova e lo rende il catalogo predefinito (CATALOGO_DB_PATH)."""
    percorso = tmp_path / "catalogo.db"
    conn = db.connetti(percorso)
    for prodotto in PRODOTTI_PROVA:
        db.upsert(conn, prodotto)
    conn.close()
    monkeypatch.setenv("CATALOGO_DB_PATH", str(percorso))
    return percorso


@pytest.fixture
def tabella_alimenti_prova(tmp_path, monkeypatch):
    """Tabella degli alimenti di prova (tests/finti.py) come tabella predefinita (ALIMENTI_PATH)."""
    import json

    from tests.finti import ALIMENTI_PROVA

    percorso = tmp_path / "alimenti.json"
    percorso.write_text(json.dumps({"alimenti": ALIMENTI_PROVA}), encoding="utf-8")
    monkeypatch.setenv("ALIMENTI_PATH", str(percorso))
    return percorso
