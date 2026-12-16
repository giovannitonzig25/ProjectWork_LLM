"""Piano a scelta libera (change piano-scelta-libera-pdf): modello `bozza["piano"]` e Markdown.

La composizione usa la tabella degli alimenti vera (config/alimenti.json) e il catalogo di
prova; gli strumenti sono chiamati direttamente, senza grafo né modello.
"""

import asyncio
import json
import math

import pytest

from grafo import scheda, valori
from mcp_prodotti import strumenti as strumenti_prodotti
from mcp_scheda import calcolo
from mcp_scheda import strumenti as strumenti_scheda

# fabbisogno vicino a 1500, 2000 e 2500 kcal (tabella di riferimento) e uno alto, per chi si
# allena molto e vuole la massa: 1550, 1975, 2375 e 3503 kcal
PROFILI = {
    "1500": {"eta": 60, "sesso": "f", "peso_kg": 50, "altezza_cm": 158,
             "allenamenti_settimana": 3, "obiettivo": "mantenimento"},
    "2000": {"eta": 30, "sesso": "f", "peso_kg": 60, "altezza_cm": 165,
             "allenamenti_settimana": 3, "obiettivo": "mantenimento"},
    "2500": {"eta": 30, "sesso": "m", "peso_kg": 80, "altezza_cm": 185,   # 2450 kcal
             "allenamenti_settimana": 3, "obiettivo": "mantenimento"},
    "palestra": {"eta": 30, "sesso": "m", "peso_kg": 85, "altezza_cm": 185,
                 "allenamenti_settimana": 5, "obiettivo": "massa"},
}
# profili dei test di invariante: livelli, un'allergia UE, un alimento fuori dai 14 UE
CASI = [("1500", [], []), ("2000", [], []), ("2500", [], []), ("palestra", [], []),
        ("2000", ["latte"], []), ("2500", [], ["fagioli"])]


@pytest.fixture
def parametri(tmp_path, monkeypatch, catalogo_prova):
    """Parametri reali con i candidati del catalogo di prova; tabella degli alimenti vera."""
    monkeypatch.delenv("ALIMENTI_PATH", raising=False)
    dati = calcolo.carica_parametri()
    dati["candidati_catalogo"] = {"cereali": ["8000000000042", "8000000000059"],
                                  "yogurt": ["8000000000066"]}
    percorso = tmp_path / "ripartizione.json"
    percorso.write_text(json.dumps(dati), encoding="utf-8")
    monkeypatch.setenv("RIPARTIZIONE_PATH", str(percorso))
    return dati


async def _chiama(nome: str, argomenti: dict) -> dict:
    funzioni = {"calcola_fabbisogno": strumenti_scheda.calcola_fabbisogno,
                "cerca_alimento": strumenti_scheda.cerca_alimento,
                "cerca_prodotto": strumenti_prodotti.cerca_prodotto,
                "verifica_allergeni": strumenti_prodotti.verifica_allergeni}
    return funzioni[nome](**argomenti)


def _componi(parametri, livello="2000", allergeni=(), evitare=()) -> dict:
    profilo = scheda.ProfiloUtente(**PROFILI[livello])
    esito = {"esito": "completo", "allergeni": list(allergeni), "evitare": list(evitare)}
    risultato = asyncio.run(scheda.componi(profilo, esito, parametri, _chiama, None))
    assert risultato["esito"] == "ok", risultato
    return risultato["bozza"]


def _tabella() -> dict:
    percorso = calcolo.CARTELLA_AGENTE / "config" / "alimenti.json"
    return {v["nome"]: v for v in json.loads(percorso.read_text(encoding="utf-8"))["alimenti"]}


def _sezione(bozza, tipo):
    return [p for p in bozza["piano"]["pasti"] if p["tipo"] == tipo]


def _righe(bozza):
    """Tutte le righe con una quantità del piano."""
    for pasto in bozza["piano"]["pasti"]:
        for alternativa in pasto.get("alternative", []):
            yield from alternativa["righe"]
        yield from pasto.get("opzioni", [])
        yield from pasto.get("carboidrati", [])
        for proteina in pasto.get("proteine", []):
            yield from proteina["righe"]
        yield from pasto.get("condimento", [])


# --- struttura ----------------------------------------------------------------------------

