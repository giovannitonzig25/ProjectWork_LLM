import json

import pytest

from rag.chunking import FORMATO_ID, calcola_impronta, dividi_a_finestra, dividi_per_frasi, genera_chunk
from rag.configurazione import carica
from rag.struttura import Direttiva, Documento, Sezione


def frasi(n: int, lunghezza: int = 100) -> str:
    """n frasi distinte di `lunghezza` caratteri circa, separate da spazio."""
    return " ".join(f"Frase numero {i:03d} " + "x" * (lunghezza - 19) + "." for i in range(n))


def documento(*sezioni: Sezione) -> Documento:
    direttive = {}
    for s in sezioni:
        direttive.setdefault(s.direttiva, Direttiva(s.direttiva, f"Titolo {s.direttiva}", 1, 1)).sezioni.append(s)
    return Documento(list(direttive.values()), [])


def sezione(testo: str, direttiva: int = 7, numero: int = 1, pagine=None, **aree) -> Sezione:
    return Sezione(direttiva, numero, f"Sezione {numero}", testo, pagine or [(0, 102)], **aree)

# --- 3.1 divisione ------------------------------------------------------------------------

def test_sezione_breve_un_solo_chunk():
    testo = frasi(8)  # ~800 caratteri
    assert dividi_per_frasi(testo, 1200, 200) == [(0, len(testo))]


def test_sezione_lunga_confini_di_frase_e_overlap():
    testo = frasi(30)  # ~3000 caratteri
    intervalli = dividi_per_frasi(testo, 1200, 200)
    assert len(intervalli) >= 3
    for a, b in intervalli:
        pezzo = testo[a:b]
        assert len(pezzo) <= 1200
        assert pezzo.startswith("Frase numero") and pezzo.endswith(".")   # frasi intere
    for (a1, b1), (a2, b2) in zip(intervalli, intervalli[1:]):
        assert a2 < b1                      # c'è overlap
        assert b1 - a2 <= 200               # al massimo 200 caratteri
        assert a2 > a1                      # si avanza sempre


def test_frase_piu_lunga_del_massimo_resta_intera():
    lunga = "Frase lunghissima " + "y" * 1500 + "."
    testo = frasi(3) + " " + lunga + " " + frasi(3)
    pezzi = [testo[a:b] for a, b in dividi_per_frasi(testo, 1200, 200)]
    assert lunga in pezzi


def test_paragrafi_come_confini():
    testo = "Primo paragrafo senza punto finale\n\n" + frasi(20)
    pezzi = [testo[a:b] for a, b in dividi_per_frasi(testo, 1200, 200)]
    assert pezzi[0].startswith("Primo paragrafo senza punto finale")


def test_finestra_fissa():
    testo = "a" * 3000
    intervalli = dividi_a_finestra(testo, 1200, 200)
    assert intervalli[0] == (0, 1200) and intervalli[1] == (1000, 2200) and intervalli[-1][1] == 3000


def test_nessun_chunk_tra_due_direttive():
    doc = documento(sezione(frasi(15), direttiva=6), sezione(frasi(15), direttiva=7))
    for c in genera_chunk(doc, "sezione", 1200, 200, "imp"):
        assert c.testo in doc.direttive[c.direttiva - 6].sezioni[0].testo

# --- 3.2 metadati -------------------------------------------------------------------------

def test_chunk_a_cavallo_di_due_pagine():
    testo = "Inizio a pagina centotre. " + "Continua sulla pagina successiva fino alla fine."
    s = sezione(testo, pagine=[(0, 103), (26, 104)])
    (c,) = genera_chunk(documento(s), "sezione", 1200, 200, "imp")
    assert (c.pagina, c.pagina_fine, c.pagina_pdf, c.pagina_pdf_fine) == (102, 103, 103, 104)


def test_id_uuid_e_posizione():
    doc = documento(sezione(frasi(30), numero=3), sezione(frasi(5), numero=4))
    chunk = genera_chunk(doc, "sezione", 1200, 200, "imp")
    assert [c.id for c in chunk][:2] == ["d7-s3-c1", "d7-s3-c2"]
    assert chunk[-1].id == "d7-s4-c1"
    assert all(FORMATO_ID.match(c.id) for c in chunk)
    assert [c.posizione for c in chunk] == list(range(len(chunk)))
    di_nuovo = genera_chunk(doc, "sezione", 1200, 200, "imp")
    assert [c.uuid for c in chunk] == [c.uuid for c in di_nuovo]   # deterministici
    assert len({c.uuid for c in chunk}) == len(chunk)


def test_tabella_e_qualita():
    testo = "Testo normale. " * 5 + "\n\nTabella 7.1 – Le fonti nascoste di sale\n\nPane 50 0.75"
    (c,) = genera_chunk(documento(sezione(testo)), "sezione", 1200, 200, "imp")
    assert c.contiene_tabella and c.qualita_estrazione == "buona"
    testo = "Riferimento in prosa alla (Tabella 7.1) senza didascalia."
    (c,) = genera_chunk(documento(sezione(testo)), "sezione", 1200, 200, "imp")
    assert not c.contiene_tabella
    (c,) = genera_chunk(documento(sezione("IIMMCC==ppeessoo((kkgg)) figura.")), "sezione", 1200, 200, "imp")
    assert c.qualita_estrazione == "degradata"
    s = sezione("Riga di tabella degradata.", aree_tabella=[(0, 26)], aree_degradate=[(0, 26)])
    (c,) = genera_chunk(documento(s), "sezione", 1200, 200, "imp")
    assert c.contiene_tabella and c.qualita_estrazione == "degradata"


def test_payload_serializzabile_senza_uuid():
    (c,) = genera_chunk(documento(sezione("Testo breve.")), "sezione", 1200, 200, "imp")
    p = c.payload()
    assert "uuid" not in p and p["id"] == "d7-s1-c1" and p["impronta"] == "imp"
    json.dumps(p)


def test_impronta_cambia_con_chunking_ed_esclusioni(tmp_path):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF finto")
    escl = tmp_path / "e.json"
    escl.write_text("[]")
    base = {"CREA_PDF_PATH": str(pdf), "ESCLUSIONI_PATH": str(escl)}
    i1 = calcola_impronta(carica(base))
    assert i1 == calcola_impronta(carica(base))
    assert i1 != calcola_impronta(carica({**base, "CHUNK_DIMENSIONE": "800"}))
    escl.write_text('[{"x": 1}]')
    assert i1 != calcola_impronta(carica(base))
