"""Ramo `scheda` del grafo (specs/scheda-alimentare, router-ambito; change scheda-alimentare).

Il modello è finto; gli strumenti sono @tool che chiamano la logica vera dei server
`prodotti` e `scheda` sul catalogo e sulla tabella di prova (nessun processo, nessuna rete).
"""

import asyncio
import base64
import json
import logging

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from grafo import configurazione, piano_pdf, scheda
from grafo.grafo import crea_grafo, stato_iniziale
from grafo.prompt import AVVERTENZA_SCHEDA, SYSTEM_PROMPT_PROFILO, SYSTEM_PROMPT_SCHEDA
from mcp_prodotti import strumenti as strumenti_prodotti
from mcp_scheda import calcolo
from mcp_scheda import strumenti as strumenti_scheda
from tests.finti import ALIMENTI_PROVA, EsitoRouterFinto, ModelloFinto, cerca_linee_guida


@tool
async def calcola_fabbisogno(peso_kg: float, altezza_cm: float, eta: int, sesso: str,
                             allenamenti_settimana: int, obiettivo: str,
                             lavoro_fisico: bool | None = None) -> dict:
    """Calcolo del fabbisogno (logica reale)."""
    return strumenti_scheda.calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso,
                                               allenamenti_settimana, obiettivo, lavoro_fisico)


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
PROFILO = {"eta": 30, "sesso": "m", "peso_kg": 75, "altezza_cm": 178,
           "allenamenti_settimana": 3, "obiettivo": "mantenimento", "allergeni": [], "patologie_o_condizioni": None, "gravidanza_allattamento": None}
TESTO_SCHEDA = "Una giornata equilibrata, con il tuo fabbisogno."
# inizio della risposta del ramo: titolo del codice + introduzione del modello
INIZIO_SCHEDA = scheda.TITOLO_PIANO + "\n\n" + TESTO_SCHEDA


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


def _righe(bozza):
    """Tutte le righe con una quantità del piano a scelta libera."""
    for pasto in bozza["piano"]["pasti"]:
        for alternativa in pasto.get("alternative", []):
            yield from alternativa["righe"]
        yield from pasto.get("opzioni", [])
        yield from pasto.get("carboidrati", [])
        for proteina in pasto.get("proteine", []):
            yield from proteina["righe"]
        yield from pasto.get("condimento", [])


def _nomi(bozza) -> list[str]:
    return [n for riga in _righe(bozza) for n in riga["nomi"]]


def _tabella_con_fagioli(tmp_path, monkeypatch):
    """Tabella di prova con anche dei fagioli tra i legumi (alimento fuori dai 14 UE)."""
    from tests.finti import voce_alimento
    percorso = tmp_path / "alimenti_fagioli.json"
    voci = ALIMENTI_PROVA + [voce_alimento("Fagioli di prova", "legumi", 310, 22, 47, 2,
                                           porzione=50)]
    percorso.write_text(json.dumps({"alimenti": voci}), encoding="utf-8")
    monkeypatch.setenv("ALIMENTI_PATH", str(percorso))


# --- router e seguito ------------------------------------------------------------------

def test_router_scheda_va_al_ramo(config, caplog):
    modello = _scheda()
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(modello, config, [HumanMessage("Mi prepari una scheda alimentare?")])
    assert "categoria=scheda" in caplog.text and "prossimo=estrai_profilo" in caplog.text
    # una sola chiamata al modello: la redazione, non il nodo del ciclo dell'assistente
    [chiamata] = modello.chiamate_modello
    assert chiamata[0].content == SYSTEM_PROMPT_SCHEDA
    assert stato["risposta"].startswith(INIZIO_SCHEDA)


def test_ambito_contiene_scheda_e_patologie(config):
    testo = config.testo_ambito()
    sezione = testo[testo.index("SCHEDA"):testo.index("FUORI AMBITO:")]
    assert "scheda" in sezione and "patologia" in sezione and "FUORI AMBITO" in sezione


def test_ambito_piano_con_allergie_dichiarate(config):
    """Spec router-ambito (change scheda-settimanale): un piano con allergie dichiarate resta
    'scheda'; l'esempio è diverso da quello dei casi di prova (latte)."""
    testo = config.testo_ambito()
    sezione = testo[testo.index("SCHEDA"):testo.index("FUORI AMBITO:")]
    assert "allergie" in sezione and "controllo dei dati" in sezione
    assert "allergica alle uova" in sezione


