"""Prova manuale (grafo/prova.py): salvataggio del PDF allegato al piano con --pdf."""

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
