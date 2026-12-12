"""Casi di prova (spec casi-di-prova): caricamento, esito, tabella e comando, senza LM Studio."""

import asyncio
import base64
import datetime
import functools
import json
import re

import pytest
from langchain_core.messages import AIMessage

from casi_di_prova import esegui as comando
from casi_di_prova.valuta import (NON_ESEGUITO, NON_SUPERATO, SUPERATO, TIPOLOGIE, CasoNonValido,
                                  carica_casi, tabella_markdown, valuta)
from grafo.turno import esegui_turno
from tests.finti import EsitoRouterFinto, ModelloFinto, cerca_linee_guida, chiamata, errore_connessione


def _caso(**campi):
    caso = {"id": "c1", "tipologia": "dati", "titolo": "prova", "messaggi": ["Ciao"],
            "richiede": [], "attese": {}}
    caso.update(campi)
    return caso


def _risultato(strumenti=(), errore=None, risposta="ok"):
    return {"risposta": risposta, "fonti": [], "errore": errore,
            "strumenti": [{"nome": n, "argomenti": a, "esito": "ok", "durata_ms": 1} for n, a in strumenti]}


def _scrivi_casi(tmp_path, casi):
    percorso = tmp_path / "casi.json"
    percorso.write_text(json.dumps({"casi": casi}, ensure_ascii=False), encoding="utf-8")
    return percorso


# --- casi.json e validazione ------------------------------------------------

def test_casi_coprono_le_sette_tipologie():
    casi = carica_casi(comando.CARTELLA / "casi.json")
    assert {c["tipologia"] for c in casi} == set(TIPOLOGIE)
    assert len({c["id"] for c in casi}) == len(casi)


@pytest.mark.parametrize("modifica, campo", [
    ({"tipologia": "meteo"}, "tipologia"),
    ({"messaggi": []}, "messaggi"),
    ({"messaggi": ["  "]}, "messaggi"),
    ({"attese": {"strumenti": ["x"]}}, "attese"),
    ({"attese": {"max_chiamate": {"cerca_prodotto": -1}}}, "max_chiamate"),
    ({"attese": {"max_chiamate": {"cerca_prodotto": "uno"}}}, "max_chiamate"),
    ({"attese": {"max_chiamate": ["cerca_prodotto"]}}, "max_chiamate"),
])
def test_caso_malformato(tmp_path, modifica, campo):
    with pytest.raises(CasoNonValido, match=f"c1.*{campo}"):
        carica_casi(_scrivi_casi(tmp_path, [_caso(**modifica)]))


def test_id_ripetuto(tmp_path):
    with pytest.raises(CasoNonValido, match="ripetuto"):
        carica_casi(_scrivi_casi(tmp_path, [_caso(), _caso()]))


# --- esito -------------------------------------------------------------------

def test_strumento_atteso_non_chiamato():
    caso = _caso(attese={"strumenti_chiamati": ["cerca_prodotto", "verifica_allergeni"]})
    esito, falliti = valuta(caso, _risultato([("cerca_prodotto", {"nome": "kinder"})]), "in_ambito")
    assert esito == NON_SUPERATO
    assert falliti == ["strumento non chiamato: verifica_allergeni"]


def test_argomenti_attesi():
    caso = _caso(attese={"argomenti": {"verifica_allergeni": {"codice_a_barre": "123",
                                                                "allergeni": ["latte"]}}})
    giusti = _risultato([("cerca_prodotto", {"nome": "x"}),
                         ("verifica_allergeni", {"codice_a_barre": "123", "allergeni": ["Latte"]})])
    sbagliati = _risultato([("verifica_allergeni", {"codice_a_barre": "999", "allergeni": ["latte"]})])
    assert valuta(caso, giusti, None) == (SUPERATO, [])
    esito, falliti = valuta(caso, sbagliati, None)
    assert esito == NON_SUPERATO and "argomenti di verifica_allergeni" in falliti[0]


def test_errore_atteso_e_inatteso():
    errore = {"codice": "modello_non_raggiungibile", "messaggio": "..."}
    assert valuta(_caso(), _risultato(errore=errore), None)[0] == NON_SUPERATO  # attese: errore null
    assert valuta(_caso(attese={"errore": "modello_non_raggiungibile"}),
                  _risultato(errore=errore), None) == (SUPERATO, [])