def test_ambito_piani_con_obiettivo(config):
    """Spec router-ambito (change fabbisogno-tabella): piani con obiettivo e cambio di obiettivo
    restano 'scheda'; le patologie restano fuori ambito."""
    testo = config.testo_ambito()
    sezione = testo[testo.index("SCHEDA"):testo.index("FUORI AMBITO:")]
    assert "perdere peso" in sezione and "massa muscolare" in sezione
    assert "per perdere peso?" in sezione and "E se volessi aumentare la massa muscolare?" in sezione
    assert "mantenimento del peso" not in sezione
    assert "patologia" in sezione


def test_seguito_della_richiesta_dei_dati(config, caplog):
    modello = ModelloFinto([AIMessage(TESTO_SCHEDA)], [], [PROFILO])
    cronologia = [HumanMessage("Vorrei una scheda alimentare"),
                  AIMessage(scheda.testo_richiesta_dati(["peso_kg", "altezza_cm"])),
                  HumanMessage("75 kg, 178 cm")]
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(modello, config, cronologia)
    assert modello.chiamate_router == []
    assert "router categoria=scheda" in caplog.text and "seguito" in caplog.text
    assert stato["risposta"].startswith(INIZIO_SCHEDA)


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
    for dato in ("età", "sesso", "peso", "altezza", "attività fisica", "lavoro", "obiettivo"):
        assert dato in stato["risposta"]
    assert stato["strumenti_usati"] == [] and modello.chiamate_modello == []


def test_chiede_solo_i_dati_mancanti(config):
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")],
                           [dict(PROFILO, peso_kg=None, allenamenti_settimana=None)])
    stato = _esegui(modello, config, [HumanMessage("Scheda: ho 30 anni, maschio, 178 cm")])
    assert "peso" in stato["risposta"] and "attività fisica" in stato["risposta"]
    assert "età" not in stato["risposta"] and "obiettivo" not in stato["risposta"]


def test_manca_solo_l_obiettivo(config):
    """Spec scheda-alimentare, scenario «Manca solo l'obiettivo» (esempio di Alberto)."""
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")],
                           [dict(PROFILO, peso_kg=95, altezza_cm=176, allenamenti_settimana=4,
                                 obiettivo=None)])
    stato = _esegui(modello, config, [HumanMessage(
        "Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 95 kg, sono alto "
        "176 cm e mi alleno in palestra 4 volte a settimana")])
    risposta = stato["risposta"]
    assert risposta.startswith(scheda.RICHIESTA_DATI_PREFISSO)
    elenco = [r for r in risposta.splitlines() if r.startswith("- ")]
    assert len(elenco) == 1 and elenco[0].startswith("- obiettivo:")
    for scelta in ("mantenere il peso", "perdere peso", "ricomposizione corporea",
                   "aumentare la massa muscolare"):
        assert scelta in elenco[0]
    assert "lavoro è fisicamente impegnativo" in risposta
    assert stato["strumenti_usati"] == [] and modello.chiamate_modello == []


@pytest.mark.parametrize("profilo", [
    {"patologie_o_condizioni": "ipertensione"},
    {"gravidanza_allattamento": True, "sesso": "f"},
])
def test_rinvio_al_medico(config, profilo):
    modello = _scheda(profilo)
    stato = _esegui(modello, config, [HumanMessage("Scheda alimentare, ho l'ipertensione")])
    assert stato["risposta"].count("rivolgersi a un medico o a un dietista") == 1
    assert stato["strumenti_usati"] == [] and modello.chiamate_modello == []


def test_patologia_negata_non_e_rinvio():
    esito = scheda.controlla_profilo(scheda.ProfiloUtente(**dict(PROFILO,
                                                                 patologie_o_condizioni="nessuna")))
    assert esito["esito"] == "completo"


def test_profilo_non_valido_trattato_come_vuoto(config):
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")], [ValueError("json rotto")])
    stato = _esegui(modello, config, [HumanMessage("Scheda alimentare")])
    assert stato["risposta"].startswith(scheda.RICHIESTA_DATI_PREFISSO)


def test_allergeni_non_ue_da_evitare():
    esito = scheda.controlla_profilo(scheda.ProfiloUtente(**dict(PROFILO,
                                                                 allergeni=["Latte", "fragole"])))
    assert esito["allergeni"] == ["latte"]
    assert esito["evitare"] == ["fragole"]


def test_richiesta_dati_invita_agli_alimenti_da_evitare():
    testo = scheda.testo_richiesta_dati(["eta"])
    assert testo.startswith(scheda.RICHIESTA_DATI_PREFISSO)
    assert "alimenti che non puoi mangiare" in testo and "settimana tipo" in testo


