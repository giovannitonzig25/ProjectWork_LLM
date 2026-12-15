"""Il file delle domande per la calibrazione delle soglie (rag-soglie-affidabilita D8)."""

import json

import pytest

from rag.configurazione import CARTELLA_RETRIEVAL

VALUTAZIONE = CARTELLA_RETRIEVAL / "valutazione"
CHUNK = CARTELLA_RETRIEVAL / "dati" / "chunk.jsonl"


def _domande(nome: str) -> list[dict]:
    return json.loads((VALUTAZIONE / nome).read_text(encoding="utf-8"))["domande"]


SOGLIE = _domande("domande_soglie.json")
SENZA_RISPOSTA = [d for d in SOGLIE if d["direttiva_attesa"] is None]
CON_RISPOSTA = [d for d in SOGLIE if d["direttiva_attesa"] is not None]


def test_campi_e_numeri():
    ids = [d["id"] for d in SOGLIE]
    assert len(ids) == len(set(ids))
    assert not set(ids) & {d["id"] for d in _domande("domande.json") + _domande("domande_composte.json")}
    for d in SOGLIE:
        assert {"id", "domanda", "direttiva_attesa", "pagine_attese", "risposta"} <= set(d)
    assert len(SENZA_RISPOSTA) >= 5
    assert any("carne coltivata" in d["domanda"] for d in SENZA_RISPOSTA)
    for d in SENZA_RISPOSTA:
        assert d["pagine_attese"] == [] and d["risposta"] is None and d["termini_cercati"]
    for d in CON_RISPOSTA:
        assert d["pagine_attese"] and d["risposta"]


def test_digiuno_e_domande_con_filtro():
    per_id = {d["id"]: d for d in CON_RISPOSTA}
    assert per_id["soglie_digiuno"]["direttiva_attesa"] == 11
    assert per_id["soglie_digiuno"]["pagine_attese"] == [192, 193]
    filtrate = [d for d in CON_RISPOSTA if "direttiva_filtro" in d]
    assert {d["direttiva_filtro"] for d in filtrate} == {1, 6}
    originali = {d["id"]: d for d in _domande("domande.json")}
    for d, originale in ((per_id["soglie_girovita_uomo_filtro"], originali["girovita_uomo"]),
                         (per_id["soglie_zuccheri_oms_filtro"], originali["zuccheri_oms"])):
        assert d["direttiva_filtro"] == d["direttiva_attesa"]
        assert (d["domanda"], d["direttiva_attesa"], d["pagine_attese"]) == (
            originale["domanda"], originale["direttiva_attesa"], originale["pagine_attese"])


@pytest.mark.skipif(not CHUNK.exists(), reason="dati/chunk.jsonl assente: 'python -m rag.ingestion --solo-analisi'")
def test_termini_assenti_dal_corpus():
    testi = [json.loads(r)["testo"].lower() for r in CHUNK.read_text(encoding="utf-8").splitlines() if r.strip()]
    trovati = {t: sum(t.lower() in s for s in testi) for d in SENZA_RISPOSTA for t in d["termini_cercati"]}
    assert {t: n for t, n in trovati.items() if n} == {}