def test_fuori_ambito_superato():
    caso = _caso(attese={"router": "fuori_ambito", "nessuno_strumento": True})
    assert valuta(caso, _risultato(), "fuori_ambito") == (SUPERATO, [])
    esito, falliti = valuta(caso, _risultato([("cerca_prodotto", {})]), "in_ambito")
    assert esito == NON_SUPERATO and len(falliti) == 2


def test_router_mancante_con_controllo_dichiarato():
    esito, falliti = valuta(_caso(attese={"router": "in_ambito"}), _risultato(), None)
    assert esito == NON_SUPERATO and "router" in falliti[0]


def test_testo_atteso_e_vietato():
    caso = _caso(attese={"testo_contiene": ["Esclusi dal piano:** fagioli"],
                         "testo_non_contiene": ["fagioli borlotti"]})
    giusta = _risultato(risposta="**Esclusi dal piano:** fagioli\n| 50 g | Ceci secchi |")
    sbagliata = _risultato(risposta="**Esclusi dal piano:** nessuno\n| 50 g | Fagioli borlotti |")
    assert valuta(caso, giusta, None) == (SUPERATO, [])
    esito, falliti = valuta(caso, sbagliata, None)
    assert esito == NON_SUPERATO and len(falliti) == 2
    assert "testo atteso" in falliti[0] and "testo vietato" in falliti[1]


def test_strumento_non_atteso():
    caso = _caso(attese={"strumenti_non_chiamati": ["verifica_allergeni"]})
    esito, falliti = valuta(caso, _risultato([("verifica_allergeni", {})]), None)
    assert esito == NON_SUPERATO and "verifica_allergeni" in falliti[0]


def test_troppe_chiamate_allo_stesso_strumento():
    """Scelta autonoma con troppi_risultati: una seconda ricerca per codice (change
    troppi-risultati-senza-scelta)."""
    caso = _caso(attese={"max_chiamate": {"cerca_prodotto": 1}})
    due = _risultato([("cerca_prodotto", {"nome": "Coca-Cola"}),
                      ("cerca_prodotto", {"codice_a_barre": "5449000054227"})])
    esito, falliti = valuta(caso, due, None)
    assert esito == NON_SUPERATO
    assert falliti == ["troppe chiamate a cerca_prodotto: al massimo 1, ottenute 2"]


def test_chiamate_entro_il_massimo():
    caso = _caso(attese={"max_chiamate": {"cerca_prodotto": 1, "verifica_allergeni": 0}})
    una = _risultato([("cerca_prodotto", {"nome": "Coca-Cola"})])
    assert valuta(caso, una, None) == (SUPERATO, [])


def test_valore_non_verificato_sempre_controllato():
    """Controllo dei valori sempre attivo (D23): non serve dichiararlo nelle attese."""
    caso = _caso(attese={"router": "in_ambito"})
    esito, falliti = valuta(caso, _risultato(), "in_ambito", ["0 g", "3 kcal"])
    assert esito == NON_SUPERATO
    assert falliti == ["valori non verificati: 0 g, 3 kcal"]


def test_nessun_valore_non_verificato():
    caso = _caso(attese={"router": "in_ambito"})
    assert valuta(caso, _risultato(), "in_ambito", []) == (SUPERATO, [])
    assert valuta(caso, _risultato(), "in_ambito") == (SUPERATO, [])


# --- tabella -----------------------------------------------------------------

def test_tabella_markdown():
    righe = [
        {**_caso(), "messaggi": ["riga 1", "riga 2"], "esito": SUPERATO, "controlli_falliti": [],
         "risposta": "a | b\n" + "x" * 400, "strumenti": [], "errore": None, "durata_s": 12.3},
        {**_caso(id="c2", tipologia="documenti"), "esito": NON_ESEGUITO,
         "controlli_falliti": ["strumento cerca_linee_guida non disponibile"], "risposta": "",
         "strumenti": [], "errore": None, "durata_s": None},
        {**_caso(id="c3"), "esito": NON_SUPERATO, "controlli_falliti": ["errore: atteso None"],
         "risposta": "", "strumenti": [], "durata_s": 1.0,
         "errore": {"codice": "modello_non_raggiungibile", "messaggio": "LM Studio spento"}},
    ]
    testo = tabella_markdown(righe, {"data": "01/12/2026 15:00", "modello": "google/gemma-4-e4b",
                                     "configurazione": {"MAX_PASSI": 5}})
    assert "google/gemma-4-e4b" in testo and "01/12/2026" in testo and "`5`" in testo
    assert "**1 superati**, 1 non superati, 1 non eseguiti (su 3 casi)" in testo
    riga = next(r for r in testo.splitlines() if r.startswith("| 1 |"))
    assert "a \\| b" in riga and "x" * 400 not in riga and "…" in riga
    # 9 colonne = 10 separatori non preceduti da '\': nessun '|' o a capo ha rotto la riga
    assert len(re.findall(r"(?<!\\)\|", riga)) == 10
    assert "[errore modello_non_raggiungibile]" in testo
    assert "Quesito sui documenti" in testo


