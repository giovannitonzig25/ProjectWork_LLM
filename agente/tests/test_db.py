import pytest

from catalogo import db


def _prodotto(**modifiche):
    base = {
        "codice_a_barre": "8000000000011",
        "nome": "Biscotti di prova",
        "marca": "Marca",
        "categoria": "biscotti",
        "nutriscore": "c",
        "energia_kcal": 450.0,
        "grassi": 15.0,
        "zuccheri": None,
        "sale": 0.4,
        "proteine": 7.0,
        "allergens_tags": ["en:gluten"],
        "traces_tags": [],
        "allergeni_verificabili": True,
        "scaricato_il": "2026-11-30",
    }
    base.update(modifiche)
    return base


def test_upsert_due_volte_non_duplica(tmp_path):
    conn = db.connetti(tmp_path / "c.db")
    db.upsert(conn, _prodotto())
    db.upsert(conn, _prodotto(nome="Biscotti aggiornati"))
    assert db.conteggi(conn)["totale"] == 1
    assert db.per_codice(conn, "8000000000011")["nome"] == "Biscotti aggiornati"


def test_valore_mancante_resta_null(tmp_path):
    conn = db.connetti(tmp_path / "c.db")
    db.upsert(conn, _prodotto())
    prodotto = db.per_codice(conn, "8000000000011")
    assert prodotto["zuccheri"] is None
    assert prodotto["allergens_tags"] == ["en:gluten"]
    assert prodotto["allergeni_verificabili"] is True


def test_catalogo_assente(tmp_path):
    with pytest.raises(db.CatalogoAssente):
        db.apri_in_lettura(tmp_path / "manca.db")
    assert not (tmp_path / "manca.db").exists()


def test_lettura_e_conteggi_dal_catalogo_di_prova(catalogo_prova):
    conn = db.apri_in_lettura()
    conteggi = db.conteggi(conn)
    assert conteggi["totale"] == 8
    assert conteggi["per_categoria"]["yogurt"] == 2
    assert conteggi["non_verificabili"] == 1
    assert all(p["categoria"] == "yogurt" for p in db.per_categoria(conn, "yogurt"))
