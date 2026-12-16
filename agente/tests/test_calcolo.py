"""Un test per ogni scenario dei requisiti del calcolo in specs/strumenti-scheda (change
fabbisogno-tabella). Parametri reali: config/ripartizione.json e config/fabbisogno.json."""

import pytest

from mcp_scheda import calcolo

PARAMETRI = calcolo.carica_parametri()
TABELLA = calcolo.carica_tabella()

ESEMPIO = dict(peso_kg=95, altezza_cm=176, eta=30, sesso="m", allenamenti_settimana=4,
               obiettivo="mantenimento")
NORMOPESO = dict(peso_kg=75, altezza_cm=178, eta=30, sesso="m", allenamenti_settimana=3,
                 obiettivo="mantenimento")


def calcola(**argomenti):
    return calcolo.calcola_fabbisogno(PARAMETRI, TABELLA, **argomenti)


# --- tabella in configurazione (task 1.1) -----------------------------------------------

def test_celle_a_campione_come_nella_tabella():
    uomo, donna = TABELLA["tabella"]["m"], TABELLA["tabella"]["f"]
    assert uomo["celle"][3][1] == [2400, 2600]        # 86–95 kg × 171–180 cm
    assert donna["celle"][1][1] == [1700, 1850]       # 56–65 kg × 161–170 cm
    assert uomo["celle"][0][3] is None                # 55–65 kg × oltre 190 cm: «—»
    assert uomo["celle"][4][2] == {"minimo": 2750}    # oltre 95 kg × 181–190 cm: «2.750+»


def test_tabella_da_variabile_d_ambiente(tmp_path, monkeypatch):
    percorso = tmp_path / "fab.json"
    percorso.write_text('{"x": 1}', encoding="utf-8")
    monkeypatch.setenv("FABBISOGNO_PATH", str(percorso))
    assert calcolo.carica_tabella() == {"x": 1}


def test_parametri_da_variabile_d_ambiente(tmp_path, monkeypatch):
    percorso = tmp_path / "rip.json"
    percorso.write_text('{"x": 1}', encoding="utf-8")
    monkeypatch.setenv("RIPARTIZIONE_PATH", str(percorso))
    assert calcolo.carica_parametri() == {"x": 1}


# --- Fabbisogno dalla tabella di riferimento ---------------------------------------------

def test_uomo_che_si_allena_4_volte_mantenimento():
    r = calcola(**ESEMPIO)
    assert r["esito"] == "ok"
    assert r["calcolo"]["cella"] == {"sesso": "m", "peso": "86–95 kg", "altezza": "171–180 cm"}
    assert r["calcolo"]["intervallo"] == {"minimo": {"energia_kcal": 2400},
                                          "massimo": {"energia_kcal": 2600}}
    assert r["calcolo"]["valore_base"] == {"energia_kcal": 2500}
    assert r["livello_attivita"]["nome"] == "moderatamente attivo"
    assert r["livello_attivita"]["correzione_percentuale"] == 0
    assert r["fabbisogno"]["energia_kcal"] == 2500


def test_correzione_per_l_obiettivo():
    assert calcola(**dict(ESEMPIO, obiettivo="perdere_peso"))["fabbisogno"]["energia_kcal"] == 2188


def test_correzione_per_eta():
    r = calcola(peso_kg=80, altezza_cm=175, eta=55, sesso="m", allenamenti_settimana=3,
                obiettivo="mantenimento")
    assert r["calcolo"]["valore_base"] == {"energia_kcal": 2325}
    assert r["calcolo"]["correzione_eta"] == {"energia_kcal": -175}
    assert r["fabbisogno"]["energia_kcal"] == 2150


@pytest.mark.parametrize("eta,correzione", [(20, 125), (50, 0), (64, -175), (70, -350)])
def test_fasce_di_eta(eta, correzione):
    r = calcola(**dict(NORMOPESO, eta=eta))
    assert r["calcolo"]["correzione_eta"] == {"energia_kcal": correzione}
    assert r["fabbisogno"]["energia_kcal"] == 2175 + correzione   # cella 2100–2250


