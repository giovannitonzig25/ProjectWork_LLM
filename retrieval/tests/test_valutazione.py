import json

import pytest

from rag.confronto import ConfrontoNonValido, confronta
from rag.valutazione import FILE_DOMANDE, pertinente, tabella_markdown, valuta_domanda
from rag.configurazione import carica

DOMANDA = {"id": "sale", "domanda": "Quanto sale?", "direttiva_attesa": 7, "pagine_attese": [101, 102]}


def passaggio(direttiva, pagina, pagina_fine=None, punteggio=0.7, id_="d7-s1-c1"):
    return {"id": id_, "direttiva": direttiva, "pagina": pagina, "pagina_fine": pagina_fine or pagina,
            "sezione": "S", "punteggio": punteggio}


def test_pertinenza_direttiva_e_pagine_sovrapposte():
    assert pertinente(passaggio(7, 102, 103), DOMANDA)
    assert pertinente(passaggio(7, 100, 101), DOMANDA)
    assert not pertinente(passaggio(7, 103, 104), DOMANDA)      # pagine non sovrapposte
    assert not pertinente(passaggio(6, 101), DOMANDA)           # direttiva diversa
    assert not pertinente(passaggio(7, 101), {**DOMANDA, "direttiva_attesa": None, "pagine_attese": []})


def test_riga_e_tabella():
    risultato = {"esito": "ok", "passaggi": [passaggio(6, 92, punteggio=0.81, id_="d6-s1-c1"),
                                             passaggio(7, 101, punteggio=0.78)]}
    riga = valuta_domanda(DOMANDA, risultato, 5)
    assert (riga["posizione"], riga["punteggio_pertinente"], riga["punteggio_migliore"], riga["nei_primi_k"]) \
        == (2, 0.78, 0.81, True)
    senza = valuta_domanda({"id": "x", "domanda": "Tiramisù?", "direttiva_attesa": None, "pagine_attese": []},
                           {"esito": "ok", "passaggi": [passaggio(10, 148, punteggio=0.66)]}, 5)
    md = tabella_markdown([riga, senza], carica({}), 5, "oggi")
    assert "trovata nei primi 5 in 1 casi su 1" in md
    assert "| Quanto sale? | dir. 7, p. 101, 102 | 2 | 0.780 | 0.810 | sì |" in md
    assert "| Tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.660 | — |" in md


def test_file_delle_domande():
    dati = json.loads(FILE_DOMANDE.read_text(encoding="utf-8"))["domande"]
    con = [d for d in dati if d["direttiva_attesa"]]
    assert len(con) >= 8 and len(dati) - len(con) >= 2
    assert all(1 <= d["direttiva_attesa"] <= 13 and d["pagine_attese"] for d in con)


def _riga(id_, posizione, risultati, con_risposta=True):
    punteggi = {r[0]: r[1] for r in risultati}
    pertinente_id = risultati[posizione - 1][0] if posizione else None
    return {"id": id_, "domanda": id_, "con_risposta": con_risposta, "posizione": posizione, "k": 5,
            "punteggio_pertinente": punteggi.get(pertinente_id), "punteggio_migliore": risultati[0][1],
            "risultati": [{"id": i, "punteggio": p} for i, p in risultati]}


def test_confronto_tra_valutazioni():
    a = {"x": _riga("x", None, [("d1-s1-c1", 0.70), ("d8-s3-c7", 0.69)]),
         "y": _riga("y", 1, [("d4-s1-c1", 0.74), ("d8-s9-c4", 0.73)]),
         "z": _riga("z", None, [("d5-s4-c5", 0.72)], con_risposta=False)}
    b = {"x": _riga("x", 2, [("d8-s3-c7", 0.71), ("d1-s1-c1", 0.70)]),
         "y": _riga("y", None, [("d8-s9-c4", 0.75), ("d4-s2-c1", 0.70)]),
         "z": _riga("z", None, [("d5-s4-c5", 0.70)], con_risposta=False)}
    c = confronta(a, b)
    assert [d["esito"] for d in c["domande"]] == ["migliorata", "peggiorata", "—"]
    assert (c["metriche_a"]["hit"], c["metriche_a"]["mrr"]) == (0.5, 0.5)
    assert (c["metriche_b"]["hit"], c["metriche_b"]["mrr"]) == (0.5, 0.25)
    assert not c["equivalenti"]
    # stessi ID e posizioni, punteggi entro la tolleranza: equivalenti; oltre: no
    quasi = {i: {**r, "risultati": [{**x, "punteggio": x["punteggio"] + 0.001} for x in r["risultati"]]}
             for i, r in a.items()}
    assert confronta(a, quasi)["equivalenti"] and not confronta(a, quasi, tolleranza=0.0005)["equivalenti"]
    with pytest.raises(ConfrontoNonValido, match="z"):
        confronta(a, {i: r for i, r in b.items() if i != "z"})


def test_valutazione_rifiuta_arricchimento_diverso_dalla_collezione(tmp_path):
    from qdrant_client import QdrantClient

    from rag.chunking import genera_chunk
    from rag.ingestion import indicizza
    from rag.struttura import Direttiva, Documento, Sezione
    from rag.valutazione import esegui
    from tests.finti import EmbedderFinto
    base = {"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto", "EMBEDDING_ARRICCHIMENTO": "nessuno"}
    client = QdrantClient(":memory:")
    documento = Documento([Direttiva(7, "Il sale? Meno è meglio", 102, 110,
                                     [Sezione(7, 1, "COME COMPORTARSI", "Meno sale.", [(0, 102)])])], [])
    indicizza(carica(base), genera_chunk(documento, "sezione", 1200, 200, "imp"), embed=EmbedderFinto(), client=client)
    with pytest.raises(RuntimeError, match="arricchimento 'nessuno'.*'titoli'"):
        esegui(carica({**base, "EMBEDDING_ARRICCHIMENTO": "titoli"}), 5, cartella=tmp_path,
               embed=EmbedderFinto(), client=client)
    _, md = esegui(carica(base), 5, cartella=tmp_path, embed=EmbedderFinto(), client=client)
    assert md.name.endswith("_arr-nessuno_k5.md") and "Arricchimento del testo indicizzato: `nessuno`" in md.read_text(
        encoding="utf-8")
