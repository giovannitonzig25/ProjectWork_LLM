"""Ciclo modello ⇄ strumenti con modello finto (spec ciclo-agente, Lez. 8 p.24)."""

import asyncio
import json
import logging

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from grafo import configurazione
from grafo.grafo import crea_grafo, stato_iniziale
from tests.finti import (
    EsitoRouterFinto, ModelloFinto, cerca_linee_guida, chiamata, strumento_guasto,
    strumento_validazione,
)


@tool
async def cerca_prodotto(codice_a_barre: str) -> dict:
    """Cerca un prodotto (finto)."""
    return {"esito": "ok", "prodotti": [{"codice_a_barre": codice_a_barre, "nome": "Oreo Original"}]}


@tool
async def verifica_allergeni(codice_a_barre: str, allergeni: list[str]) -> dict:
    """Verifica allergeni (finto)."""
    return {"esito": "ok", "risultati": [{"allergene": a, "esito": "assente"} for a in allergeni]}


STRUMENTI = [cerca_prodotto, verifica_allergeni, cerca_linee_guida, strumento_guasto, strumento_validazione]


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setenv("LLM_MODELLO", "finto")
    monkeypatch.setenv("MAX_PASSI", "3")
    return configurazione.carica()


def _esegui(risposte, config, domanda="domanda"):
    modello = ModelloFinto(risposte)
    grafo = crea_grafo(modello, STRUMENTI, config)
    stato = asyncio.run(grafo.ainvoke(stato_iniziale([HumanMessage(domanda)])))
    return stato, modello


def _risultati_strumenti(stato):
    return [json.loads(m.content) for m in stato["messages"] if isinstance(m, ToolMessage)]


# --- ciclo e condizione di arresto ------------------------------------------

def test_risposta_senza_strumenti(config):
    stato, modello = _esegui([AIMessage("Ciao! Come posso aiutarti?")], config)
    assert stato["risposta"] == "Ciao! Come posso aiutarti?"
    assert stato["strumenti_usati"] == [] and stato["passi"] == 0
    assert modello.strumenti_collegati == [s.name for s in STRUMENTI]


def test_quesito_sui_dati(config):
    stato, modello = _esegui([
        chiamata("cerca_prodotto", {"codice_a_barre": "7622300336738"}),
        AIMessage("L'Oreo Original (7622300336738) ha Nutri-Score E."),
    ], config)
    assert stato["passi"] == 1
    assert stato["strumenti_usati"][0]["nome"] == "cerca_prodotto"
    # il risultato è tornato al modello come ToolMessage collegato alla richiesta
    ultimo_input = modello.chiamate_modello[1][-1]
    assert isinstance(ultimo_input, ToolMessage) and ultimo_input.tool_call_id == "call_1"
    assert "Oreo Original" in ultimo_input.content


def test_due_strumenti_in_sequenza(config):
    stato, _ = _esegui([
        chiamata("cerca_prodotto", {"codice_a_barre": "7622300336738"}, "c1"),
        chiamata("verifica_allergeni", {"codice_a_barre": "7622300336738", "allergeni": ["frutta a guscio"]}, "c2"),
        AIMessage("L'Oreo non contiene frutta a guscio."),
    ], config)
    usati = stato["strumenti_usati"]
    assert [u["nome"] for u in usati] == ["cerca_prodotto", "verifica_allergeni"]
    assert usati[1]["argomenti"] == {"codice_a_barre": "7622300336738", "allergeni": ["frutta a guscio"]}
    assert all(u["esito"] == "ok" and isinstance(u["durata_ms"], int) for u in usati)


# --- errori degli strumenti -------------------------------------------------

def test_strumento_sconosciuto(config):
    stato, _ = _esegui([chiamata("meteo", {"citta": "Udine"}), AIMessage("Non posso.")], config)
    [risultato] = _risultati_strumenti(stato)
    assert risultato["esito"] == "errore"
    assert "inesistente" in risultato["messaggio"] and "cerca_prodotto" in risultato["messaggio"]
    assert stato["risposta"] == "Non posso."