def test_donna_sedentaria():
    r = calcola(peso_kg=62, altezza_cm=165, eta=45, sesso="f", allenamenti_settimana=0,
                obiettivo="mantenimento")
    assert r["calcolo"]["valore_base"] == {"energia_kcal": 1775}
    assert r["livello_attivita"]["nome"] == "sedentario"
    assert r["livello_attivita"]["correzione_percentuale"] == -17.5
    assert r["fabbisogno"]["energia_kcal"] == 1464


def test_peso_decimale_tra_due_fasce():
    r = calcola(**dict(NORMOPESO, peso_kg=75.5))
    assert r["calcolo"]["cella"]["peso"] == "76–85 kg"


# --- Risultato del calcolo -----------------------------------------------------------------

@pytest.mark.parametrize("obiettivo", ["mantenimento", "perdere_peso", "ricomposizione", "massa"])
def test_ripartizione_coerente(obiettivo):
    r = calcola(**dict(NORMOPESO, obiettivo=obiettivo))
    fabbisogno = r["fabbisogno"]["energia_kcal"]
    pasti = r["pasti"]
    assert list(pasti) == list(PARAMETRI["pasti"])
    assert sum(p["energia_kcal"] for p in pasti.values()) == fabbisogno
    m = r["macronutrienti"]
    assert abs(4 * m["proteine"] + 4 * m["carboidrati"] + 9 * m["grassi"] - fabbisogno) <= 9


def test_dati_del_calcolo_verificabili():
    r = calcola(**ESEMPIO)
    assert r["bmi"] == 30.7
    assert r["obiettivo"] == {"id": "mantenimento", "nome": "mantenimento del peso",
                              "correzione_percentuale": 0}
    assert r["livello_attivita"]["id"] == "moderatamente_attivo"
    assert r["fonte"] == TABELLA["fonte"]
    assert "Mifflin" not in str(r) and "composizione" not in r


# --- Esclusioni per età, BMI e tabella -------------------------------------------------------

def test_minorenne_escluso():
    r = calcola(**dict(NORMOPESO, eta=16))
    assert r["esito"] == "escluso"
    assert "medico" in r["messaggio"]
    assert "fabbisogno" not in r and "pasti" not in r


def test_bmi_estremo_escluso():
    r = calcola(**dict(NORMOPESO, peso_kg=110, altezza_cm=170))
    assert r["esito"] == "escluso"
    assert "BMI" in r["messaggio"] and "medico" in r["messaggio"]
    assert "fabbisogno" not in r


def test_bmi_sotto_17_escluso():
    r = calcola(**dict(NORMOPESO, peso_kg=50, altezza_cm=180))   # BMI 15,4
    assert r["esito"] == "escluso" and "BMI" in r["messaggio"]


def test_bmi_30_7_non_escluso():
    assert calcola(**ESEMPIO)["esito"] == "ok"


def test_cella_senza_valore():
    r = calcola(**dict(NORMOPESO, peso_kg=64, altezza_cm=192))   # BMI 17,4
    assert r["esito"] == "escluso"
    assert "tabella di riferimento" in r["messaggio"] and "medico" in r["messaggio"]


# --- Esclusioni per obiettivo non adatto ------------------------------------------------------

def test_sottopeso_che_vuole_perdere_peso():
    r = calcola(peso_kg=52, altezza_cm=170, eta=30, sesso="f", allenamenti_settimana=2,
                obiettivo="perdere_peso")
    assert r["esito"] == "escluso"
    assert "BMI" in r["messaggio"] and "perdere peso" in r["messaggio"]
    assert "altro obiettivo" in r["messaggio"]


def test_massa_senza_allenamento():
    r = calcola(**dict(NORMOPESO, allenamenti_settimana=0, obiettivo="massa"))
    assert r["esito"] == "escluso"
    assert "massa muscolare" in r["messaggio"] and "allenamento regolare" in r["messaggio"]