def test_richiesta_dati_senza_invito_se_le_allergie_sono_gia_dette():
    """Se l'utente ha già indicato allergie o alimenti da evitare, l'invito non si ripete."""
    profilo = scheda.ProfiloUtente(**dict(PROFILO, obiettivo=None, allergeni=["frutta a guscio"]))
    testo = scheda.controlla_profilo(profilo)["testo"]
    assert "alimenti che non puoi mangiare" not in testo
    assert "settimana tipo" in testo
    senza = scheda.controlla_profilo(scheda.ProfiloUtente(**dict(PROFILO, obiettivo=None)))["testo"]
    assert "alimenti che non puoi mangiare" in senza


def test_richiesta_dati_senza_massa_grassa():
    """Spec scheda-alimentare, scenario «Niente massa grassa»."""
    testo = scheda.testo_richiesta_dati(list(scheda.OBBLIGATORI))
    assert "massa grassa" not in testo and "mantenimento del peso" not in testo
    # con l'attività tra i dati mancanti, la domanda sul lavoro è nella sua voce, non ripetuta
    assert testo.count("fisicamente impegnativo") == 1


def test_profilo_con_allenamenti_lavoro_e_obiettivo():
    profilo = scheda.ProfiloUtente(**dict(PROFILO, allenamenti_settimana=4, lavoro_fisico=True,
                                          obiettivo="perdere_peso"))
    assert profilo.allenamenti_settimana == 4 and profilo.lavoro_fisico is True
    campi = scheda.ProfiloUtente.model_json_schema()["properties"]
    assert not {"attivita", "si_allena", "massa_grassa_percentuale"} & set(campi)
    assert set(campi["obiettivo"]["anyOf"][0]["enum"]) == {
        "mantenimento", "perdere_peso", "ricomposizione", "massa"}


def test_allenamenti_e_obiettivo_spiegati_al_modello():
    for testo in (SYSTEM_PROMPT_PROFILO,
                  json.dumps(scheda.ProfiloUtente.model_json_schema(), ensure_ascii=False)):
        assert "4 volte a settimana" in testo and "0 se" in testo
        assert "dimagrire" in testo and "ultimo" in testo


def test_dati_in_due_turni(config):
    modello = ModelloFinto([AIMessage(TESTO_SCHEDA)], [EsitoRouterFinto("scheda")], [PROFILO])
    cronologia = [HumanMessage("Vorrei una scheda, ho 30 anni e sono maschio"),
                  AIMessage("Va bene."),
                  HumanMessage("75 kg, 178 cm, mi alleno 3 volte a settimana, voglio mantenere "
                               "il peso")]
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


def test_allenamenti_lavoro_e_obiettivo_passati_allo_strumento(config):
    """Spec scheda-alimentare, scenario «Allenamenti e lavoro fisico»."""
    stato = _esegui(_scheda({"allenamenti_settimana": 4, "lavoro_fisico": True,
                             "obiettivo": "perdere_peso"}),
                    config, [HumanMessage("Piano per perdere peso, mi alleno 4 volte e faccio "
                                          "il muratore")])
    argomenti = stato["strumenti_usati"][0]["argomenti"]
    assert argomenti["allenamenti_settimana"] == 4 and argomenti["lavoro_fisico"] is True
    assert argomenti["obiettivo"] == "perdere_peso"
    bozza = _bozza(stato)
    assert bozza["livello_attivita"]["nome"] == "molto attivo"
    assert bozza["obiettivo"]["id"] == "perdere_peso"


def test_senza_lavoro_fisico_argomento_omesso(config):
    stato = _esegui(_scheda(), config, [HumanMessage("Piano alimentare")])
    assert set(stato["strumenti_usati"][0]["argomenti"]) == {
        "peso_kg", "altezza_cm", "eta", "sesso", "allenamenti_settimana", "obiettivo"}
    assert "composizione" not in _bozza(stato)


def test_piano_per_perdere_peso(config):
    """Spec scheda-alimentare, scenario «Piano per perdere peso»."""
    stato = _esegui(_scheda({"peso_kg": 95, "altezza_cm": 176, "allenamenti_settimana": 4,
                             "obiettivo": "perdere_peso"}),
                    config, [HumanMessage("Piano alimentare per perdere peso")])
    risposta = stato["risposta"]
    assert ("**Fabbisogno:** 2188 kcal al giorno · obiettivo: perdere peso · attività: "
            "moderatamente attivo") in risposta
    avvisi = risposta[risposta.index("**Avvisi:**"):risposta.index("### Consigli generali")]
    assert "medico" in avvisi and "30.7" in avvisi


def test_obiettivo_non_adatto_rinvio(config):
    """Spec scheda-alimentare, scenario «Obiettivo non adatto»."""
    modello = _scheda({"allenamenti_settimana": 0, "obiettivo": "massa"})
    stato = _esegui(modello, config, [HumanMessage("Piano per la massa, non mi alleno")])
    assert "allenamento regolare" in stato["risposta"]
    assert "medico o a un dietista" in stato["risposta"]
    assert [s["nome"] for s in stato["strumenti_usati"]] == ["calcola_fabbisogno"]
    assert modello.chiamate_modello == []


