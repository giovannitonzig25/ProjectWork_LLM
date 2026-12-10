"""Ramo `scheda` del grafo (specs/scheda-alimentare, router-ambito; change scheda-alimentare).

Il modello è finto; gli strumenti sono @tool che chiamano la logica vera dei server
`prodotti` e `scheda` sul catalogo e sulla tabella di prova (nessun processo, nessuna rete).
"""

import asyncio
import json
import logging

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from grafo import configurazione, scheda
from grafo.grafo import crea_grafo, stato_iniziale
from grafo.prompt import AVVERTENZA_SCHEDA, SYSTEM_PROMPT_SCHEDA
from mcp_prodotti import strumenti as strumenti_prodotti
from mcp_scheda import calcolo
from mcp_scheda import strumenti as strumenti_scheda
from tests.finti import ALIMENTI_PROVA, EsitoRouterFinto, ModelloFinto, cerca_linee_guida


@tool
async def calcola_fabbisogno(peso_kg: float, altezza_cm: float, eta: int, sesso: str,
                             attivita: str) -> dict:
    """Calcolo del fabbisogno (logica reale)."""
    return strumenti_scheda.calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso, attivita)


@tool
async def cerca_alimento(nome: str | None = None, gruppo: str | None = None,
                         allergeni_da_escludere: list[str] | None = None) -> dict:
    """Ricerca nella tabella degli alimenti (logica reale)."""
    return strumenti_scheda.cerca_alimento(nome, gruppo, allergeni_da_escludere)


@tool
async def cerca_prodotto(nome: str | None = None, codice_a_barre: str | None = None,
                         categoria: str | None = None) -> dict:
    """Ricerca nel catalogo (logica reale)."""
    return strumenti_prodotti.cerca_prodotto(nome, codice_a_barre, categoria)


@tool
async def verifica_allergeni(codice_a_barre: str, allergeni: list[str]) -> dict:
    """Verifica degli allergeni (logica reale)."""
    return strumenti_prodotti.verifica_allergeni(codice_a_barre, allergeni)


STRUMENTI = [cerca_prodotto, verifica_allergeni, calcola_fabbisogno, cerca_alimento]
PROFILO = {"eta": 30, "sesso": "m", "peso_kg": 75, "altezza_cm": 178, "attivita": "moderata",
           "allergeni": [], "patologie_o_condizioni": None, "gravidanza_allattamento": None}
TESTO_SCHEDA = "## La tua scheda\nUna giornata equilibrata."


@pytest.fixture
def parametri(tmp_path, monkeypatch, catalogo_prova, tabella_alimenti_prova):
    """Parametri reali, con i candidati del catalogo presi dal catalogo di prova."""
    dati = calcolo.carica_parametri()
    dati["candidati_catalogo"] = {"cereali": ["8000000000042", "8000000000059"],
                                  "yogurt": ["8000000000066"]}
    percorso = tmp_path / "ripartizione.json"
    percorso.write_text(json.dumps(dati), encoding="utf-8")
    monkeypatch.setenv("RIPARTIZIONE_PATH", str(percorso))
    return dati


@pytest.fixture
def config(monkeypatch, parametri):
    monkeypatch.setenv("LLM_MODELLO", "finto")
    return configurazione.carica()


def _esegui(modello, config, messaggi, strumenti=STRUMENTI):
    grafo = crea_grafo(modello, strumenti, config)
    return asyncio.run(grafo.ainvoke(stato_iniziale(messaggi)))


def _scheda(profilo=None, risposta=TESTO_SCHEDA, router="scheda"):
    return ModelloFinto([AIMessage(risposta)], [EsitoRouterFinto(router)],
                        [dict(PROFILO, **(profilo or {}))])


def _bozza(stato) -> dict:
    [messaggio] = [m for m in stato["messages"]
                   if isinstance(m, ToolMessage) and m.name == "bozza_scheda"]
    return json.loads(messaggio.content)


def _alimenti(bozza):
    return [a for pasto in bozza["pasti"].values() for a in pasto["alimenti"]]


# --- router e seguito ------------------------------------------------------------------

def test_router_scheda_va_al_ramo(config, caplog):
    modello = _scheda()
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(modello, config, [HumanMessage("Mi prepari una scheda alimentare?")])
    assert "categoria=scheda" in caplog.text and "prossimo=estrai_profilo" in caplog.text
    # una sola chiamata al modello: la redazione, non il nodo del ciclo dell'assistente
    [chiamata] = modello.chiamate_modello
    assert chiamata[0].content == SYSTEM_PROMPT_SCHEDA
    assert stato["risposta"].startswith(TESTO_SCHEDA)