def test_ricomposizione_senza_allenamento():
    r = calcola(**dict(NORMOPESO, allenamenti_settimana=0, obiettivo="ricomposizione"))
    assert r["esito"] == "escluso"
    assert "ricomposizione" in r["messaggio"] and "allenamento regolare" in r["messaggio"]


def test_massa_con_bmi_da_obesita():
    r = calcola(**dict(NORMOPESO, peso_kg=100, altezza_cm=178, allenamenti_settimana=4,
                       obiettivo="massa"))
    assert r["esito"] == "escluso"
    assert "BMI" in r["messaggio"] and "massa muscolare" in r["messaggio"]


# --- Valori del profilo non validi -------------------------------------------------------------

def test_obiettivo_sconosciuto():
    r = calcola(**dict(NORMOPESO, obiettivo="dimagrimento_rapido"))
    assert r["esito"] == "errore"
    for obiettivo in TABELLA["obiettivi"]:
        assert obiettivo in r["messaggio"]


def test_peso_non_plausibile():
    r = calcola(**dict(NORMOPESO, peso_kg=5))
    assert r["esito"] == "errore" and "peso" in r["messaggio"]


def test_sesso_non_valido():
    r = calcola(**dict(NORMOPESO, sesso="x"))
    assert r["esito"] == "errore"
    assert "'m'" in r["messaggio"] and "'f'" in r["messaggio"]


@pytest.mark.parametrize("allenamenti", [-1, 15, 2.5, True, None])
def test_allenamenti_non_validi(allenamenti):
    r = calcola(**dict(NORMOPESO, allenamenti_settimana=allenamenti))
    assert r["esito"] == "errore" and "allenamenti" in r["messaggio"]


def test_allenamenti_decimali_interi_accettati():
    assert calcola(**dict(NORMOPESO, allenamenti_settimana=3.0))["esito"] == "ok"


# --- Macronutrienti per obiettivo --------------------------------------------------------------

def test_macronutrienti_mantenimento():
    r = calcola(**NORMOPESO)
    fabbisogno = r["fabbisogno"]["energia_kcal"]
    assert r["macronutrienti"]["proteine"] == round(fabbisogno * 0.225 / 4)
    assert r["macronutrienti"]["grassi"] == round(fabbisogno * 0.275 / 9)
    assert r["macronutrienti"]["grassi_percentuale"] == 27.5


def test_macronutrienti_perdere_peso():
    r = calcola(**dict(ESEMPIO, obiettivo="perdere_peso"))
    assert r["macronutrienti"]["proteine"] == 190
    assert r["macronutrienti"]["grassi"] == round(2188 * 0.20 / 9)


def test_macronutrienti_massa():
    r = calcola(**dict(NORMOPESO, obiettivo="massa"))
    assert r["macronutrienti"]["proteine"] == 135


def test_proteine_mai_sotto_il_minimo_per_kg():
    tabella = {**TABELLA, "obiettivi": {**TABELLA["obiettivi"], "mantenimento": {
        **TABELLA["obiettivi"]["mantenimento"], "proteine_percentuale_energia": 1}}}
    r = calcolo.calcola_fabbisogno(PARAMETRI, tabella, **NORMOPESO)
    assert r["macronutrienti"]["proteine"] == round(PARAMETRI["proteine_g_per_kg"] * 75)


def test_carboidrati_fuori_intervallo_segnalati():
    tabella = {**TABELLA, "obiettivi": {**TABELLA["obiettivi"], "mantenimento": {
        **TABELLA["obiettivi"]["mantenimento"], "grassi_percentuale": 50}}}
    r = calcolo.calcola_fabbisogno(PARAMETRI, tabella, **NORMOPESO)
    assert r["esito"] == "ok"
    assert any("carboidrati" in a for a in r["avvisi"])