def test_strumento_che_fallisce(config, caplog):
    with caplog.at_level(logging.INFO, logger="agente"):
        stato, _ = _esegui([chiamata("strumento_guasto", {"valore": "x"}), AIMessage("Errore.")], config)
    [risultato] = _risultati_strumenti(stato)
    assert risultato["esito"] == "errore"
    assert "non è raggiungibile" in risultato["messaggio"]
    assert "Traceback" not in risultato["messaggio"] and "connessione persa" not in risultato["messaggio"]
    assert "connessione persa" in caplog.text  # dettaglio solo nel log
    assert stato["strumenti_usati"][0]["esito"] == "errore"


def test_errore_di_validazione_distinto(config):
    stato, _ = _esegui([chiamata("strumento_validazione", {"valore": "x"}), AIMessage("Riprovo.")], config)
    [risultato] = _risultati_strumenti(stato)
    assert risultato["messaggio"].startswith("Errore dello strumento:")
    assert "solo cifre" in risultato["messaggio"]


def test_piu_richieste_nello_stesso_passo_un_esito_ciascuna(config):
    richiesta = AIMessage(content="", tool_calls=[
        {"name": "cerca_prodotto", "args": {"codice_a_barre": "1"}, "id": "a"},
        {"name": "inesistente", "args": {}, "id": "b"},
    ])
    stato, _ = _esegui([richiesta, AIMessage("fatto")], config)
    ids = [m.tool_call_id for m in stato["messages"] if isinstance(m, ToolMessage)]
    assert ids == ["a", "b"]


# --- limite di passi --------------------------------------------------------

def test_limite_di_passi(config, caplog):
    sempre_strumenti = [chiamata("cerca_prodotto", {"codice_a_barre": "1"}, f"c{i}") for i in range(10)]
    with caplog.at_level(logging.INFO, logger="agente"):
        stato, _ = _esegui(sempre_strumenti, config)
    assert stato["passi"] == 3
    assert len(stato["strumenti_usati"]) == 3
    assert stato["limite_raggiunto"] is True
    assert "numero massimo" in stato["risposta"]
    assert "limite di passi raggiunto" in caplog.text


# --- i quattro casi della Lez. 8 p.24 ---------------------------------------

def test_lez8_chiamata_e_citazione_valida(config, caplog):
    with caplog.at_level(logging.INFO, logger="agente"):
        stato, _ = _esegui([
            chiamata("cerca_linee_guida", {"query": "porzioni frutta"}),
            AIMessage("Almeno 5 porzioni al giorno [12.3]."),
        ], config)
    assert stato["risposta"] == "Almeno 5 porzioni al giorno [12.3]."
    assert [f["id"] for f in stato["fonti"]] == ["12.3"]
    assert stato["ricerche"] == 1
    assert "citazioni verificate=1 sconosciute=[] ricerche=1" in caplog.text


def test_lez8_citazione_sconosciuta(config, caplog):
    testo = "Almeno 5 porzioni [12.3] e 2 litri d'acqua [7.1]."
    with caplog.at_level(logging.INFO, logger="agente"):
        stato, _ = _esegui([chiamata("cerca_linee_guida", {"query": "frutta"}), AIMessage(testo)], config)
    assert stato["risposta"].startswith(testo)  # testo del modello intatto
    assert "[7.1]" in stato["risposta"][len(testo):]  # nota aggiunta in fondo
    assert [f["id"] for f in stato["fonti"]] == ["12.3"]
    assert "sconosciute=['7.1']" in caplog.text


def test_lez8_citazione_senza_ricerca_nel_turno(config):
    stato, _ = _esegui([AIMessage("Secondo le linee guida [12.3].")], config)
    assert stato["fonti"] == []
    assert "[12.3]" in stato["risposta"].split("\n\n", 1)[1]


def test_limite_di_passi_registra_i_valori(config, caplog):
    sempre_strumenti = [chiamata("cerca_prodotto", {"codice_a_barre": "1"}, f"c{i}") for i in range(10)]
    with caplog.at_level(logging.INFO, logger="agente"):
        _esegui(sempre_strumenti, config)
    assert "valori verificati=0 sconosciuti=[]" in caplog.text


# --- controllo dei valori numerici (D23, spec controllo-valori) -------------

