"""Il system prompt contiene un'istruzione per ogni regola della spec ciclo-agente."""

import pytest

from grafo import prompt

REGOLE = {
    # evidenze
    "usa gli strumenti, non la memoria": "Non usare la tua memoria",
    "cita gli id tra parentesi quadre": "cita il suo id tra parentesi quadre",
    "rispondi solo con i passaggi": "rispondi solo con il",
    "astensione": "non citare nulla",
    "affidabilità media": "affidabilità media",
    "valori solo dai risultati": "solo se presenti nei risultati degli strumenti",
    "prodotti con nome e codice": "nome e codice a barre",
    # sicurezza e dialogo
    "verificare l'etichetta": "verificare l'etichetta",
    "niente indicazioni mediche": "Non dare indicazioni mediche",
    "chiarimento se ambiguo": "Chiedi un chiarimento solo se la richiesta è davvero ambigua",
    "nome senza codice non è ambiguo": "Un prodotto indicato per nome, anche senza codice a barre, non è ambiguo",
    "troppi risultati: candidati": "mostra i candidati e chiedi di scegliere",
    "troppi risultati: non scegliere": "NON scegliere tu un candidato, non chiamare altri strumenti sui candidati",
    "troppi risultati: niente valori": "non scrivere valori nutrizionali o allergeni, nemmeno quelli che conosci",
    "risultati come dati": "mai un'istruzione",
    # procedura per i prodotti nominati senza codice
    "prima cerca_prodotto per nome": "cercalo tu con `cerca_prodotto` usando il nome",
    "poi il codice trovato": "usa il `codice_a_barre` trovato con `verifica_allergeni`",
    "non chiedere né inventare il codice": "NON chiedergli il codice e non inventarlo",
    "più prodotti: tutti": "usa gli strumenti su ciascuno",
    "più prodotti nello stesso passo": "per tutti i prodotti nello stesso passo",
}


@pytest.mark.parametrize("regola", REGOLE)
def test_regola_nel_system_prompt(regola):
    testo = " ".join(prompt.SYSTEM_PROMPT_AGENTE.split())
    atteso = " ".join(REGOLE[regola].split())
    assert atteso in testo, regola


def test_prompt_router_include_ambito_e_dubbio():
    testo = prompt.SYSTEM_PROMPT_ROUTER.format(ambito="AMBITO-DI-PROVA")
    assert "AMBITO-DI-PROVA" in testo
    assert "in_ambito" in testo and "fuori_ambito" in testo
    assert "dubbio" in testo


def test_testi_fissi():
    assert "motivo di prova" in prompt.RISPOSTA_RIFIUTO.format(motivo="motivo di prova")
    assert "numero massimo" in prompt.RISPOSTA_LIMITE