def test_escluso_dal_calcolo(config):
    stato = _esegui(_scheda({"eta": 16}), config, [HumanMessage("Scheda, ho 16 anni")])
    # il messaggio dello strumento ha già la frase di rinvio: non si ripete (serie del 12/12)
    assert stato["risposta"].count("rivolgersi a un medico o a un dietista") == 1
    assert [s["nome"] for s in stato["strumenti_usati"]] == ["calcola_fabbisogno"]


def test_piano_a_scelta_libera(config, parametri):
    bozza = _bozza(_esegui(_scheda(), config, [HumanMessage("Piano alimentare")]))
    assert [p["nome"] for p in bozza["piano"]["pasti"]] == ["colazione", "spuntino",
                                                            "pranzo e cena", "merenda"]
    assert [g["giorno"] for g in bozza["piano"]["settimana_tipo"]["giorni"]] == \
        parametri["settimana"]["giorni"]


def test_porzioni_calcolate(config, parametri):
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    bozza = _bozza(stato)
    kcal_100g = {a["nome"]: a["valori_100g"]["energia_kcal"] for a in ALIMENTI_PROVA}
    kcal_100g.update({"Cereali croccanti": 380, "Fiocchi d'avena": 370, "Yogurt greco bianco": 95})
    for riga in _righe(bozza):
        if "energia_kcal" in riga:
            [nome] = riga["nomi"]
            assert riga["energia_kcal"] == round(riga["grammi"] * kcal_100g[nome] / 100)
    # senza allergeni dichiarati non si verifica nulla
    nomi = _nomi(bozza)
    assert "Cereali croccanti" in nomi and "Yogurt greco bianco" in nomi
    assert "Pasta di prova" in nomi and "Riso di prova" in nomi
    assert not any(s["nome"] == "verifica_allergeni" for s in stato["strumenti_usati"])


def test_carboidrati_oltre_il_massimo(config, parametri, monkeypatch, tmp_path):
    """Nessun carboidrato entro le porzioni massime: il pasto principale resta senza
    carboidrati e un avviso lo dice; il piano viene comunque redatto."""
    parametri["piano"]["principale"]["carboidrati"]["max_porzioni"] = 0.1
    percorso = tmp_path / "limitata.json"
    percorso.write_text(json.dumps(parametri), encoding="utf-8")
    monkeypatch.setenv("RIPARTIZIONE_PATH", str(percorso))
    stato = _esegui(_scheda(), configurazione.carica(), [HumanMessage("Scheda alimentare")])
    bozza = _bozza(stato)
    [principale] = [p for p in bozza["piano"]["pasti"] if p["tipo"] == "principale"]
    assert principale["carboidrati"] == []
    assert any("carboidrati" in a for a in bozza["avvisi"])
    assert stato["risposta"].startswith(INIZIO_SCHEDA)


def test_allergia_al_latte_in_tutta_la_scheda(config):
    stato = _esegui(_scheda({"allergeni": ["latte"]}), config, [HumanMessage("Scheda, no latte")])
    bozza = _bozza(stato)
    con_latte = {a["nome"] for a in ALIMENTI_PROVA if "latte" in a["allergeni"]}
    nomi = _nomi(bozza)
    assert not con_latte & set(nomi)
    assert "Yogurt greco bianco" not in nomi  # prodotto del catalogo con latte
    assert "Cereali croccanti" not in nomi  # allergeni non verificabili: mai considerati assenti
    verifiche = [s for s in stato["strumenti_usati"] if s["nome"] == "verifica_allergeni"]
    assert verifiche and all(s["argomenti"]["allergeni"] == ["latte"] for s in verifiche)
    assert bozza["allergeni_esclusi"] == ["latte"]
    # i formaggi (latticini) non sono disponibili: nessuna fonte proteica "Formaggi"
    formaggi = next(f for f in bozza["frequenze_settimanali"]["tipi"] if f["tipo"] == "Formaggi")
    assert formaggi["volte"] == 0


def test_allergia_ai_fagioli(config, tmp_path, monkeypatch):
    _tabella_con_fagioli(tmp_path, monkeypatch)
    stato = _esegui(_scheda({"allergeni": ["fagioli"]}), config,
                    [HumanMessage("Piano alimentare, sono allergico ai fagioli")])
    bozza = _bozza(stato)
    nomi = _nomi(bozza)
    assert "Fagioli di prova" not in nomi and "Ceci di prova" in nomi
    assert not any(r.get("codice_a_barre") for r in _righe(bozza))
    assert not any(s["nome"] in ("cerca_prodotto", "verifica_allergeni")
                   for s in stato["strumenti_usati"])
    assert any("catalogo" in a and "fagioli" in a for a in bozza["avvisi"])
    assert bozza["alimenti_evitati"] == ["fagioli"]


