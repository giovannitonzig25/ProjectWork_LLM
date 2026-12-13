"""Prova manuale (grafo/prova.py): PDF allegato al piano con --pdf e stampa delle fonti."""

import base64

from grafo import prova

PDF = b"%PDF-1.3 piano di prova"


def _risultato(allegato):
    return {"risposta": "## Il tuo piano", "fonti": [], "strumenti": [], "errore": None,
            "allegato": allegato}


def test_pdf_salvato(tmp_path):
    percorso = tmp_path / "piano.pdf"
    allegato = {"nome": "piano-alimentare.pdf", "tipo": "application/pdf",
                "contenuto_base64": base64.b64encode(PDF).decode("ascii")}
    messaggio = prova.salva_allegato(_risultato(allegato), percorso)
    assert percorso.read_bytes() == PDF
    assert str(percorso) in messaggio and str(len(PDF)) in messaggio


def test_niente_da_salvare_senza_allegato(tmp_path):
    percorso = tmp_path / "piano.pdf"
    assert prova.salva_allegato(_risultato(None), percorso) is None
    assert not percorso.exists()


def test_fonti_con_direttiva_e_titolo(capsys):
    risultato = _risultato(None) | {"fonti": [
        {"id": "d7-s1-c1", "documento": "Linee guida CREA", "direttiva": 7,
         "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "COME COMPORTARSI", "pagina": 101},
        {"id": "12.3", "documento": None, "direttiva": None, "titolo_direttiva": None,
         "sezione": "Quanta frutta", "pagina": 41},
    ]}
    prova.stampa_risultato(risultato)
    righe = capsys.readouterr().out.splitlines()
    assert "  [d7-s1-c1] Linee guida CREA Direttiva 7 · Il sale? Meno è meglio, COME COMPORTARSI p.101" in righe
    assert "  [12.3]  Quanta frutta p.41" in righe
