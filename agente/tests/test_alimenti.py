"""Tabella degli alimenti generici (specs/strumenti-scheda: "Ricerca nella tabella degli
alimenti", "Esclusione deterministica degli allergeni", "Tabella degli alimenti in
configurazione"). I test usano una tabella di prova: i valori non sono quelli CREA."""

import json

import pytest

from mcp_scheda import alimenti
from tests.finti import ALIMENTI_PROVA, voce_alimento as _voce

GRUPPI = ["cereali", "legumi", "carne", "pesce", "uova", "latticini", "verdura", "frutta",
          "condimenti"]
TOLLERANZA = {"assoluta": 20, "relativa": 0.15}
VOCI = ALIMENTI_PROVA


def _scrivi(tmp_path, voci):
    percorso = tmp_path / "alimenti.json"
    percorso.write_text(json.dumps({"alimenti": voci}), encoding="utf-8")
    return percorso


@pytest.fixture
def tabella(tmp_path):
    return alimenti.carica(_scrivi(tmp_path, VOCI), GRUPPI, TOLLERANZA)


# --- caricamento e validazione ---------------------------------------------

def test_tabella_completa(tabella):
    assert [a["nome"] for a in tabella] == [v["nome"] for v in VOCI]


def test_voce_incoerente(tmp_path):
    voci = VOCI + [_voce("Mela sbagliata", "frutta", 500, 0.3, 12, 0.2)]
    with pytest.raises(alimenti.TabellaNonValida, match="Mela sbagliata"):
        alimenti.carica(_scrivi(tmp_path, voci), GRUPPI, TOLLERANZA)


def test_voce_incompleta(tmp_path):
    voce = _voce("Pera senza valori", "frutta", 50, 0.3, 12, 0.2)
    voce["valori_100g"]["proteine"] = None
    with pytest.raises(alimenti.TabellaNonValida, match="Pera senza valori.*proteine"):
        alimenti.carica(_scrivi(tmp_path, VOCI + [voce]), GRUPPI, TOLLERANZA)


def test_gruppo_della_voce_sconosciuto(tmp_path):
    voci = VOCI + [_voce("Cioccolato", "dolci", 530, 6, 55, 31)]
    with pytest.raises(alimenti.TabellaNonValida, match="Cioccolato.*dolci"):
        alimenti.carica(_scrivi(tmp_path, voci), GRUPPI, TOLLERANZA)


def test_allergene_della_voce_sconosciuto(tmp_path):
    voci = VOCI + [_voce("Fragole", "frutta", 30, 0.9, 5.3, 0.4, ["fragole"])]
    with pytest.raises(alimenti.TabellaNonValida, match="Fragole.*fragole"):
        alimenti.carica(_scrivi(tmp_path, voci), GRUPPI, TOLLERANZA)


def test_file_illeggibile(tmp_path):
    with pytest.raises(alimenti.TabellaNonValida):
        alimenti.carica(tmp_path / "manca.json", GRUPPI, TOLLERANZA)


# --- ricerca ------------------------------------------------------------------

def test_ricerca_per_gruppo(tabella):
    r = alimenti.cerca_alimento(tabella, GRUPPI, gruppo="legumi")
    assert r["esito"] == "ok"
    [ceci] = r["alimenti"]
    assert ceci["gruppo"] == "legumi"
    assert ceci["valori_100g"]["energia_kcal"] == 330
    assert ceci["fonte"]
    for campo in ("porzione_g", "frequenza_settimanale", "allergeni", "stato"):
        assert campo in ceci


def test_ricerca_per_nome_senza_maiuscole_e_accenti(tabella):
    r = alimenti.cerca_alimento(tabella, GRUPPI, nome="RISO")
    assert [a["nome"] for a in r["alimenti"]] == ["Riso di prova"]


def test_nessuna_corrispondenza(tabella):
    r = alimenti.cerca_alimento(tabella, GRUPPI, nome="caviale")
    assert r["esito"] == "nessun_risultato"
    assert r["alimenti"] == []


def test_parametri_mancanti(tabella):
    r = alimenti.cerca_alimento(tabella, GRUPPI)
    assert r["esito"] == "errore"
    assert "legumi" in r["messaggio"]


def test_gruppo_sconosciuto(tabella):
    r = alimenti.cerca_alimento(tabella, GRUPPI, gruppo="dolci")
    assert r["esito"] == "errore"
    for gruppo in GRUPPI:
        assert gruppo in r["messaggio"]


def test_allergia_al_latte(tabella):
    r = alimenti.cerca_alimento(tabella, GRUPPI, gruppo="latticini",
                                allergeni_da_escludere=["Latte"])
    assert r["esito"] == "nessun_risultato"
    assert all("latte" not in a["allergeni"] for a in r["alimenti"])
    r = alimenti.cerca_alimento(tabella, GRUPPI, gruppo="cereali",
                                allergeni_da_escludere=["glutine"])
    assert [a["nome"] for a in r["alimenti"]] == ["Riso di prova"]


def test_allergene_sconosciuto(tabella):
    r = alimenti.cerca_alimento(tabella, GRUPPI, gruppo="frutta",
                                allergeni_da_escludere=["fragole"])
    assert r["esito"] == "errore"
    assert "frutta a guscio" in r["messaggio"] and "glutine" in r["messaggio"]


def test_frequenza_facoltativa(tmp_path):
    voce = _voce("Kiwi di prova", "frutta", 48, 1.2, 9, 0.6)
    voce["frequenza_settimanale"] = None
    [kiwi] = alimenti.carica(_scrivi(tmp_path, [voce]), GRUPPI, TOLLERANZA)
    assert kiwi["frequenza_settimanale"] is None


# --- tabella reale in configurazione (change piano-scelta-libera-pdf) -------------

def _tabella_reale():
    parametri = json.loads((alimenti.percorso_predefinito().parent / "ripartizione.json")
                           .read_text(encoding="utf-8"))
    return (alimenti.carica(None, parametri["gruppi_alimenti"],
                            parametri["tolleranza_kcal_tabella"]),
            parametri["gruppi_alimenti"])


def test_tabella_reale_valida_con_fonte():
    tabella, _ = _tabella_reale()
    assert len(tabella) >= 55
    for voce in tabella:
        assert voce["fonte"]["url"].startswith("https://www.alimentinutrizione.it/")


def test_tabella_reale_frutta_a_guscio_esclusa():
    tabella, gruppi = _tabella_reale()
    r = alimenti.cerca_alimento(tabella, gruppi, gruppo="frutta secca")
    assert r["esito"] == "ok" and len(r["alimenti"]) == 3
    r = alimenti.cerca_alimento(tabella, gruppi, gruppo="frutta secca",
                                allergeni_da_escludere=["frutta a guscio"])
    assert r["esito"] == "nessun_risultato" and r["alimenti"] == []


def test_tabella_reale_gruppi_nuovi():
    tabella, gruppi = _tabella_reale()
    for gruppo in ("tuberi", "dolci"):
        assert alimenti.cerca_alimento(tabella, gruppi, gruppo=gruppo)["esito"] == "ok"