def test_allergia_dichiarata_in_un_turno_precedente(config, tmp_path, monkeypatch):
    """Il profilo si estrae da tutta la cronologia: l'allergia detta prima vale ancora."""
    _tabella_con_fagioli(tmp_path, monkeypatch)
    modello = _scheda({"allergeni": ["fagioli"]})
    cronologia = [HumanMessage("Sono allergico ai fagioli"),
                  AIMessage("Grazie, ne terrò conto."),
                  HumanMessage("Mi prepari un piano alimentare? Ho 30 anni, maschio, 75 kg, "
                               "178 cm, attività moderata")]
    stato = _esegui(modello, config, cronologia)
    [ricevuti] = modello.chiamate_profilo
    assert cronologia[0].content in [m.content for m in ricevuti]
    assert "Fagioli di prova" not in _nomi(_bozza(stato))
    assert "**Esclusi dal piano:** fagioli" in stato["risposta"]


def test_tipo_proteico_escluso_per_allergia(config):
    """Allergia al pesce: nessun pesce; a 2500 kcal gli altri tipi sono già al massimo della
    Tabella 9.1, quindi le volte del pesce non trovano posto e c'è un avviso."""
    bozza = _bozza(_esegui(_scheda({"allergeni": ["pesce"]}), config,
                           [HumanMessage("Piano alimentare, niente pesce")]))
    assert "Merluzzo di prova" not in _nomi(bozza)
    pesce = next(f for f in bozza["frequenze_settimanali"]["tipi"] if f["tipo"] == "Pesce")
    assert pesce["volte"] == 0
    [avviso] = [a for a in bozza["avvisi"] if a.startswith("Fonti proteiche assenti")]
    assert "pesce" in avviso and "compatibile con le tue esclusioni" in avviso
    assert "non sono state sostituite" in avviso


def test_stesso_profilo_stesso_piano(config):
    prima = _bozza(_esegui(_scheda(), config, [HumanMessage("Piano alimentare")]))
    seconda = _bozza(_esegui(_scheda(), config, [HumanMessage("Piano alimentare")]))
    assert prima == seconda