def test_ambito_contiene_scheda_e_patologie(config):
    testo = config.testo_ambito()
    sezione = testo[testo.index("SCHEDA"):testo.index("FUORI AMBITO:")]
    assert "scheda" in sezione and "patologia" in sezione and "FUORI AMBITO" in sezione


def test_seguito_della_richiesta_dei_dati(config, caplog):
    modello = ModelloFinto([AIMessage(TESTO_SCHEDA)], [], [PROFILO])
    cronologia = [HumanMessage("Vorrei una scheda alimentare"),
                  AIMessage(scheda.testo_richiesta_dati(["peso_kg", "altezza_cm"])),
                  HumanMessage("75 kg, 178 cm")]
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(modello, config, cronologia)
    assert modello.chiamate_router == []
    assert "router categoria=scheda" in caplog.text and "seguito" in caplog.text
    assert stato["risposta"].startswith(TESTO_SCHEDA)


def test_conversazione_normale_passa_dal_router(config):
    modello = ModelloFinto([AIMessage("Ecco.")], [EsitoRouterFinto("in_ambito")])
    _esegui(modello, config, [HumanMessage("Che Nutri-Score ha l'Oreo?"),
                              AIMessage("Nutri-Score E."), HumanMessage("E lo yogurt?")])
    assert len(modello.chiamate_router) == 1


# --- profilo: dati mancanti e rinvio ----------------------------------------------------

def test_solo_la_richiesta_chiede_i_dati(config):
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")], [{}])
    stato = _esegui(modello, config, [HumanMessage("Mi prepari una scheda alimentare?")])
    assert stato["risposta"].startswith(scheda.RICHIESTA_DATI_PREFISSO)
    for dato in ("età", "sesso", "peso", "altezza", "attività"):
        assert dato in stato["risposta"]
    assert stato["strumenti_usati"] == [] and modello.chiamate_modello == []


def test_chiede_solo_i_dati_mancanti(config):
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")],
                           [dict(PROFILO, peso_kg=None, attivita=None)])
    stato = _esegui(modello, config, [HumanMessage("Scheda: ho 30 anni, maschio, 178 cm")])
    assert "peso" in stato["risposta"] and "attività" in stato["risposta"]
    assert "età" not in stato["risposta"]


@pytest.mark.parametrize("profilo", [
    {"patologie_o_condizioni": "ipertensione"},
    {"gravidanza_allattamento": True, "sesso": "f"},
])
def test_rinvio_al_medico(config, profilo):
    modello = _scheda(profilo)
    stato = _esegui(modello, config, [HumanMessage("Scheda alimentare, ho l'ipertensione")])
    assert "medico" in stato["risposta"]
    assert stato["strumenti_usati"] == [] and modello.chiamate_modello == []


def test_patologia_negata_non_e_rinvio():
    esito = scheda.controlla_profilo(scheda.ProfiloUtente(**dict(PROFILO,
                                                                 patologie_o_condizioni="nessuna")))
    assert esito["esito"] == "completo"


def test_profilo_non_valido_trattato_come_vuoto(config):
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")], [ValueError("json rotto")])
    stato = _esegui(modello, config, [HumanMessage("Scheda alimentare")])
    assert stato["risposta"].startswith(scheda.RICHIESTA_DATI_PREFISSO)


def test_allergeni_non_ue_segnalati():
    esito = scheda.controlla_profilo(scheda.ProfiloUtente(**dict(PROFILO,
                                                                 allergeni=["Latte", "fragole"])))
    assert esito["allergeni"] == ["latte"]
    assert esito["allergeni_non_controllati"] == ["fragole"]


def test_dati_in_due_turni(config):
    modello = ModelloFinto([AIMessage(TESTO_SCHEDA)], [EsitoRouterFinto("scheda")], [PROFILO])
    cronologia = [HumanMessage("Vorrei una scheda, ho 30 anni e sono maschio"),
                  AIMessage("Va bene."), HumanMessage("75 kg, 178 cm, attività moderata")]
    _esegui(modello, config, cronologia)
    [ricevuti] = modello.chiamate_profilo
    testi = [m.content for m in ricevuti]
    assert cronologia[0].content in testi and cronologia[2].content in testi


# --- composizione -------------------------------------------------------------------------

def test_strumenti_chiamati_dal_codice(config):
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    nomi = [s["nome"] for s in stato["strumenti_usati"]]
    assert nomi[0] == "calcola_fabbisogno"
    assert "cerca_alimento" in nomi and "cerca_prodotto" in nomi