def test_struttura_del_piano(parametri):
    bozza = _componi(parametri)
    piano = bozza["piano"]
    assert [p["nome"] for p in piano["pasti"]] == ["colazione", "spuntino", "pranzo e cena",
                                                    "merenda"]
    [colazione] = _sezione(bozza, "alternative")
    assert len(colazione["alternative"]) >= 3
    for pasto in _sezione(bozza, "a_scelta"):
        assert len(pasto["opzioni"]) >= 3
    [principale] = _sezione(bozza, "principale")
    assert len(principale["carboidrati"]) >= 3 and principale["proteine"]
    assert principale["condimento"] and principale["verdure"]
    assert [g["giorno"] for g in piano["settimana_tipo"]["giorni"]] == \
        parametri["settimana"]["giorni"]
    assert piano["consigli"]
    assert "giorni" not in bozza


def test_stesso_profilo_stesso_piano(parametri):
    assert _componi(parametri, "2500") == _componi(parametri, "2500")


def test_quote_dei_pasti(parametri):
    bozza = _componi(parametri)
    pasti = calcolo.calcola_fabbisogno(parametri, calcolo.carica_tabella(), **PROFILI["2000"])["pasti"]
    quote = {p["nome"]: p["energia_kcal"] for p in bozza["piano"]["pasti"]}
    assert quote["colazione"] == pasti["colazione"]["energia_kcal"]
    assert quote["spuntino"] == pasti["spuntino"]["energia_kcal"]
    assert quote["pranzo e cena"] == round((pasti["pranzo"]["energia_kcal"]
                                            + pasti["cena"]["energia_kcal"]) / 2)


@pytest.mark.parametrize("livello", list(PROFILI))
def test_alternative_equivalenti(parametri, livello):
    bozza = _componi(parametri, livello)
    tolleranza = parametri["piano"]["tolleranza_alternative"]
    tabella = _tabella()
    for pasto in _sezione(bozza, "alternative"):
        for alternativa in pasto["alternative"]:
            assert abs(alternativa["energia_kcal"] - pasto["energia_kcal"]) \
                <= tolleranza * pasto["energia_kcal"]
            assert alternativa["energia_kcal"] == sum(r["energia_kcal"]
                                                      for r in alternativa["righe"])
    for pasto in _sezione(bozza, "a_scelta"):
        for opzione in pasto["opzioni"]:
            assert abs(opzione["energia_kcal"] - pasto["energia_kcal"]) \
                <= tolleranza * pasto["energia_kcal"]
            if opzione.get("codice_a_barre") is None:
                [nome] = opzione["nomi"]
                kcal = opzione["grammi"] * tabella[nome]["valori_100g"]["energia_kcal"] / 100
                assert opzione["energia_kcal"] == round(kcal)


@pytest.mark.parametrize("livello", list(PROFILI))
def test_carboidrati_equivalenti(parametri, livello):
    bozza = _componi(parametri, livello)
    [principale] = _sezione(bozza, "principale")
    obiettivo = principale["quota_carboidrati"]["energia_kcal"]
    tabella = _tabella()
    nomi = [n for riga in principale["carboidrati"] for n in riga["nomi"]]
    assert len(nomi) == len(set(nomi)) >= 3
    for riga in principale["carboidrati"]:
        assert riga["grammi"] % 5 == 0
        for nome in riga["nomi"]:
            kcal_100 = tabella[nome]["valori_100g"]["energia_kcal"]
            # arrotondamento a 5 g: al più 2,5 g di differenza
            assert abs(riga["grammi"] * kcal_100 / 100 - obiettivo) <= 2.5 * kcal_100 / 100 + 1


def test_carboidrati_della_media_settimanale(parametri):
    """kcal dei carboidrati = quota − media settimanale delle proteine − condimento − verdura."""
    bozza = _componi(parametri)
    [principale] = _sezione(bozza, "principale")
    componenti = principale["componenti_kcal"]
    assert principale["quota_carboidrati"]["energia_kcal"] == round(
        principale["energia_kcal"] - componenti["fonti_proteiche"] - componenti["condimento"]
        - componenti["verdura"])