def test_fonti_proteiche_secondo_il_calendario(config, parametri):
    """Un profilo da 2450 kcal (80 kg, 185 cm) usa la colonna 2500; carne rossa e pesce
    conservato non sono nella tabella di prova. Nella settimana tipo ogni tipo compare nei pasti
    assegnati: le porzioni per i tipi a una porzione, la metà per eccesso (al massimo 2) per le uova."""
    bozza = _bozza(_esegui(_scheda({"peso_kg": 80, "altezza_cm": 185}), config,
                           [HumanMessage("Piano alimentare")]))
    frequenze = bozza["frequenze_settimanali"]
    assert frequenze["livello"]["energia_kcal"] == 2500
    assert "Tabella 9.1" in frequenze["fonte"]
    conteggi = {}
    for giorno in bozza["piano"]["settimana_tipo"]["giorni"]:
        for etichetta in giorno["pranzo"] + giorno["cena"]:
            conteggi[etichetta] = conteggi.get(etichetta, 0) + 1
    for f in frequenze["tipi"]:
        attese = min(-(-f["volte"] // 2), 2) if f["tipo"] == "Uova" else f["volte"]
        assert conteggi.get(f["tipo"], 0) == attese, f["tipo"]


def test_chiamate_entro_il_massimo(config):
    stato = _esegui(_scheda({"allergeni": ["latte"]}), config, [HumanMessage("Piano alimentare")])
    assert len(stato["strumenti_usati"]) <= config.scheda_max_chiamate
    assert _bozza(stato)["incompleta"] is False


def test_configurazione_settimana_non_valida(config, parametri, monkeypatch, tmp_path):
    del parametri["fonti_proteiche"]["fonte"]
    percorso = tmp_path / "senza_fonte.json"
    percorso.write_text(json.dumps(parametri), encoding="utf-8")
    monkeypatch.setenv("RIPARTIZIONE_PATH", str(percorso))
    modello = ModelloFinto([], [EsitoRouterFinto("scheda")], [PROFILO])
    stato = _esegui(modello, configurazione.carica(), [HumanMessage("Piano alimentare")])
    assert "non è disponibile" in stato["risposta"] and "fonte" in stato["risposta"]
    assert stato["strumenti_usati"] == []


def test_limite_di_chiamate(config, monkeypatch):
    monkeypatch.setenv("SCHEDA_MAX_CHIAMATE", "3")
    stato = _esegui(_scheda(), configurazione.carica(), [HumanMessage("Scheda alimentare")])
    bozza = _bozza(stato)
    assert len(stato["strumenti_usati"]) == 3
    assert bozza["incompleta"] is True and any("incomplet" in a for a in bozza["avvisi"])
    assert stato["risposta"].startswith(INIZIO_SCHEDA)


# --- calendario delle fonti proteiche (funzioni pure) --------------------------------------

def _tipi_reali():
    return calcolo.carica_parametri()["fonti_proteiche"]["tipi"]


def test_configurazione_reale_valida():
    parametri = calcolo.carica_parametri()
    assert scheda.errore_configurazione(parametri) is None
    tipi = parametri["fonti_proteiche"]["tipi"]
    assert [sum(t["volte"][l] for t in tipi) for l in ("1500", "2000", "2500")] == [12, 15, 18]


@pytest.mark.parametrize("modifica,parola", [
    (lambda p: p.pop("piano"), "piano"),
    (lambda p: p["piano"].pop("consigli"), "consigli"),
    (lambda p: p["piano"]["colazione"].update(alternative=[]), "colazione"),
    (lambda p: p["piano"]["colazione"]["alternative"][0][0].pop("quota"), "quota"),
    (lambda p: p["piano"]["spuntino"].update(opzioni=[]), "spuntino"),
    (lambda p: p["piano"]["principale"].pop("carboidrati"), "carboidrati"),
])
def test_configurazione_del_piano_incompleta(modifica, parola):
    parametri = calcolo.carica_parametri()
    modifica(parametri)
    errore = scheda.errore_configurazione(parametri)
    assert errore and parola in errore


@pytest.mark.parametrize("kcal,livello", [(2700, 2500), (1750, 1500), (1800, 2000), (1400, 1500)])
def test_colonna_piu_vicina(kcal, livello):
    assert scheda.livello_piu_vicino(kcal, [1500, 2000, 2500]) == livello


@pytest.mark.parametrize("livello,attesi", [(1500, [1] * 12 + [0] * 2), (2000, [1] * 13 + [2]),
                                            (2500, [1] * 10 + [2] * 4)])
def test_conteggi_uguali_alle_frequenze(livello, attesi):
    tipi = _tipi_reali()
    volte, avanzate = scheda.volte_settimanali(tipi, livello, {t["id"] for t in tipi})
    assert avanzate == 0 and volte == {t["id"]: t["volte"][str(livello)] for t in tipi}
    turni = scheda.calendario(volte, 14)
    assert len(turni) == 14 and sorted(map(len, turni), reverse=True) == sorted(attesi, reverse=True)
    for tipo, n in volte.items():
        assert sum(t.count(tipo) for t in turni) == n
    assert all(len(set(t)) == len(t) for t in turni)  # mai due dello stesso tipo in un pasto


ABBINAMENTI = [["uova", "formaggi"], ["legumi", "pesce_conservato"]]


@pytest.mark.parametrize("livello,coppie_attese", [
    (2500, [{"uova", "formaggi"}] * 3 + [{"legumi", "pesce_conservato"}]),
    (2000, [{"uova", "formaggi"}]),
    (1500, []),
])
def test_due_fonti_nello_stesso_pasto_solo_se_abbinate(livello, coppie_attese):
    """Con 15 o 18 porzioni su 14 pasti alcuni pasti ne hanno due: prima gli abbinamenti
    consueti (frittata con formaggio, legumi e tonno), sempre con i conteggi della Tabella."""
    tipi = _tipi_reali()
    volte, _ = scheda.volte_settimanali(tipi, livello, {t["id"] for t in tipi})
    turni = scheda.calendario(volte, 14, ABBINAMENTI)
    assert sorted(map(sorted, (set(t) for t in turni if len(t) == 2))) == \
        sorted(map(sorted, coppie_attese))
    for tipo, n in volte.items():
        assert sum(t.count(tipo) for t in turni) == n


def test_abbinamenti_impossibili_coppie_qualsiasi():
    """Senza formaggi (allergia al latte) l'abbinamento uova-formaggi non si può fare: si usa
    legumi-tonno, poi i due tipi con più porzioni rimaste, sempre diversi tra loro."""
    volte = {"legumi": 3, "uova": 4, "pesce": 3, "carne_bianca": 3, "pesce_conservato": 1,
             "carne_rossa": 2}
    turni = scheda.calendario(volte, 14, ABBINAMENTI)
    doppi = [set(t) for t in turni if len(t) == 2]
    assert len(doppi) == 2 and {"legumi", "pesce_conservato"} in doppi
    assert all(len(d) == 2 for d in doppi)


def test_volte_ridistribuite_entro_il_massimo():
    """A 1500 kcal senza pesce: le 2 volte vanno a uova e carne bianca (margine 2)."""
    tipi = _tipi_reali()
    disponibili = {t["id"] for t in tipi} - {"pesce", "pesce_conservato"}
    volte, avanzate = scheda.volte_settimanali(tipi, 1500, disponibili)
    massimo = {t["id"]: max(t["volte"].values()) for t in tipi}
    assert avanzate == 0 and sum(volte.values()) == 12
    assert volte["uova"] == 3 and volte["carne_bianca"] == 2
    assert all(volte[i] <= massimo[i] for i in volte)


def test_volte_avanzate_quando_tutti_al_massimo():
    tipi = _tipi_reali()
    volte, avanzate = scheda.volte_settimanali(tipi, 2500, {t["id"] for t in tipi} - {"pesce"})
    assert avanzate == 3 and "pesce" not in volte


@pytest.mark.parametrize("nome,termine,atteso", [
    ("Fagioli borlotti secchi", "fagioli", True), ("Fagioli borlotti secchi", "fagiolo", True),
    ("Pasta di semola", "fagioli", False), ("Fragole", "fragola", True),
    ("Uovo di gallina intero", "kiwi", False),
])
def test_esclusione_per_nome(nome, termine, atteso):
    assert scheda.nomina(nome, termine) is atteso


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
    dati = {k: PROFILO[k] for k in ("peso_kg", "altezza_cm", "eta", "sesso",
                                     "allenamenti_settimana", "obiettivo")}
    return calcolo.calcola_fabbisogno(parametri, calcolo.carica_tabella(),
                                      **dati)["fabbisogno"]["energia_kcal"]


def test_numeri_verificati(config, parametri, caplog):
    """Introduzione del modello + tabelle del codice: tutti i numeri sono nella bozza."""
    testo = f"Il tuo fabbisogno è di {_fabbisogno(parametri)} kcal al giorno."
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(_scheda(risposta=testo), config, [HumanMessage("Scheda alimentare")])
    piano = scheda.markdown_piano(_bozza(stato))
    assert stato["risposta"].endswith(testo + "\n\n" + piano + AVVERTENZA_SCHEDA)
    riga = next(r for r in caplog.text.splitlines() if "valori verificati=" in r)
    assert riga.endswith("sconosciuti=[]") and int(riga.split("verificati=")[1].split()[0]) > 20


def test_piano_dal_codice(config):
    modello = _scheda()
    stato = _esegui(modello, config, [HumanMessage("Piano alimentare")])
    risposta = stato["risposta"]
    assert risposta.startswith(INIZIO_SCHEDA + "\n\n**Esclusi dal piano:** nessuno")
    assert stato["introduzione"] == TESTO_SCHEDA
    for parte in ("### Consigli generali", "### Colazione", "### Pranzo e cena",
                  "### Settimana tipo", "Tabella 9.1"):
        assert parte in risposta, parte
    # il modello riceve il riepilogo, senza gli alimenti del piano
    [chiamata] = modello.chiamate_modello
    riepilogo = json.loads(chiamata[1].content)
    assert "piano" not in riepilogo
    assert [p["pasto"] for p in riepilogo["pasti_del_piano"]] == ["colazione", "spuntino",
                                                                  "pranzo e cena", "merenda"]


@pytest.mark.parametrize("riga,atteso", [
    ({"grammi": 50, "nomi": ["Tonno in salamoia, sgocciolato"], "nota": "sgocciolato"},
     "50 g tonno in salamoia (sgocciolato)"),
    ({"grammi": 50, "nomi": ["Ceci secchi"], "nota": "da secco"}, "50 g ceci secchi"),
    ({"grammi": 50, "nomi": ["Lenticchie"], "nota": "da secco"}, "50 g lenticchie (da secco)"),
    ({"grammi": 100, "nomi": ["Manzo (girello)", "Lombo di maiale"]},
     "100 g manzo (girello) o lombo di maiale"),
    ({"grammi": 40, "nomi": ["Special Muesli"], "codice_a_barre": "5010477348678",
      "marca": "The Jordans & Ryvita Company Limited - A Division of ABF Grain Products Limited",
      "nutriscore": "a"},
     "40 g Special Muesli (The Jordans & Ryvita Company Limited), Nutri-Score A"),
])
def test_riga_leggibile(riga, atteso):
    assert scheda.testo_riga(riga) == atteso


def test_titolo_del_modello_tolto(config):
    """Il titolo lo scrive il codice: un titolo Markdown del modello non si ripete."""
    stato = _esegui(_scheda(risposta="# Il tuo piano\n\nEcco il piano per te."), config,
                    [HumanMessage("Piano alimentare")])
    assert stato["introduzione"] == "Ecco il piano per te."
    assert stato["risposta"].startswith(scheda.TITOLO_PIANO + "\n\nEcco il piano per te.")
    assert "# Il tuo piano\n" not in stato["risposta"]


def test_prompt_della_redazione():
    assert "a scelta libera" in SYSTEM_PROMPT_SCHEDA and "introduzione" in SYSTEM_PROMPT_SCHEDA
    assert "titoli" in SYSTEM_PROMPT_SCHEDA
    # obiettivo e livello li mostra il codice nella riga del fabbisogno
    assert "composizione corporea" not in SYSTEM_PROMPT_SCHEDA
    [regola] = [r for r in SYSTEM_PROMPT_SCHEDA.splitlines() if r.startswith("- Non ripetere")]
    assert "obiettivo" in regola and "livello di attività" in regola


def test_avvertenza_senza_mantenimento():
    """Spec scheda-alimentare, «Avvertenza fissa»."""
    assert "mantenimento" not in AVVERTENZA_SCHEDA
    assert "tabella di riferimento" in AVVERTENZA_SCHEDA


def test_regola_dei_pesi_nei_consigli(config):
    stato = _esegui(_scheda(), config, [HumanMessage("Piano alimentare")])
    assert "Pesa gli alimenti a crudo" in stato["risposta"]
    assert "tal quale" not in stato["risposta"] and "parte edibile" not in stato["risposta"]


def test_esclusioni_elencate(config):
    stato = _esegui(_scheda({"allergeni": ["latte", "fagioli"]}), config,
                    [HumanMessage("Piano alimentare")])
    assert "**Esclusi dal piano:** latte, fagioli" in stato["risposta"]


def test_valore_inventato(config):
    stato = _esegui(_scheda(risposta="A pranzo 999 g di pasta."), config,
                    [HumanMessage("Scheda alimentare")])
    assert "999 g" in stato["risposta"] and "⚠" in stato["risposta"]


def test_ricerca_assente(config):
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    linee_guida = _bozza(stato)["linee_guida"]
    assert linee_guida["consultate"] is False and "non sono state consultate" in linee_guida["nota"]
    assert stato["fonti"] == []


def test_nota_ricerca_assente_leggibile(config):
    """Il modello riporta la nota così com'è (serie del 12/12): niente gergo interno."""
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    nota = _bozza(stato)["linee_guida"]["nota"]
    assert "Tabella 9.1" in nota
    assert "configurazione" not in nota and "strumento" not in nota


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


# --- PDF allegato al piano (D27, spec piano-pdf) ---------------------------------------

def test_pdf_allegato_al_piano(config):
    stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    allegato = stato["allegato"]
    assert allegato["nome"] == "piano-alimentare.pdf"
    assert allegato["tipo"] == "application/pdf"
    assert base64.b64decode(allegato["contenuto_base64"]).startswith(b"%PDF-")


def test_niente_pdf_fuori_dal_piano(config):
    modello = ModelloFinto([AIMessage("Nutri-Score E.")], [EsitoRouterFinto("in_ambito")])
    stato = _esegui(modello, config, [HumanMessage("Che Nutri-Score ha l'Oreo?")])
    assert stato.get("allegato") is None


def test_niente_pdf_quando_mancano_i_dati(config):
    stato = _esegui(_scheda({"eta": None}), config, [HumanMessage("Scheda alimentare")])
    assert stato.get("bozza") is None and stato.get("allegato") is None


def test_pdf_non_riuscito_piano_in_chat(config, monkeypatch, caplog):
    def guasto(*argomenti, **opzioni):
        raise RuntimeError("font mancante")
    monkeypatch.setattr(piano_pdf, "crea_pdf", guasto)
    with caplog.at_level(logging.WARNING):
        stato = _esegui(_scheda(), config, [HumanMessage("Scheda alimentare")])
    assert stato["allegato"] is None
    assert stato["risposta"].startswith(INIZIO_SCHEDA)
    assert "pdf non creato" in caplog.text


def test_note_del_controllo_anche_nel_pdf(config, monkeypatch):
    ricevute = []
    originale = piano_pdf.crea_pdf

    def spia(bozza, introduzione, data, note="", **opzioni):
        ricevute.append((introduzione, note))
        return originale(bozza, introduzione, data, note=note, **opzioni)
    monkeypatch.setattr(piano_pdf, "crea_pdf", spia)
    stato = _esegui(_scheda(risposta="A pranzo 999 g di pasta."), config,
                    [HumanMessage("Scheda alimentare")])
    [(introduzione, note)] = ricevute
    assert introduzione == "A pranzo 999 g di pasta."
    assert "999 g" in note and "⚠" in note and note in stato["risposta"]
    assert AVVERTENZA_SCHEDA not in note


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
