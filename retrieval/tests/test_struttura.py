import pytest

from rag.configurazione import carica
from rag.estrazione import estrai_righe
from rag.struttura import StrutturaNonRiconosciuta, analizza, carica_esclusioni, normalizza
from tests.finti import documento_minimo, piede, riga

# --- 2.2 pulizia ---------------------------------------------------------------------------

def test_parola_spezzata_tra_due_pagine_senza_numero_di_pagina():
    corpo = {2: [riga(4, "COME COMPORTARSI", 103, True), riga(4, "Il sale ha una fun-", 117)]}
    pagine = documento_minimo(corpo)
    pagine.insert(4, [riga(5, "zione importante.", 70), piede(5)])  # pagina successiva della direttiva 2
    for p, righe in enumerate(pagine, start=1):                       # rinumera le pagine fisiche
        pagine[p - 1] = [r.__class__(p, *list(r.__dict__.values())[1:]) for r in righe]
    doc = analizza(pagine)
    testo = doc.direttive[1].sezioni[0].testo
    assert "funzione importante." in testo
    assert "20" not in testo and "21" not in testo
    assert doc.direttive[1].sezioni[0].pagine == [(0, 4), (len("Il sale ha una fun"), 5)]  # "zione" inizia a pagina 5


def test_glifi_e_punti_elenco():
    assert normalizza("ϰ. BEVI") == "4. BEVI"
    assert normalizza("1͘ CEREALI") == "1. CEREALI"
    assert normalizza("\x9f Consuma") == "• Consuma"
    corpo = {1: [riga(3, "COME COMPORTARSI", 103, True), riga(3, "\x9f Primo consiglio.", 117),
                 riga(3, "• Secondo consiglio.", 131)]}
    testo = analizza(documento_minimo(corpo)).direttive[0].sezioni[0].testo
    assert testo == "• Primo consiglio.\n\n• Secondo consiglio."   # raccomandazioni separate


def test_pagina_separatrice_scartata():
    pagine = documento_minimo()
    pagine.insert(5, [riga(6, "Più è meglio", 300, True, 30), piede(6)])
    for p, righe in enumerate(pagine, start=1):
        pagine[p - 1] = [r.__class__(p, *list(r.__dict__.values())[1:]) for r in righe]
    doc = analizza(pagine)
    assert any(e["motivo"].startswith("pagina separatrice") and e["pagina_pdf"] == 6 for e in doc.esclusioni)
    assert all("Più è meglio" not in s.testo for d in doc.direttive for s in d.sezioni)

# --- 2.3 direttive -------------------------------------------------------------------------

def test_tredici_direttive_e_introduzione_esclusa():
    doc = analizza(documento_minimo())
    assert [d.numero for d in doc.direttive] == list(range(1, 14))
    assert doc.direttive[6].titolo == "Il sale? Meno è meglio"
    assert any(e["pagina_pdf"] == 2 and e["motivo"].startswith("pagine iniziali") for e in doc.esclusioni)
    assert all("introduttivo" not in s.testo for d in doc.direttive for s in d.sezioni)


def test_titolo_con_glifo_anomalo():
    pagine = documento_minimo()
    pagine[5][0] = riga(6, "ϰ. BEVI OGNI GIORNO ACQUA IN ABBONDANZA", 70, True, 13.9, x=150)
    assert analizza(pagine).direttive[3].numero == 4


def test_parte_numerata_interna_resta_nella_direttiva_10():
    corpo = {10: [riga(12, "2. LE ETA’ DELLA CRESCITA", 69, True), riga(12, "Lattanti", 96, True),
                  riga(12, "COME COMPORTARSI", 126, True), riga(12, "Allatta al seno.", 140)]}
    doc = analizza(documento_minimo(corpo))
    d10 = doc.direttive[9]
    assert [d.numero for d in doc.direttive] == list(range(1, 14))
    assert d10.sezioni[0].titolo == "2. LE ETA’ DELLA CRESCITA – Lattanti – COME COMPORTARSI"


def test_direttiva_mancante_ferma_l_analisi():
    with pytest.raises(StrutturaNonRiconosciuta, match=r"trovate: \[1, 2, 3, 4, 5, 6, 8"):
        analizza(documento_minimo(salta=(7,)))

# --- 2.4 sezioni ---------------------------------------------------------------------------