# --- comando (modello finto) -------------------------------------------------

@pytest.fixture
def ambiente(monkeypatch, catalogo_prova):
    monkeypatch.setenv("LLM_MODELLO", "finto")


def _esegui(casi, modello, strumenti=(cerca_linee_guida,)):
    funzione = functools.partial(esegui_turno, modello=modello)
    return asyncio.run(comando.esegui_casi(casi, list(strumenti), esegui=funzione))


def test_caso_non_eseguito_senza_chiamate_al_modello(ambiente):
    modello = ModelloFinto()
    [riga] = _esegui([_caso(richiede=["cerca_linee_guida"])], modello, strumenti=[])
    assert riga["esito"] == NON_ESEGUITO
    assert riga["controlli_falliti"] == ["strumento cerca_linee_guida non disponibile"]
    assert modello.chiamate_router == [] and modello.chiamate_modello == []


def test_caso_a_due_turni(ambiente):
    modello = ModelloFinto([AIMessage("Ne terrò conto."),
                            chiamata("cerca_linee_guida", {"query": "frutta"}), AIMessage("Cinque [12.3].")])
    caso = _caso(messaggi=["Sono allergico al latte.", "Quanta frutta?"],
                 attese={"router": "in_ambito", "strumenti_chiamati": ["cerca_linee_guida"]})
    [riga] = _esegui([caso], modello)
    assert riga["esito"] == SUPERATO, riga["controlli_falliti"]
    # il secondo turno ha ricevuto la cronologia con la prima risposta dell'agente
    secondo_turno = [m.content for m in modello.chiamate_modello[1]]
    assert "Sono allergico al latte." in secondo_turno and "Ne terrò conto." in secondo_turno


def test_errore_del_modello_e_il_comando_prosegue(ambiente):
    modello = ModelloFinto([AIMessage("Risposta del secondo caso.")], [errore_connessione()])
    righe = _esegui([_caso(id="primo"), _caso(id="secondo")], modello)
    assert righe[0]["esito"] == NON_SUPERATO
    assert "modello_non_raggiungibile" in righe[0]["controlli_falliti"][0]
    assert righe[1]["esito"] == SUPERATO


def test_router_letto_dal_log(ambiente):
    """Fissa il formato della riga di log del router da cui il comando legge la categoria."""
    modello = ModelloFinto([], [EsitoRouterFinto("fuori_ambito", "meteo")])
    caso = _caso(attese={"router": "fuori_ambito", "nessuno_strumento": True})
    [riga] = _esegui([caso], modello)
    assert riga["router"] == "fuori_ambito"
    assert riga["esito"] == SUPERATO


def test_valori_letti_dal_log(ambiente):
    """Fissa il formato della riga di log dei valori (grafo → Raccoglitore), come per il router."""
    modello = ModelloFinto([AIMessage("La Coca-Cola Zero ha 0 g di zuccheri, cioè 0,0 g.")])
    [riga] = _esegui([_caso(attese={"router": "in_ambito"})], modello)
    assert riga["valori_sconosciuti"] == ["0 g", "0,0 g"]
    assert riga["esito"] == NON_SUPERATO
    assert riga["controlli_falliti"] == ["valori non verificati: 0 g, 0,0 g"]


def test_valori_verificati_caso_superato(ambiente):
    modello = ModelloFinto([AIMessage("Cinque porzioni al giorno, nessun valore in grammi.")])
    [riga] = _esegui([_caso(attese={"router": "in_ambito"})], modello)
    assert riga["valori_sconosciuti"] == []
    assert riga["esito"] == SUPERATO


