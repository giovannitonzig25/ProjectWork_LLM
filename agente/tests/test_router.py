"""Router: un test per ogni percorso (Lez. 6 p.4, evidenze richieste) e per la spec router-ambito."""

import asyncio
import logging

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import ValidationError

from grafo import configurazione
from grafo.grafo import EsitoRouter, crea_grafo, stato_iniziale
from tests.finti import EsitoRouterFinto, ModelloFinto, errore_connessione


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setenv("LLM_MODELLO", "finto")
    return configurazione.carica()


def _esegui(modello, config, messaggi):
    grafo = crea_grafo(modello, [], config)
    return asyncio.run(grafo.ainvoke(stato_iniziale(messaggi)))


def test_in_ambito_prosegue_al_modello(config, caplog):
    modello = ModelloFinto([AIMessage("L'Oreo ha Nutri-Score E.")],
                           [EsitoRouterFinto("in_ambito", "domanda su un prodotto")])
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(modello, config, [HumanMessage("Che Nutri-Score ha l'Oreo?")])
    assert len(modello.chiamate_modello) == 1
    assert stato["risposta"] == "L'Oreo ha Nutri-Score E."
    assert "categoria=in_ambito" in caplog.text and "prossimo=modello" in caplog.text
    assert "domanda su un prodotto" in caplog.text


def test_fuori_ambito_rifiuto_senza_agente(config, caplog):
    modello = ModelloFinto([], [EsitoRouterFinto("fuori_ambito", "il meteo non riguarda l'alimentazione.")])
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(modello, config, [HumanMessage("Che tempo farà domani a Udine?")])
    assert modello.chiamate_modello == []  # il nodo del modello non è stato eseguito
    assert stato["strumenti_usati"] == []
    assert "il meteo non riguarda l'alimentazione" in stato["risposta"]
    assert stato["fonti"] == []
    assert "categoria=fuori_ambito" in caplog.text and "prossimo=rifiuto" in caplog.text
    assert "strumento=" not in caplog.text and "modello passo=" not in caplog.text


def test_output_non_valido_prosegue_come_in_ambito(config, caplog):
    try:
        EsitoRouter(categoria="boh", motivo="x")
    except ValidationError as errore:
        non_valido = errore
    modello = ModelloFinto([AIMessage("Risposta dell'agente.")], [non_valido])
    with caplog.at_level(logging.INFO, logger="agente"):
        stato = _esegui(modello, config, [HumanMessage("Ciao")])
    assert stato["risposta"] == "Risposta dell'agente."
    assert "router: output non valido" in caplog.text


def test_modello_non_raggiungibile_si_propaga(config):
    modello = ModelloFinto([], [errore_connessione()])
    with pytest.raises(Exception) as info:
        _esegui(modello, config, [HumanMessage("Ciao")])
    assert "Connection" in type(info.value).__name__


def test_router_riceve_ambito_e_ultimi_messaggi(config):
    cronologia = [
        HumanMessage("primo"), AIMessage("r1"), HumanMessage("secondo"), AIMessage("r2"),
        HumanMessage("Quali biscotti hanno la frutta a guscio?"), AIMessage("I Baiocchi."),
        HumanMessage("e per chi è allergico al latte?"),
    ]
    modello = ModelloFinto([AIMessage("ok")])
    _esegui(modello, config, cronologia)
    [messaggi] = modello.chiamate_router
    sistema, *recenti = messaggi
    assert "IN AMBITO" in sistema.content  # testo di config/ambito.txt
    assert [m.content for m in recenti] == [
        "r2", "Quali biscotti hanno la frutta a guscio?", "I Baiocchi.",
        "e per chi è allergico al latte?",
    ]


def test_ambito_allergeni_dichiarati_e_richieste_mediche(config):
    """Change router-allergeni-dichiarati: la verifica degli allergeni dichiarati (anche in un
    turno precedente) è in ambito; sintomi, reazioni e farmaci restano fuori."""
    testo = config.testo_ambito()
    in_ambito, fuori_ambito = testo.split("FUORI AMBITO:")
    assert "anche in un messaggio precedente" in in_ambito
    assert "non un'indicazione medica" in in_ambito
    assert "sintomi e reazioni (anche allergiche)" in fuori_ambito
    assert "farmaci" in fuori_ambito


def test_ambito_prodotti_con_nome_commerciale(config):
    """Change router-nomi-commerciali (D24): un prodotto nominato con il nome commerciale è in
    ambito anche se il nome non sembra un alimento; l'esempio non usa il caso di prova."""
    in_ambito = config.testo_ambito().split("FUORI AMBITO:")[0]
    assert "nome commerciale" in in_ambito
    assert "non conosce il catalogo" in in_ambito
    assert "Kinder Cards" not in config.testo_ambito()


def test_ambito_dichiarazione_di_allergia_da_sola(config):
    """Change scheda-settimanale: una dichiarazione di allergia fatta da sola, senza sintomi né
    terapie, è in ambito; l'esempio non usa gli alimenti dei casi di prova."""
    testo = config.testo_ambito()
    in_ambito = testo.split("SCHEDA (categoria")[0]
    assert "fatta da sola" in in_ambito
    assert "senza sintomi né richieste di terapia" in in_ambito
    esempio = in_ambito.split("fatta da sola")[1].split("\n")[0]
    for alimento in ("fagioli", "latte", "frutta a guscio", "uova"):
        assert alimento not in esempio
    assert "sintomi e reazioni (anche allergiche)" in testo.split("FUORI AMBITO:")[1]


def test_ambito_letto_dal_file(monkeypatch, tmp_path):
    file_ambito = tmp_path / "ambito.txt"
    file_ambito.write_text("AMBITO MODIFICATO", encoding="utf-8")
    monkeypatch.setenv("LLM_MODELLO", "finto")
    monkeypatch.setenv("AMBITO_PATH", str(file_ambito))
    modello = ModelloFinto([AIMessage("ok")])
    _esegui(modello, configurazione.carica(), [HumanMessage("Ciao")])
    assert "AMBITO MODIFICATO" in modello.chiamate_router[0][0].content
