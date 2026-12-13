"""Un test per ogni scenario di "Calcolo del fabbisogno", "Esclusioni nel calcolo" e
"Valori non validi" (specs/strumenti-scheda). Parametri: config/ripartizione.json reale."""

import pytest

from mcp_scheda import calcolo

PARAMETRI = calcolo.carica_parametri()
ADULTO = dict(peso_kg=75, altezza_cm=178, eta=30, sesso="m", attivita="moderata")


def test_adulto_sano_mifflin_st_jeor():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **ADULTO)
    assert r["esito"] == "ok"
    assert r["dispendio_a_riposo"]["energia_kcal"] == 1717.5  # 10*75 + 6,25*178 - 5*30 + 5
    laf = PARAMETRI["livelli_attivita"]["moderata"]
    assert r["livello_attivita"] == laf
    assert r["fabbisogno"]["energia_kcal"] == round(1717.5 * laf)
    assert r["bmi"] == pytest.approx(75 / 1.78 ** 2, abs=0.05)


def test_donna_usa_la_costante_femminile():
    r = calcolo.calcola_fabbisogno(PARAMETRI, peso_kg=60, altezza_cm=165, eta=40,
                                   sesso="f", attivita="sedentaria")
    assert r["dispendio_a_riposo"]["energia_kcal"] == pytest.approx(
        10 * 60 + 6.25 * 165 - 5 * 40 - 161, abs=0.05)  # arrotondato a un decimale


def test_ripartizione_coerente():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **ADULTO)
    fabbisogno = r["fabbisogno"]["energia_kcal"]
    pasti = r["pasti"]
    assert list(pasti) == list(PARAMETRI["pasti"])
    assert sum(p["energia_kcal"] for p in pasti.values()) == fabbisogno
    m = r["macronutrienti"]
    kcal_macro = 4 * m["proteine"] + 4 * m["carboidrati"] + 9 * m["grassi"]
    assert abs(kcal_macro - fabbisogno) <= 9  # arrotondamento al grammo
    assert m["proteine"] == max(round(0.9 * 75), round(fabbisogno * 15 / 100 / 4))


def test_carboidrati_fuori_intervallo_segnalati():
    parametri = dict(PARAMETRI, grassi_percentuale=50)
    r = calcolo.calcola_fabbisogno(parametri, **ADULTO)
    assert r["esito"] == "ok"
    assert any("carboidrati" in a for a in r["avvisi"])


def test_minorenne_escluso():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ADULTO, eta=16))
    assert r["esito"] == "escluso"
    assert "medico" in r["messaggio"]
    assert "fabbisogno" not in r and "pasti" not in r


def test_bmi_fuori_intervallo_escluso():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ADULTO, peso_kg=110, altezza_cm=170))
    assert r["esito"] == "escluso"
    assert "BMI" in r["messaggio"]
    assert "fabbisogno" not in r


def test_bmi_sottopeso_escluso():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ADULTO, peso_kg=50, altezza_cm=180))
    assert r["esito"] == "escluso"


def test_attivita_sconosciuta():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ADULTO, attivita="estrema"))
    assert r["esito"] == "errore"
    for livello in PARAMETRI["livelli_attivita"]:
        assert livello in r["messaggio"]


def test_peso_non_plausibile():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ADULTO, peso_kg=5))
    assert r["esito"] == "errore"
    assert "peso" in r["messaggio"]


def test_sesso_non_valido():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ADULTO, sesso="x"))
    assert r["esito"] == "errore"
    assert "'m'" in r["messaggio"] and "'f'" in r["messaggio"]


def test_parametri_da_variabile_d_ambiente(tmp_path, monkeypatch):
    percorso = tmp_path / "rip.json"
    percorso.write_text('{"x": 1}', encoding="utf-8")
    monkeypatch.setenv("RIPARTIZIONE_PATH", str(percorso))
    assert calcolo.carica_parametri() == {"x": 1}


def test_proteine_quota_dell_energia():
    r = calcolo.calcola_fabbisogno(PARAMETRI, peso_kg=70, altezza_cm=175, eta=28, sesso="m",
                                   attivita="moderata")
    fabbisogno = r["fabbisogno"]["energia_kcal"]
    assert r["macronutrienti"]["proteine"] == round(fabbisogno * 0.15 / 4)
    assert not any("carboidrati" in a for a in r["avvisi"])
    assert 45 <= r["macronutrienti"]["carboidrati_percentuale"] <= 60


