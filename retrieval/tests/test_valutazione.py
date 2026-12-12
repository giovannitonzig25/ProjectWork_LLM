import json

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