def test_uova_due_per_pasto(parametri):
    bozza = _componi(parametri, "2000")
    [principale] = _sezione(bozza, "principale")
    [uova] = [p for p in principale["proteine"] if p["tipo"] == "uova"]
    assert uova["porzioni_per_pasto"] == 2
    assert [(r["grammi"], r["pezzi"]) for r in uova["righe"]] == [(100, "2 uova")]
    assert uova["volte"] == 2   # Tabella 9.1, colonna 2000: 3 uova -> 2 pasti da 2


# --- settimana tipo -----------------------------------------------------------------------

def _conteggi(bozza) -> dict:
    conteggi = {}
    for giorno in bozza["piano"]["settimana_tipo"]["giorni"]:
        for pasto in ("pranzo", "cena"):
            for etichetta in giorno[pasto]:
                conteggi[etichetta] = conteggi.get(etichetta, 0) + 1
    return conteggi


@pytest.mark.parametrize("livello,colonna", [("1500", 1500), ("2000", 2000), ("2500", 2500)])
def test_settimana_tipo_dalla_tabella_9_1(parametri, livello, colonna):
    bozza = _componi(parametri, livello)
    settimana = bozza["piano"]["settimana_tipo"]
    assert settimana["livello"]["energia_kcal"] == colonna
    conteggi = _conteggi(bozza)
    for tipo in parametri["fonti_proteiche"]["tipi"]:
        volte = tipo["volte"][str(colonna)]
        per_pasto = tipo.get("porzioni_per_pasto", 1)
        attese = volte if per_pasto == 1 else min(math.ceil(volte / per_pasto),
                                                  tipo["massimo_settimanale"] // per_pasto)
        assert conteggi.get(tipo["etichetta"], 0) == attese, tipo["id"]
    [principale] = _sezione(bozza, "principale")
    assert {p["etichetta"]: p["volte"] for p in principale["proteine"]} == \
        {k: v for k, v in conteggi.items()}


def test_pasti_senza_fonte_proteica_a_1500(parametri):
    settimana = _componi(parametri, "1500")["piano"]["settimana_tipo"]
    vuoti = [p for g in settimana["giorni"] for p in (g["pranzo"], g["cena"]) if not p]
    assert len(vuoti) == 3
    assert "Tabella 9.1" in settimana["note"][0]


def test_coppie_abbinate_a_2500(parametri):
    settimana = _componi(parametri, "2500")["piano"]["settimana_tipo"]
    coppie = [p for g in settimana["giorni"] for p in (g["pranzo"], g["cena"]) if len(p) == 2]
    assert sorted(coppie) == sorted([["Uova", "Formaggi"], ["Legumi", "Pesce conservato"]])
    assert any("intere" in n for n in settimana["note"])


# --- esclusioni ---------------------------------------------------------------------------

def test_allergia_al_latte(parametri):
    bozza = _componi(parametri, "2000", allergeni=["latte"])
    tabella = _tabella()
    for riga in _righe(bozza):
        assert riga.get("codice_a_barre") is None or riga["codice_a_barre"] != "8000000000066"
        for nome in riga["nomi"]:
            if nome in tabella:
                assert "latte" not in tabella[nome]["allergeni"], nome
    assert "Formaggi" not in _conteggi(bozza)


def test_fagioli_da_evitare(parametri):
    bozza = _componi(parametri, "2500", evitare=["fagioli"])
    nomi = [n for riga in _righe(bozza) for n in riga["nomi"]]
    assert nomi and not any("fagiol" in n.lower() for n in nomi)
    assert any(r.get("codice_a_barre") for r in _righe(bozza)) is False


def test_poche_alternative_con_avviso(parametri):
    bozza = _componi(parametri, "2000", allergeni=["glutine", "latte"])
    [colazione] = _sezione(bozza, "alternative")
    assert len(colazione["alternative"]) < 3
    assert any("alternative" in a and "colazione" in a for a in bozza["avvisi"])


@pytest.mark.parametrize("livello", ["1500", "2000", "2500", "palestra"])
def test_frutta_sempre_tra_spuntino_e_merenda(parametri, livello):
    """Se il primo frutto supera la porzione massima (es. 400 g di arance a 2748 kcal),
    si prova il frutto successivo invece di togliere la frutta dallo spuntino."""
    gruppi = {nome: voce["gruppo"] for nome, voce in _tabella().items()}
    bozza = _componi(parametri, livello)
    for pasto in _sezione(bozza, "a_scelta"):
        frutta = [o for o in pasto["opzioni"] if gruppi.get(o["nomi"][0]) == "frutta"]
        assert frutta, (pasto["nome"], [o["nomi"] for o in pasto["opzioni"]])


# --- consigli -----------------------------------------------------------------------------

def test_consigli_con_la_pagina_e_senza_quantita(parametri):
    consigli = _componi(parametri)["piano"]["consigli"]
    assert any((c.get("fonte") or "").startswith("Linee guida CREA 2018, p.") for c in consigli)
    testi = " ".join(c["testo"] for c in consigli)
    assert "crudo" in testi and "dimezza" in testi
    for consiglio in consigli:
        assert valori.estrai(consiglio["testo"]) == [], consiglio["testo"]
        assert "[" not in consiglio["testo"]


# --- Markdown -----------------------------------------------------------------------------

@pytest.mark.parametrize("livello,allergeni,evitare", CASI)
def test_markdown_senza_valori_sconosciuti(parametri, livello, allergeni, evitare):
    bozza = _componi(parametri, livello, allergeni, evitare)
    testo = scheda.markdown_piano(bozza)
    _, sconosciuti = valori.verifica(testo, valori.riferimenti([scheda.bozza_json(bozza)]))
    assert sconosciuti == []
    assert len(testo) < 6000


@pytest.mark.parametrize("livello,allergeni,evitare", CASI)
def test_una_quantita_per_riga(parametri, livello, allergeni, evitare):
    testo = scheda.markdown_piano(_componi(parametri, livello, allergeni, evitare))
    for riga in testo.splitlines():
        quantita = valori.estrai(riga)
        assert len(quantita) <= 1, riga
        voce = riga.lstrip()
        if quantita and voce.startswith("- "):
            assert voce[2:].startswith(quantita[0][0]), riga


def test_markdown_del_piano(parametri):
    testo = scheda.markdown_piano(_componi(parametri, "2000", allergeni=["latte"]))
    for parte in ("**Esclusi dal piano:** latte", "**Fabbisogno:**", "### Consigli generali",
                  "### Colazione", "**Alternativa n. 1**", "### Spuntino", "### Pranzo e cena",
                  "**Carboidrati**", "**Proteine**", "**Condimento**", "### Merenda",
                  "### Settimana tipo", "| Giorno | Pranzo | Cena |",
                  "Linee guida CREA 2018, p."):
        assert parte in testo, parte
    assert testo.index("Esclusi dal piano") < testo.index("### Consigli generali") \
        < testo.index("### Colazione")


def test_markdown_fabbisogno_con_obiettivo(parametri):
    bozza = _componi(parametri, "palestra")
    assert bozza["fabbisogno"]["energia_kcal"] == 3239
    testo = scheda.markdown_piano(bozza)
    assert ("**Fabbisogno:** 3239 kcal al giorno · obiettivo: aumento della massa muscolare · "
            "attività: molto attivo") in testo
    assert "massa grassa" not in testo


def test_testo_riga():
    assert scheda.testo_riga({"grammi": 120, "nomi": ["Pasta di semola", "Riso brillato"]}) == \
        "120 g pasta di semola o riso brillato"
    assert scheda.testo_riga({"grammi": 150, "nomi": ["Merluzzo o nasello", "Salmone",
                                                      "Orata d'allevamento, filetti"]}) == \
        "150 g merluzzo o nasello, salmone o orata d'allevamento (filetti)"
    assert scheda.testo_riga({"grammi": 50, "nomi": ["Tonno in salamoia, sgocciolato"],
                              "nota": "sgocciolato"}) == "50 g tonno in salamoia (sgocciolato)"
    assert scheda.testo_riga({"grammi": 100, "nomi": ["Uovo di gallina intero"],
                              "pezzi": "2 uova"}) == "100 g uovo di gallina intero (2 uova)"
    assert scheda.testo_riga({"grammi": 125, "nomi": ["Yogurt greco bianco"],
                              "marca": "Latteria Alpina - Gruppo X", "nutriscore": "a",
                              "codice_a_barre": "8000000000066"}) == \
        "125 g Yogurt greco bianco (Latteria Alpina), Nutri-Score A"
