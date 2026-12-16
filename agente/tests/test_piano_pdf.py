"""PDF del piano (change piano-scelta-libera-pdf, spec piano-pdf): grafo/piano_pdf.py.

La bozza è composta come in test_piano.py, con la tabella degli alimenti vera.
"""

import re
from datetime import date

from grafo import piano_pdf, scheda
from tests.test_piano import _componi, parametri  # noqa: F401  (fixture)

DATA = date(2026, 12, 12)
INTRODUZIONE = "Il tuo fabbisogno è di **2112 kcal** al giorno.\n\nScegli *un'alternativa* per pasto."


def _testo(pdf: bytes) -> str:
    """Testo grezzo di un PDF non compresso; nelle stringhe PDF le parentesi sono protette."""
    return pdf.decode("latin-1").replace("\\(", "(").replace("\\)", ")")


def _pagine(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", pdf))


def test_pdf_valido(parametri):
    pdf = piano_pdf.crea_pdf(_componi(parametri, "2000"), INTRODUZIONE, DATA)
    assert isinstance(pdf, bytes) and pdf.startswith(b"%PDF-")
    assert _pagine(pdf) >= 3
    assert len(pdf) < 300_000


def test_pdf_riproducibile(parametri):
    bozza = _componi(parametri, "2000")
    assert piano_pdf.crea_pdf(bozza, INTRODUZIONE, DATA) == \
        piano_pdf.crea_pdf(bozza, INTRODUZIONE, DATA)


def test_contenuto_come_in_chat(parametri):
    """Stesso modello del piano: titoli, alternative, righe e settimana tipo del Markdown."""
    bozza = _componi(parametri, "2000", allergeni=["latte"])
    testo = _testo(piano_pdf.crea_pdf(bozza, INTRODUZIONE, DATA, comprimi=False))
    for parte in ("PIANO ALIMENTARE", "A SCELTA LIBERA", "12/12/2026",
                  "Consigli generali per il piano alimentare", "COLAZIONE", "Alternativa n. 1",
                  "SPUNTINO", "PRANZO E CENA", "Carboidrati a scelta tra", "MERENDA",
                  "SETTIMANA TIPO", "Esclusi dal piano", "latte", "Linee guida CREA 2018, p.",
                  "medico", "dietista", "etichette"):
        assert parte in testo, parte
    # le prime parole di ogni riga con una quantità, scritte come nel Markdown
    for pasto in bozza["piano"]["pasti"]:
        righe = [r for a in pasto.get("alternative", []) for r in a["righe"]]
        righe += pasto.get("opzioni", []) + pasto.get("carboidrati", [])
        for riga in righe:
            inizio = " ".join(scheda.testo_riga(riga).split()[:3])
            assert piano_pdf.latino(inizio) in testo, inizio
    # niente sintassi Markdown dell'introduzione nel PDF
    assert "**" not in testo and "Il tuo fabbisogno" in testo


def test_voce_in_fondo_alla_pagina_con_il_suo_pallino():
    """Una voce che non entra in fondo alla pagina passa tutta alla pagina dopo. Nella serie
    del 12/12 il pallino restava da solo in fondo e «225 g couscous» finiva sulla pagina dopo."""
    pdf = piano_pdf._Documento(DATA)
    pdf.add_page()
    pdf.set_y(pdf.h - pdf.b_margin - 3)        # meno di una riga prima del margine
    pagine = []
    disegna = pdf.circle
    pdf.circle = lambda *a, **k: (pagine.append(pdf.page), disegna(*a, **k))
    pdf.voce("225 g couscous")
    assert pagine == [pdf.page] == [2]


def test_caratteri_tipografici_sostituiti():
    assert piano_pdf.latino("l’olio “extra” – 1,5—2 litri… ⚠ ≈ 3 · ok") == \
        "l'olio \"extra\" - 1,5-2 litri... (!) circa 3 - ok"
    assert piano_pdf.latino("emoji 😀 e accenti àèìòù") == "emoji ? e accenti àèìòù"


def test_caratteri_speciali_nel_pdf(parametri):
    bozza = _componi(parametri, "2000")
    pdf = piano_pdf.crea_pdf(bozza, "Un’introduzione “tipografica” – con ⚠ e 😀…", DATA)
    assert pdf.startswith(b"%PDF-")


def test_obiettivo_e_attivita_in_copertina(parametri):
    bozza = _componi(parametri, "palestra")
    testo = _testo(piano_pdf.crea_pdf(bozza, INTRODUZIONE, DATA, comprimi=False))
    assert "3239 kcal al giorno" in testo
    assert "aumento della massa muscolare" in testo and "molto attivo" in testo
    assert "tabella di riferimento" in testo


def test_testo_semplice_dal_markdown():
    assert piano_pdf.testo_semplice("## Titolo\n**Grassetto** e *corsivo* [12.3]") == \
        "Grassetto e corsivo [12.3]"


def test_note_del_controllo_nel_pdf(parametri):
    nota = ("\n\n> ⚠ Il valore 999 g non risulta dai dati degli strumenti: "
            "verificare sull'etichetta del prodotto.")
    bozza = _componi(parametri, "2000")
    testo = _testo(piano_pdf.crea_pdf(bozza, INTRODUZIONE, DATA, note=nota, comprimi=False))
    assert "999 g" in testo and "non risulta" in testo
    assert "999 g" not in _testo(piano_pdf.crea_pdf(bozza, INTRODUZIONE, DATA, comprimi=False))