def test_proteine_minimo_per_kg():
    parametri = dict(PARAMETRI, proteine_percentuale=5)
    r = calcolo.calcola_fabbisogno(parametri, **ADULTO)
    assert r["macronutrienti"]["proteine"] == round(0.9 * 75)


# --- composizione corporea (change piano-scelta-libera-pdf) --------------------------------

ATLETA = dict(peso_kg=90, altezza_cm=180, eta=30, sesso="m", attivita="attiva")


def test_massa_grassa_dichiarata_katch_mcardle():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **ATLETA, massa_grassa_percentuale=15)
    assert r["esito"] == "ok"
    assert r["composizione"] == {"massa_grassa_percentuale": 15.0, "massa_magra_kg": 76.5,
                                 "origine": "dichiarata"}
    assert r["dispendio_a_riposo"]["energia_kcal"] == 2022.4  # 370 + 21,6 * 76,5
    assert r["fabbisogno"]["energia_kcal"] == round(2022.4 * PARAMETRI["livelli_attivita"]["attiva"])
    assert not any("massa grassa" in a for a in r["avvisi"])


def test_massa_grassa_in_kg_e_massa_magra():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ATLETA, peso_kg=80), massa_grassa_kg=12)
    assert r["composizione"]["massa_grassa_percentuale"] == 15.0
    assert r["composizione"]["massa_magra_kg"] == 68.0
    r2 = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ATLETA, peso_kg=80), massa_magra_kg=68)
    assert r2["composizione"] == r["composizione"]
    assert r2["dispendio_a_riposo"]["energia_kcal"] == round(370 + 21.6 * 68, 1)


def test_percentuale_dichiarata_prevale_sui_kg():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **ATLETA, massa_grassa_percentuale=20,
                                   massa_grassa_kg=9)
    assert r["composizione"]["massa_grassa_percentuale"] == 20.0


@pytest.mark.parametrize("sesso,attesa", [("m", 17), ("f", 24)])
def test_default_per_chi_si_allena(sesso, attesa):
    r = calcolo.calcola_fabbisogno(PARAMETRI, peso_kg=95, altezza_cm=176, eta=30, sesso=sesso,
                                   attivita="attiva", si_allena=True)
    assert r["esito"] == "ok" and r["bmi"] == 30.7
    assert r["composizione"]["origine"] == "stimata"
    assert r["composizione"]["massa_grassa_percentuale"] == attesa
    assert any("massa grassa" in a and "bioimpedenza" in a for a in r["avvisi"])


def test_senza_allenamento_ne_composizione_invariato():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **ADULTO, si_allena=False)
    assert "composizione" not in r
    assert r["dispendio_a_riposo"]["energia_kcal"] == 1717.5


def test_bmi_alto_con_massa_grassa_dichiarata_ammesso():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ATLETA, peso_kg=100),
                                   massa_grassa_percentuale=14)
    assert r["bmi"] == 30.9 and r["esito"] == "ok"


def test_massa_grassa_dichiarata_oltre_la_soglia():
    r = calcolo.calcola_fabbisogno(PARAMETRI, peso_kg=70, altezza_cm=165, eta=35, sesso="f",
                                   attivita="moderata", massa_grassa_percentuale=35)
    assert r["esito"] == "escluso"
    assert "massa grassa" in r["messaggio"] and "fabbisogno" not in r


def test_tetto_bmi_con_la_stima():
    r = calcolo.calcola_fabbisogno(PARAMETRI, peso_kg=115, altezza_cm=178, eta=30, sesso="m",
                                   attivita="attiva", si_allena=True)
    assert r["esito"] == "escluso"
    assert "BMI" in r["messaggio"] and "massa grassa" in r["messaggio"]


def test_sottopeso_escluso_anche_con_composizione():
    r = calcolo.calcola_fabbisogno(PARAMETRI, **dict(ATLETA, peso_kg=55),
                                   massa_grassa_percentuale=10)
    assert r["esito"] == "escluso" and "BMI" in r["messaggio"]


@pytest.mark.parametrize("argomenti", [{"massa_grassa_percentuale": 80},
                                       {"massa_grassa_percentuale": 1},
                                       {"massa_grassa_kg": 95},
                                       {"massa_magra_kg": 120}])
def test_composizione_non_plausibile(argomenti):
    r = calcolo.calcola_fabbisogno(PARAMETRI, **ATLETA, **argomenti)
    assert r["esito"] == "errore"
    assert "massa" in r["messaggio"]