def test_titoli_di_sezione_didascalie_e_intestazioni_di_tabella():
    corpo = {7: [
        riga(9, "COME COMPORTARSI", 103, True),
        riga(9, "Riduci il sale.", 117),
        riga(9, "1 . Abbiamo bisogno del sale?", 160, True),
        riga(9, "Ogni grammo di sale contiene 0.4 g di sodio.", 174),
        riga(9, "Tabella 7.1 – Le fonti nascoste di sale", 220, True),
        riga(9, "Alimenti", 240, True),                            # intestazione di tabella: non è un titolo
        riga(9, "Pane 50 0.75", 254),
        riga(9, "Figura 7.1 – Apporto di sale", 300, True, x=74),
        riga(9, "Consumi fuori casa", 320, True, 10.1, x=230),    # etichetta della figura
        riga(9, "I VARI TIPI DI SALE: QUALE", 400, True),
        riga(9, "SCEGLIERE", 413.5, True),                        # titolo su due righe
        riga(9, "Il sale rosa non è più sano.", 430),
    ]}
    sezioni = analizza(documento_minimo(corpo)).direttive[6].sezioni
    assert [s.titolo for s in sezioni] == ["COME COMPORTARSI", "1. Abbiamo bisogno del sale?",
                                          "I VARI TIPI DI SALE: QUALE SCEGLIERE"]
    assert [s.numero for s in sezioni] == [1, 2, 3]
    seconda = sezioni[1]
    assert "Tabella 7.1" in seconda.testo and "Alimenti" in seconda.testo
    inizio = seconda.testo.index("Tabella 7.1")
    assert any(a <= inizio < b for a, b in seconda.aree_tabella)

# --- 2.5 esclusioni ------------------------------------------------------------------------

def test_area_esclusa_e_paragrafo_leggibile(tmp_path):
    corpo = {9: [riga(11, "COME COMPORTARSI", 103, True), riga(11, "Paragrafo leggibile.", 117),
                 riga(11, "Tabella 9.1 – Porzioni", 400, True), riga(11, "mozzarel la suddivid ere", 420)]}
    esclusioni = [{"pagina_pdf": 11, "y0": 390, "y1": 700, "etichetta": "Tabella 9.1",
                   "decisione": "escludi", "motivo": "righe e colonne non associabili"}]
    doc = analizza(documento_minimo(corpo), esclusioni)
    testo = doc.direttive[8].sezioni[0].testo
    assert testo == "Paragrafo leggibile."
    assert {"pagina_pdf": 11, "pagina": 10, "motivo": "Tabella 9.1: righe e colonne non associabili"} in doc.esclusioni


def test_area_degradata_tenuta_e_marcata():
    corpo = {9: [riga(11, "COME COMPORTARSI", 103, True), riga(11, "Testo con tabella.", 117)]}
    esclusioni = [{"pagina_pdf": 11, "y0": 110, "y1": 140, "etichetta": "Tabella 9.4",
                   "decisione": "degradata", "motivo": "parole spezzate"}]
    sezione = analizza(documento_minimo(corpo), esclusioni).direttive[8].sezioni[0]
    assert sezione.testo == "Testo con tabella."
    assert sezione.aree_degradate == [(0, len("Testo con tabella."))]
    assert sezione.aree_tabella == [(0, len("Testo con tabella."))]

# --- PDF reale (saltato se manca) -------------------------------------------------------------

PDF = carica({}).pdf_path


@pytest.fixture(scope="module")
def documento_reale():
    if not PDF.is_file():
        pytest.skip(f"PDF reale assente: {PDF}")
    return analizza(estrai_righe(PDF), carica_esclusioni(carica({}).esclusioni_path))


def test_reale_tredici_direttive_alle_pagine_attese(documento_reale):
    inizi = [d.pagina_pdf_inizio for d in documento_reale.direttive]
    assert inizi == [22, 40, 52, 62, 76, 92, 102, 112, 126, 146, 184, 204, 224]


def test_reale_sezioni_della_direttiva_7(documento_reale):
    titoli = [s.titolo for s in documento_reale.direttive[6].sezioni]
    assert titoli == [
        "COME COMPORTARSI", "1. Abbiamo bisogno del sale?", "2. Perché ridurre il consumo di sale?",
        "3. Le principali fonti di sale o di sodio", "4. Ridurre la quantità di sale non è difficile",
        "5. Meno sale ma iodato", "6. Il sale dietetico", "I VARI TIPI DI SALE: QUALE SCEGLIERE",
        "7. Gli altri condimenti ricchi di sodio", "8. I validi alleati in cucina per la riduzione del sale",
        "IL SALE NELLE PAPPE: MEGLIO IL PIÙ TARDI POSSIBILE", "ASPETTI TECNOLOGICI DELL’USO DEL SALE",
        "9. Le strategie di popolazione per ridurre il consumo di sale", "FALSE CREDENZE SUL SALE",
    ]


def test_reale_tabella_esclusa_e_testo_della_pagina_preservato(documento_reale):
    """Pagina fisica 28: la Tabella 1.3 (associazioni perse) è esclusa, il testo dopo la tabella resta."""
    d1 = documento_reale.direttive[0]
    tutto = "\n".join(s.testo for s in d1.sezioni)
    assert "Rischio Molto alto" not in tutto
    sezione = next(s for s in d1.sezioni if s.titolo.startswith("Insulino-resistenza"))
    assert sezione.pagine[0][1] == 28 and len(sezione.testo) > 200
    assert any(e["pagina_pdf"] == 28 and e["motivo"].startswith("Tabella 1.3") for e in documento_reale.esclusioni)


def test_reale_pagine_ruotate_9x_escluse(documento_reale):
    d9 = documento_reale.direttive[8]
    pagine = {p for s in d9.sezioni for _, p in s.pagine}
    assert not pagine & set(range(131, 142))
    assert all(s.titolo != "Tabella" for s in d9.sezioni)