@tool
async def cerca_prodotto_con_valori(codice_a_barre: str) -> dict:
    """Cerca un prodotto con valori (finto)."""
    return {"esito": "ok", "prodotti": [{"codice_a_barre": codice_a_barre, "nome": "Kinder Cards",
                                         "valori_100g": {"zuccheri": 42.9, "energia_kcal": 510.0}}]}


def _esegui_valori(risposte, config):
    modello = ModelloFinto(risposte)
    grafo = crea_grafo(modello, [cerca_prodotto_con_valori, cerca_linee_guida], config)
    return asyncio.run(grafo.ainvoke(stato_iniziale([HumanMessage("Quanti zuccheri?")])))


def test_valore_dal_risultato_dello_strumento(config, caplog):
    testo = "Le Kinder Cards hanno 42,9 g di zuccheri per 100 g."
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui_valori([chiamata("cerca_prodotto_con_valori", {"codice_a_barre": "8000500269169"}),
                                AIMessage(testo)], config)
    assert stato["risposta"] == testo
    assert 'valori verificati=1 sconosciuti=[]' in caplog.text


def test_valore_inventato_nota_in_fondo(config, caplog):
    testo = "Le Kinder Cards hanno 42,9 g di zuccheri; la versione light ne ha 12 g."
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui_valori([chiamata("cerca_prodotto_con_valori", {"codice_a_barre": "8000500269169"}),
                                AIMessage(testo)], config)
    assert stato["risposta"].startswith(testo)  # testo del modello intatto
    assert "Il valore 12 g non risulta" in stato["risposta"][len(testo):]
    assert 'valori verificati=1 sconosciuti=["12 g"]' in caplog.text


def test_nota_delle_citazioni_e_dei_valori_insieme(config):
    testo = "Bere 2 litri d'acqua [7.1] e mangiare 80 g di frutta."
    stato = _esegui_valori([AIMessage(testo)], config)
    assert stato["risposta"].startswith(testo)
    aggiunta = stato["risposta"][len(testo):]
    assert "[7.1]" in aggiunta and "Il valore 80 g non risulta" in aggiunta


def test_rifiuto_del_router_senza_controllo_dei_valori(config, caplog):
    modello = ModelloFinto([], [EsitoRouterFinto("fuori_ambito", "il meteo non riguarda l'alimentazione.")])
    grafo = crea_grafo(modello, STRUMENTI, config)
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = asyncio.run(grafo.ainvoke(stato_iniziale([HumanMessage("Che tempo fa? 30 g")])))
    assert "valori verificati" not in caplog.text
    assert "⚠" not in stato["risposta"]


def test_lez8_nessuna_citazione(config):
    stato, _ = _esegui([
        chiamata("cerca_linee_guida", {"query": "meteo"}),
        AIMessage("Le linee guida non trattano questo argomento."),
    ], config)
    assert stato["risposta"] == "Le linee guida non trattano questo argomento."
    assert stato["fonti"] == []


# --- strumenti della scheda esclusi dal ciclo (change scheda-alimentare) ---------------

@tool
async def calcola_fabbisogno(peso_kg: float) -> dict:
    """Calcolo del fabbisogno (finto)."""
    return {"esito": "ok"}


@tool
async def cerca_alimento(gruppo: str) -> dict:
    """Ricerca di un alimento (finto)."""
    return {"esito": "ok", "alimenti": []}


def test_strumenti_della_scheda_esclusi_dal_ciclo(config):
    modello = ModelloFinto([chiamata("calcola_fabbisogno", {"peso_kg": 70}),
                            AIMessage("Risposta finale.")])
    grafo = crea_grafo(modello, STRUMENTI + [calcola_fabbisogno, cerca_alimento], config)
    stato = asyncio.run(grafo.ainvoke(stato_iniziale([HumanMessage("domanda")])))
    assert modello.strumenti_collegati == [s.name for s in STRUMENTI]
    # anche se il modello lo chiedesse, nel ciclo lo strumento della scheda non esiste
    [risultato] = _risultati_strumenti(stato)
    assert risultato["esito"] == "errore" and "inesistente" in risultato["messaggio"]
