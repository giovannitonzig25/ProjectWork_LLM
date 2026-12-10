"""Un test per ogni scenario dei requisiti di strumenti-prodotti (logica, senza MCP)."""

import pytest

from mcp_prodotti import strumenti
from mcp_prodotti.strumenti import cerca_prodotto, verifica_allergeni


# --- cerca_prodotto: codice a barre ---------------------------------------

def test_codice_presente(catalogo_prova):
    r = cerca_prodotto(codice_a_barre="8000000000066")
    assert r["esito"] == "ok"
    [p] = r["prodotti"]
    assert p["nome"] == "Yogurt greco bianco"
    assert p["valori_100g"] == {
        "energia_kcal": 95, "grassi": 5.0, "zuccheri": 3.5, "sale": 0.1, "proteine": 9.0,
    }
    assert r["avvertenza"] == strumenti.AVVERTENZA


def test_codice_valore_mancante_resta_assente(catalogo_prova):
    [p] = cerca_prodotto(codice_a_barre="8000000000042")["prodotti"]
    assert p["valori_100g"]["zuccheri"] is None
    assert p["nutriscore"] is None


def test_codice_inesistente(catalogo_prova):
    r = cerca_prodotto(codice_a_barre="8009999999999")
    assert r["esito"] == "nessun_risultato"
    assert r["prodotti"] == []


def test_codice_non_valido(catalogo_prova):
    r = cerca_prodotto(codice_a_barre="80ABC000")
    assert r["esito"] == "errore"
    assert "solo cifre" in r["messaggio"]


# --- cerca_prodotto: nome --------------------------------------------------

def test_piu_parole(catalogo_prova):
    r = cerca_prodotto(nome="yogurt greco")
    nomi = {p["nome"] for p in r["prodotti"]}
    assert nomi == {"Yogurt greco bianco", "Yogurt greco al miele"}


def test_nome_cerca_anche_nella_marca(catalogo_prova):
    r = cerca_prodotto(nome="campo verde")
    assert len(r["prodotti"]) == 2


def test_nome_senza_maiuscole_e_accenti(catalogo_prova):
    r = cerca_prodotto(nome="TE FREDDO")
    assert [p["nome"] for p in r["prodotti"]] == ["Tè freddo al limone"]


def test_articoli_e_preposizioni_ignorati(catalogo_prova):
    con = cerca_prodotto(nome="lo yogurt greco della Latteria Alpina")
    senza = cerca_prodotto(nome="yogurt greco latteria alpina")
    assert con["esito"] == "ok"
    assert {p["nome"] for p in con["prodotti"]} == {p["nome"] for p in senza["prodotti"]} == {
        "Yogurt greco bianco", "Yogurt greco al miele"}


def test_apostrofo_come_separatore(catalogo_prova):
    r = cerca_prodotto(nome="il tè dell'Bevi Bene")
    assert [p["nome"] for p in r["prodotti"]] == ["Tè freddo al limone"]


def test_solo_parole_vuote_restano(catalogo_prova):
    from mcp_prodotti.strumenti import parole_ricerca
    assert parole_ricerca("al") == ["al"]
    assert parole_ricerca("Lo Yogurt dell’Esselunga") == ["yogurt", "esselunga"]


def test_nessuna_corrispondenza(catalogo_prova):
    r = cerca_prodotto(nome="pizza surgelata")
    assert r["esito"] == "nessun_risultato"
    assert r["prodotti"] == []


# --- cerca_prodotto: parametri ---------------------------------------------

@pytest.mark.parametrize("argomenti", [{}, {"nome": "  "}, {"nome": "yogurt", "codice_a_barre": "8000000000066"}])
def test_criterio_mancante_o_doppio(catalogo_prova, argomenti):
    r = cerca_prodotto(**argomenti)
    assert r["esito"] == "errore"
    assert "nome" in r["messaggio"] and "codice_a_barre" in r["messaggio"]


