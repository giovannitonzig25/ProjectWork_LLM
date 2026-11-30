from mcp_prodotti import allergeni


def _prodotto(allergens, traces, verificabili=True):
    return {
        "allergens_tags": allergens,
        "traces_tags": traces,
        "allergeni_verificabili": verificabili,
    }


def test_quattordici_allergeni_ue():
    assert len(allergeni.ALLERGENI_UE) == 14


def test_nome_riconosciuto_senza_maiuscole_e_spazi():
    assert allergeni.nomi_non_riconosciuti(["  Frutta a GUSCIO ", "latte"]) == []


def test_nome_non_riconosciuto():
    assert allergeni.nomi_non_riconosciuti(["fragole", "glutine"]) == ["fragole"]


def test_allergene_presente():
    [r] = allergeni.verifica(_prodotto(["en:nuts"], []), ["frutta a guscio"])
    assert r == {"allergene": "frutta a guscio", "esito": "presente", "campo": "allergens_tags"}


def test_presente_prevale_sulle_tracce():
    [r] = allergeni.verifica(_prodotto(["en:nuts"], ["en:nuts"]), ["frutta a guscio"])
    assert r["esito"] == "presente"


def test_allergene_in_tracce():
    [r] = allergeni.verifica(_prodotto(["en:gluten"], ["en:nuts"]), ["frutta a guscio"])
    assert r == {"allergene": "frutta a guscio", "esito": "tracce", "campo": "traces_tags"}


def test_allergene_assente():
    [r] = allergeni.verifica(_prodotto(["en:gluten"], []), ["latte"])
    assert r["esito"] == "assente"
    assert r["campo"] == "allergens_tags+traces_tags"


def test_dati_non_verificabili_mai_assente():
    risultati = allergeni.verifica(_prodotto([], [], verificabili=False), ["glutine", "latte"])
    assert [r["esito"] for r in risultati] == ["non verificabile", "non verificabile"]
    assert all(r["campo"] is None for r in risultati)