# --- Livello di attività deciso dal codice ---------------------------------------------------

@pytest.mark.parametrize("allenamenti,lavoro,livello,correzione", [
    (0, None, "sedentario", -17.5),
    (1, None, "leggermente attivo", -7.5),
    (2, False, "leggermente attivo", -7.5),
    (4, False, "moderatamente attivo", 0),
    (5, False, "molto attivo", 17.5),
    (7, False, "estremamente attivo", 27.5),
    (0, True, "moderatamente attivo", 0),
    (3, True, "molto attivo", 17.5),
    (5, True, "estremamente attivo", 27.5),
])
def test_livello_di_attivita(allenamenti, lavoro, livello, correzione):
    r = calcola(**dict(NORMOPESO, allenamenti_settimana=allenamenti), lavoro_fisico=lavoro)
    assert r["livello_attivita"]["nome"] == livello
    assert r["livello_attivita"]["correzione_percentuale"] == correzione


# --- Obiettivi del piano -------------------------------------------------------------------------

def test_obiettivo_ricomposizione():
    assert calcola(**dict(ESEMPIO, obiettivo="ricomposizione"))["fabbisogno"]["energia_kcal"] == 2438


def test_obiettivo_massa():
    assert calcola(**dict(NORMOPESO, obiettivo="massa"))["fabbisogno"]["energia_kcal"] == 2447


def test_massa_esclusa_per_l_esempio_con_bmi_30_7():
    assert calcola(**dict(ESEMPIO, obiettivo="massa"))["esito"] == "escluso"


def test_niente_obiettivi_rapidi():
    assert set(TABELLA["obiettivi"]) == {"mantenimento", "perdere_peso", "ricomposizione", "massa"}


# --- Fuori tabella e righe aperte -----------------------------------------------------------------

def test_uomo_sotto_la_prima_fascia_di_altezza():
    r = calcola(**dict(NORMOPESO, peso_kg=58, altezza_cm=158))
    assert r["esito"] == "ok"
    assert r["calcolo"]["cella"]["altezza"] == "160–170 cm"
    assert any("altezza" in a and "fascia più vicina" in a for a in r["avvisi"])


def test_donna_sotto_la_prima_fascia_di_peso():
    r = calcola(peso_kg=43, altezza_cm=152, eta=30, sesso="f", allenamenti_settimana=2,
                obiettivo="mantenimento")                                # BMI 18,6
    assert r["calcolo"]["cella"]["peso"] == "45–55 kg"
    assert any("peso" in a and "fascia più vicina" in a for a in r["avvisi"])


def test_riga_aperta():
    r = calcola(**dict(NORMOPESO, peso_kg=100, altezza_cm=185))
    assert r["calcolo"]["valore_base"] == {"energia_kcal": 2750}
    assert r["calcolo"]["intervallo"] == {"minimo": {"energia_kcal": 2750}}
    assert any("valore minimo" in a for a in r["avvisi"])


# --- Invito al medico fuori dal normopeso -----------------------------------------------------------

def test_sovrappeso_in_mantenimento_invito_al_medico():
    r = calcola(**ESEMPIO)
    assert any("medico" in a for a in r["avvisi"])


def test_normopeso_nessun_invito_al_medico():
    r = calcola(**NORMOPESO)
    assert not any("medico" in a for a in r["avvisi"])


def test_sottopeso_in_mantenimento_invito_al_medico():
    r = calcola(**dict(NORMOPESO, peso_kg=57, altezza_cm=178))      # BMI 18,0
    assert r["esito"] == "ok" and any("medico" in a for a in r["avvisi"])


def test_massa_in_sovrappeso_consiglio_di_perdere_peso_prima():
    r = calcola(**dict(NORMOPESO, peso_kg=88, altezza_cm=178, obiettivo="massa"))  # BMI 27,8
    assert r["esito"] == "ok"
    assert any("perdita di peso" in a for a in r["avvisi"])