def test_categoria_inesistente(catalogo_prova):
    r = cerca_prodotto(nome="piselli", categoria="surgelati")
    assert r["esito"] == "errore"
    for valida in ("biscotti", "cereali", "yogurt", "bevande"):
        assert valida in r["messaggio"]


def test_filtro_categoria(catalogo_prova):
    r = cerca_prodotto(nome="latteria", categoria="Yogurt")
    assert r["esito"] == "ok"
    assert all(p["categoria"] == "yogurt" for p in r["prodotti"])
    assert cerca_prodotto(nome="latteria", categoria="biscotti")["esito"] == "nessun_risultato"


# --- cerca_prodotto: troppe corrispondenze ---------------------------------

def test_troppe_corrispondenze(catalogo_prova, monkeypatch):
    monkeypatch.setenv("CATALOGO_MAX_RISULTATI", "2")
    r = cerca_prodotto(nome="forno")  # marca di 3 biscotti
    assert r["esito"] == "troppi_risultati"
    assert r["totale"] == 3
    assert len(r["candidati"]) == 2
    assert all(set(c) == {"codice_a_barre", "nome", "marca"} for c in r["candidati"])
    assert "prodotti" not in r
    # il messaggio vieta la scelta autonoma e i valori (change troppi-risultati-senza-scelta)
    assert "Non scegliere un candidato" in r["messaggio"]
    assert "non riportare valori" in r["messaggio"]
    assert "chiedi all'utente" in r["messaggio"]


# --- catalogo assente ------------------------------------------------------

def test_catalogo_assente(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOGO_DB_PATH", str(tmp_path / "manca.db"))
    for r in (cerca_prodotto(nome="yogurt"), verifica_allergeni("8000000000066", ["latte"])):
        assert r["esito"] == "errore"
        assert "catalogo" in r["messaggio"].lower()


# --- verifica_allergeni ----------------------------------------------------

def test_verifica_presente(catalogo_prova):
    r = verifica_allergeni("8000000000011", ["frutta a guscio"])
    assert r["esito"] == "ok"
    assert r["risultati"] == [
        {"allergene": "frutta a guscio", "esito": "presente", "campo": "allergens_tags"}
    ]
    assert r["prodotto"]["nome"] == "Frollini alle nocciole"
    assert r["avvertenza"] == strumenti.AVVERTENZA


def test_verifica_tracce(catalogo_prova):
    [r] = verifica_allergeni("8000000000028", ["frutta a guscio"])["risultati"]
    assert (r["esito"], r["campo"]) == ("tracce", "traces_tags")


def test_verifica_assente(catalogo_prova):
    [r] = verifica_allergeni("8000000000035", ["latte"])["risultati"]
    assert r["esito"] == "assente"


def test_verifica_non_verificabile(catalogo_prova):
    r = verifica_allergeni("8000000000042", ["glutine"])
    assert r["allergeni_verificabili"] is False
    assert r["risultati"][0]["esito"] == "non verificabile"
    assert "incompleti" in r["messaggio"]


def test_verifica_piu_allergeni_senza_doppioni(catalogo_prova):
    r = verifica_allergeni("8000000000011", ["Frutta a guscio", "frutta a guscio ", "latte"])
    assert [x["allergene"] for x in r["risultati"]] == ["frutta a guscio", "latte"]


def test_verifica_allergene_non_riconosciuto(catalogo_prova):
    r = verifica_allergeni("8000000000011", ["fragole"])
    assert r["esito"] == "errore"
    assert "fragole" in r["messaggio"] and "frutta a guscio" in r["messaggio"]


def test_verifica_elenco_vuoto(catalogo_prova):
    r = verifica_allergeni("8000000000011", [])
    assert r["esito"] == "errore"
    assert "almeno un allergene" in r["messaggio"]


def test_verifica_codice_sconosciuto(catalogo_prova):
    r = verifica_allergeni("8009999999999", ["latte"])
    assert r["esito"] == "nessun_risultato"
    assert "risultati" not in r


def test_verifica_codice_non_valido(catalogo_prova):
    assert verifica_allergeni("abc", ["latte"])["esito"] == "errore"