def test_escluso_dal_calcolo(config):
    stato = _esegui(_scheda({"eta": 16}), config, [HumanMessage("Scheda, ho 16 anni")])
    assert "medico" in stato["risposta"]
    assert [s["nome"] for s in stato["strumenti_usati"]] == ["calcola_fabbisogno"]


def test_porzioni_calcolate(config, parametri):
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    bozza = _bozza(stato)
    assert list(bozza["pasti"]) == list(parametri["pasti"])
    kcal_100g = {a["nome"]: a["valori_100g"]["energia_kcal"] for a in ALIMENTI_PROVA}
    kcal_100g.update({"Cereali croccanti": 380, "Fiocchi d'avena": 370, "Yogurt greco bianco": 95})
    for pasto in bozza["pasti"].values():
        for alimento in pasto["alimenti"]:
            assert alimento["energia_kcal"] == round(alimento["grammi"]
                                                     * kcal_100g[alimento["nome"]] / 100)
        assert pasto["totale"]["energia_kcal"] == sum(a["energia_kcal"]
                                                      for a in pasto["alimenti"])
    assert bozza["totale_giornata"]["energia_kcal"] == sum(
        p["totale"]["energia_kcal"] for p in bozza["pasti"].values())
    # senza allergeni dichiarati non si verifica nulla: si sceglie il primo candidato
    nomi = [a["nome"] for a in _alimenti(bozza)]
    assert "Cereali croccanti" in nomi
    assert "Pasta di prova" in nomi and "Pane di prova" in nomi


def test_porzione_limitata(config, parametri, monkeypatch, tmp_path):
    parametri["composizione"]["pranzo"][0]["max_g"] = 20
    parametri["composizione"]["pranzo"][0].pop("max_porzioni", None)
    percorso = tmp_path / "limitata.json"
    percorso.write_text(json.dumps(parametri), encoding="utf-8")
    monkeypatch.setenv("RIPARTIZIONE_PATH", str(percorso))
    stato = _esegui(_scheda(), configurazione.carica(), [HumanMessage("Scheda alimentare")])
    pranzo = _bozza(stato)["pasti"]["pranzo"]
    assert pranzo["alimenti"][0]["grammi"] == 20
    assert pranzo["totale"]["energia_kcal"] < pranzo["obiettivo"]["energia_kcal"]
    assert stato["risposta"].startswith(TESTO_SCHEDA)


def test_allergia_al_latte_in_tutta_la_scheda(config):
    stato = _esegui(_scheda({"allergeni": ["latte"]}), config, [HumanMessage("Scheda, no latte")])
    bozza = _bozza(stato)
    con_latte = {a["nome"] for a in ALIMENTI_PROVA if "latte" in a["allergeni"]}
    nomi = [a["nome"] for a in _alimenti(bozza)]
    assert not con_latte & set(nomi)
    assert "Yogurt greco bianco" not in nomi  # prodotto del catalogo con latte
    assert "Cereali croccanti" not in nomi  # allergeni non verificabili: mai considerati assenti
    verifiche = [s for s in stato["strumenti_usati"] if s["nome"] == "verifica_allergeni"]
    assert verifiche and all(s["argomenti"]["allergeni"] == ["latte"] for s in verifiche)
    assert bozza["allergeni_esclusi"] == ["latte"]


def test_limite_di_chiamate(config, monkeypatch):
    monkeypatch.setenv("SCHEDA_MAX_CHIAMATE", "3")
    stato = _esegui(_scheda(), configurazione.carica(), [HumanMessage("Scheda alimentare")])
    bozza = _bozza(stato)
    assert len(stato["strumenti_usati"]) == 3
    assert bozza["incompleta"] is True and any("incompleta" in a for a in bozza["avvisi"])
    assert stato["risposta"].startswith(TESTO_SCHEDA)


def test_strumenti_della_scheda_assenti(config):
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")], [PROFILO])
    stato = _esegui(modello, config, [HumanMessage("Scheda alimentare")],
                    strumenti=[cerca_prodotto, verifica_allergeni])
    assert "non è disponibile" in stato["risposta"]
    assert stato["strumenti_usati"] == []