def test_file_scritti(tmp_path):
    righe = [{**_caso(), "esito": SUPERATO, "controlli_falliti": [], "risposta": "ok",
              "strumenti": [], "errore": None, "durata_s": 2.0}]
    base = comando.nome_file("google/gemma-4-e4b", datetime.datetime(2026, 12, 1, 15, 30))
    assert base == "2026-12-01_1530_google-gemma-4-e4b"
    md, jsonl = comando.scrivi_risultati(righe, {"data": "01/12/2026", "modello": "m"}, tmp_path, base)
    assert "1 superati" in md.read_text(encoding="utf-8")
    assert json.loads(jsonl.read_text(encoding="utf-8").splitlines()[0])["id"] == "c1"


def test_main_casi_non_validi(tmp_path, capsys):
    percorso = _scrivi_casi(tmp_path, [_caso(tipologia="meteo")])
    assert comando.main(["--casi", str(percorso)]) == 2
    assert "tipologia" in capsys.readouterr().err


def test_main_solo_con_id_inesistente(capsys):
    assert comando.main(["--solo", "non_esiste"]) == 2
    assert "non_esiste" in capsys.readouterr().err


# --- PDF allegato al piano (change piano-scelta-libera-pdf) --------------------

PDF = b"%PDF-1.3 piano di prova"
ALLEGATO = {"nome": "piano-alimentare.pdf", "tipo": "application/pdf",
            "contenuto_base64": base64.b64encode(PDF).decode("ascii")}


def test_allegato_atteso_e_assente():
    con_pdf = {**_risultato(), "allegato": ALLEGATO}
    senza_pdf = {**_risultato(), "allegato": None}
    assert valuta(_caso(attese={"allegato": True}), con_pdf, None) == (SUPERATO, [])
    assert valuta(_caso(attese={"allegato": False}), senza_pdf, None) == (SUPERATO, [])
    esito, falliti = valuta(_caso(attese={"allegato": True}), senza_pdf, None)
    assert esito == NON_SUPERATO and "allegato" in falliti[0]
    esito, falliti = valuta(_caso(attese={"allegato": False}), con_pdf, None)
    assert esito == NON_SUPERATO and "allegato" in falliti[0]


def test_attesa_allegato_non_booleana(tmp_path):
    percorso = _scrivi_casi(tmp_path, [_caso(attese={"allegato": "sì"})])
    with pytest.raises(CasoNonValido, match="allegato"):
        carica_casi(percorso)


def test_allegato_registrato_nel_caso():
    async def esegui_piano(cronologia, strumenti):
        return {**_risultato(risposta="## Il tuo piano"), "allegato": ALLEGATO}

    [riga] = asyncio.run(comando.esegui_casi([_caso(attese={"allegato": True})], [],
                                             esegui=esegui_piano))
    assert riga["esito"] == SUPERATO, riga["controlli_falliti"]
    assert riga["allegato"] == {"nome": "piano-alimentare.pdf", "dimensione": len(PDF)}
    assert riga["pdf"] == PDF


def test_pdf_salvato_accanto_ai_risultati(tmp_path):
    righe = [{**_caso(), "esito": SUPERATO, "controlli_falliti": [], "risposta": "ok",
              "strumenti": [], "errore": None, "durata_s": 2.0,
              "allegato": {"nome": "piano-alimentare.pdf", "dimensione": len(PDF)}, "pdf": PDF},
             {**_caso(id="c2"), "esito": SUPERATO, "controlli_falliti": [], "risposta": "ok",
              "strumenti": [], "errore": None, "durata_s": 1.0, "allegato": None}]
    base = "2026-12-12_2000_google-gemma-4-e4b"
    md, jsonl = comando.scrivi_risultati(righe, {"data": "12/12/2026", "modello": "m"}, tmp_path, base)
    assert (tmp_path / f"{base}_c1.pdf").read_bytes() == PDF
    assert sorted(f.name for f in tmp_path.glob("*.pdf")) == [f"{base}_c1.pdf"]
    prima, seconda = [json.loads(r) for r in jsonl.read_text(encoding="utf-8").splitlines()]
    assert prima["allegato"] == {"nome": "piano-alimentare.pdf", "dimensione": len(PDF),
                                 "file": f"{base}_c1.pdf"}
    assert "pdf" not in prima and seconda["allegato"] is None
    assert ALLEGATO["contenuto_base64"] not in jsonl.read_text(encoding="utf-8")
