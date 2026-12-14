import pymupdf
import pytest

from rag.estrazione import PdfNonLeggibile, estrai_righe


@pytest.fixture
def pdf_due_pagine(tmp_path):
    """PDF minimo generato nel test: titolo in grassetto spezzato in due span, testo normale."""
    percorso = tmp_path / "prova.pdf"
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((50, 100), "1.", fontname="hebo", fontsize=11)        # Helvetica-Bold
    p1.insert_text((71, 100), "Abbiamo bisogno del sale?", fontname="hebo", fontsize=11)
    p1.insert_text((50, 130), "Testo normale del paragrafo.", fontname="helv", fontsize=11)
    p2 = doc.new_page()
    p2.insert_text((50, 100), "Seconda pagina.", fontname="helv", fontsize=11)
    doc.save(percorso)
    return percorso


def test_righe_con_pagina_e_grassetto(pdf_due_pagine):
    pagine = estrai_righe(pdf_due_pagine)
    assert len(pagine) == 2
    titolo, testo = pagine[0]
    assert titolo.testo == "1. Abbiamo bisogno del sale?"   # span riuniti, con lo spazio
    assert titolo.grassetto and titolo.pagina_pdf == 1
    assert testo.testo == "Testo normale del paragrafo." and not testo.grassetto
    assert pagine[1][0].pagina_pdf == 2


def test_pdf_mancante(tmp_path):
    with pytest.raises(PdfNonLeggibile, match="non trovato.*CREA_PDF_PATH"):
        estrai_righe(tmp_path / "manca.pdf")


def test_file_non_pdf(tmp_path):
    finto = tmp_path / "finto.pdf"
    finto.write_text("non sono un pdf")
    with pytest.raises(PdfNonLeggibile, match="non leggibile"):
        estrai_righe(finto)