def test_tabella_non_valida_scheda_non_disponibile(config, monkeypatch, tmp_path):
    percorso = tmp_path / "rotta.json"
    percorso.write_text('{"alimenti": [{"nome": "Pasta"}]}', encoding="utf-8")
    monkeypatch.setenv("ALIMENTI_PATH", str(percorso))
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")], [PROFILO])
    stato = _esegui(modello, config, [HumanMessage("Scheda alimentare")])
    assert "non è disponibile" in stato["risposta"] and "Pasta" in stato["risposta"]
    assert modello.chiamate_modello == []


# --- redazione e controllo finale ----------------------------------------------------------

def _fabbisogno(parametri) -> int:
    dati = {k: PROFILO[k] for k in ("peso_kg", "altezza_cm", "eta", "sesso", "attivita")}
    return calcolo.calcola_fabbisogno(parametri, **dati)["fabbisogno"]["energia_kcal"]


def test_numeri_verificati(config, parametri, caplog):
    testo = f"Il tuo fabbisogno è di {_fabbisogno(parametri)} kcal al giorno."
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(_scheda(risposta=testo), config, [HumanMessage("Scheda alimentare")])
    assert stato["risposta"] == testo + AVVERTENZA_SCHEDA
    assert "valori verificati=1 sconosciuti=[]" in caplog.text


def test_valore_inventato(config):
    stato = _esegui(_scheda(risposta="A pranzo 999 g di pasta."), config,
                    [HumanMessage("Scheda alimentare")])
    assert "999 g" in stato["risposta"] and "⚠" in stato["risposta"]


def test_ricerca_assente(config):
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    linee_guida = _bozza(stato)["linee_guida"]
    assert linee_guida["consultate"] is False and "non sono state consultate" in linee_guida["nota"]
    assert stato["fonti"] == []


def test_linee_guida_citabili(config):
    stato = _esegui(_scheda(risposta="Frutta ogni giorno [12.3]."), config,
                    [HumanMessage("Scheda alimentare")], strumenti=STRUMENTI + [cerca_linee_guida])
    assert _bozza(stato)["linee_guida"]["consultate"] is True
    assert [f["id"] for f in stato["fonti"]] == ["12.3"]
    assert stato["ricerche"] >= 1


def test_avvertenza_presente(config):
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    assert stato["risposta"].endswith(AVVERTENZA_SCHEDA)
    assert "medico o di un dietista" in AVVERTENZA_SCHEDA and "etichette" in AVVERTENZA_SCHEDA


def test_rifiuto_e_risposte_normali_senza_avvertenza(config):
    modello = ModelloFinto([AIMessage("Nutri-Score E.")], [EsitoRouterFinto("in_ambito")])
    stato = _esegui(modello, config, [HumanMessage("Che Nutri-Score ha l'Oreo?")])
    assert stato["risposta"] == "Nutri-Score E."


def test_kcal_avanzate_passano_agli_altri_alimenti():
    """Un alimento al massimo si ferma lì e le kcal avanzate vanno agli altri del pasto."""
    pasta = {"kcal_100g": 350, "porzione_g": 80, "componente": {"quota": 0.5, "max_porzioni": 1}}
    ceci = {"kcal_100g": 330, "porzione_g": 50, "componente": {"quota": 0.5, "max_g": 500}}
    scheda.Compositore._ripartisci([pasta, ceci], 700)
    assert pasta["grammi"] == 80  # 350 kcal chieste, massimo 1 porzione = 280 kcal
    assert ceci["grammi"] == scheda._arrotonda_5((700 - 280) / 3.3)


def test_massimo_in_porzioni_standard():
    elemento = {"porzione_g": 50, "componente": {"max_porzioni": 2, "max_g": 300}}
    assert scheda._massimo(elemento) == 100
    assert scheda._massimo({"componente": {"max_porzioni": 2, "max_g": 300}}) == 300


def test_cena_con_due_cereali_e_pesce_magro(config):
    """Il merluzzo di prova (80 kcal/100 g) arriva al massimo: le kcal vanno ai due cereali."""
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    cena = _bozza(stato)["pasti"]["cena"]
    gruppi = {a["nome"]: a["gruppo"] for a in ALIMENTI_PROVA}
    cereali = [a["nome"] for a in cena["alimenti"] if gruppi.get(a["nome"]) == "cereali"]
    assert len(cereali) == 2 and len(set(cereali)) == 2
    merluzzo = next(a for a in cena["alimenti"] if a["nome"] == "Merluzzo di prova")
    assert merluzzo["grammi"] == 300  # 2 porzioni da 150 g
    obiettivo = cena["obiettivo"]["energia_kcal"]
    assert abs(cena["totale"]["energia_kcal"] - obiettivo) <= 0.05 * obiettivo
