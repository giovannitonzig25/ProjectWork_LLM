"""Accesso al catalogo locale dei prodotti (SQLite).

Una sola tabella `prodotti` (design D2). Le liste di tag di Open Food Facts
sono salvate come testo JSON; i valori assenti restano NULL.
"""

import json
import os
import sqlite3
from pathlib import Path

CATEGORIE = ("biscotti", "cereali", "yogurt", "bevande")

SCHEMA = """
CREATE TABLE IF NOT EXISTS prodotti (
    codice_a_barre TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    marca TEXT,
    categoria TEXT NOT NULL,
    nutriscore TEXT,
    energia_kcal REAL,
    grassi REAL,
    zuccheri REAL,
    sale REAL,
    proteine REAL,
    allergens_tags TEXT NOT NULL,
    traces_tags TEXT NOT NULL,
    allergeni_verificabili INTEGER NOT NULL,
    scaricato_il TEXT NOT NULL
)
"""

COLONNE = (
    "codice_a_barre", "nome", "marca", "categoria", "nutriscore",
    "energia_kcal", "grassi", "zuccheri", "sale", "proteine",
    "allergens_tags", "traces_tags", "allergeni_verificabili", "scaricato_il",
)


class CatalogoAssente(Exception):
    """Il file del catalogo non esiste: va generato con lo script di acquisizione."""


def percorso_predefinito() -> Path:
    return Path(os.environ.get("CATALOGO_DB_PATH", "data/catalogo.db"))


def connetti(percorso: Path | str) -> sqlite3.Connection:
    """Apre (o crea) il catalogo in scrittura. Usato dallo script di acquisizione."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(percorso)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def apri_in_lettura(percorso: Path | str | None = None) -> sqlite3.Connection:
    """Apre il catalogo in sola lettura. Usato dagli strumenti a runtime."""
    percorso = Path(percorso) if percorso else percorso_predefinito()
    if not percorso.is_file():
        raise CatalogoAssente(str(percorso))
    conn = sqlite3.connect(f"{percorso.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def upsert(conn: sqlite3.Connection, prodotto: dict) -> None:
    """Inserisce o aggiorna un prodotto: il codice a barre resta univoco."""
    valori = dict(prodotto)
    valori["allergens_tags"] = json.dumps(valori.get("allergens_tags") or [])
    valori["traces_tags"] = json.dumps(valori.get("traces_tags") or [])
    valori["allergeni_verificabili"] = int(bool(valori["allergeni_verificabili"]))
    segnaposto = ", ".join(f":{c}" for c in COLONNE)
    aggiorna = ", ".join(f"{c} = excluded.{c}" for c in COLONNE[1:])
    conn.execute(
        f"INSERT INTO prodotti ({', '.join(COLONNE)}) VALUES ({segnaposto}) "
        f"ON CONFLICT(codice_a_barre) DO UPDATE SET {aggiorna}",
        {c: valori.get(c) for c in COLONNE},
    )
    conn.commit()


def _da_riga(riga: sqlite3.Row) -> dict:
    prodotto = dict(riga)
    prodotto["allergens_tags"] = json.loads(prodotto["allergens_tags"])
    prodotto["traces_tags"] = json.loads(prodotto["traces_tags"])
    prodotto["allergeni_verificabili"] = bool(prodotto["allergeni_verificabili"])
    return prodotto


def per_codice(conn: sqlite3.Connection, codice_a_barre: str) -> dict | None:
    riga = conn.execute(
        "SELECT * FROM prodotti WHERE codice_a_barre = ?", (codice_a_barre,)
    ).fetchone()
    return _da_riga(riga) if riga else None


def per_categoria(conn: sqlite3.Connection, categoria: str | None = None) -> list[dict]:
    """Tutti i prodotti, o solo quelli di una categoria, ordinati per nome."""
    if categoria:
        righe = conn.execute(
            "SELECT * FROM prodotti WHERE categoria = ? ORDER BY nome", (categoria,)
        )
    else:
        righe = conn.execute("SELECT * FROM prodotti ORDER BY nome")
    return [_da_riga(r) for r in righe]


def conteggi(conn: sqlite3.Connection) -> dict:
    """Numeri per il riepilogo dell'acquisizione e per il controllo di completezza."""
    per_cat = {c: 0 for c in CATEGORIE}
    for categoria, n in conn.execute(
        "SELECT categoria, COUNT(*) FROM prodotti GROUP BY categoria"
    ):
        per_cat[categoria] = n
    uno = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        "totale": uno("SELECT COUNT(*) FROM prodotti"),
        "per_categoria": per_cat,
        "con_allergeni": uno("SELECT COUNT(*) FROM prodotti WHERE allergens_tags != '[]'"),
        "con_tracce": uno("SELECT COUNT(*) FROM prodotti WHERE traces_tags != '[]'"),
        "non_verificabili": uno(
            "SELECT COUNT(*) FROM prodotti WHERE allergeni_verificabili = 0"
        ),
    }
