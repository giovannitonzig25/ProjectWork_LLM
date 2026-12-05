from db import LUNGHEZZA_TITOLO, TITOLO_INIZIALE, titolo_da


def test_titolo_iniziale():
    assert TITOLO_INIZIALE == "Nuova conversazione"


def test_testo_corto_invariato():
    assert titolo_da("Che Nutri-Score hanno i Baiocchi?") == "Che Nutri-Score hanno i Baiocchi?"


def test_spazi_e_a_capo_ridotti():
    assert titolo_da("  Ciao,\n\n  quante   porzioni\tdi frutta?  ") == "Ciao, quante porzioni di frutta?"


def test_troncamento_con_puntini():
    testo = "Sono allergico alla frutta a guscio: quale di questi due biscotti posso acquistare?"
    titolo = titolo_da(testo)
    assert titolo == testo[:LUNGHEZZA_TITOLO] + "…"
    assert LUNGHEZZA_TITOLO == 50


def test_esattamente_50_caratteri_non_troncato():
    testo = "x" * 50
    assert titolo_da(testo) == testo
