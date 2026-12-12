"""Un test per ogni scenario della spec controllo-valori (Spec §4.5, decisione D23)."""

import json

from grafo import valori

# risultato di cerca_prodotto così come arriva nel ToolMessage (JSON)
KINDER = json.dumps({
    "esito": "ok", "messaggio": "Trovato 1 prodotto.",
    "prodotti": [{"codice_a_barre": "8000500269169", "nome": "Kinder Cards Confezione da 5",
                  "nutriscore": "e",
                  "valori_100g": {"energia_kcal": 510.0, "grassi": 26.3, "zuccheri": 42.9,
                                  "sale": 0.445, "proteine": 11.5}}],
}, ensure_ascii=False)


def _scritte(testo: str) -> list[str]:
    return [q[0] for q in valori.estrai(testo)]


# --- Riconoscimento delle quantità nella risposta ---

def test_quantita_in_formati_diversi():
    quantita = valori.estrai("Zuccheri: 42,9 g, sale 0.445g, energia 510 kcal")
    assert [(q[1], q[2]) for q in quantita] == [(42.9, 1), (0.445, 3), (510.0, 0)]
    assert _scritte("Zuccheri: 42,9 g, sale 0.445g, energia 510 kcal") == [
        "42,9 g", "0.445g", "510 kcal"]


def test_unita_senza_distinzione_di_maiuscole():
    assert _scritte("2100 KJ, 12 MG, 5 Kcal") == ["2100 KJ", "12 MG", "5 Kcal"]


def test_base_per_100_g_esclusa():
    assert valori.estrai("Valori nutrizionali (per 100 g)") == []
    assert valori.estrai("42,9 g/100g e per 100g") == [("42,9 g", 42.9, 1)]


def test_numeri_senza_unita_ignorati():
    assert valori.estrai("5 porzioni al giorno") == []
    assert valori.estrai("codice a barre 8000500269169") == []


def test_parole_che_iniziano_per_g_non_sono_grammi():
    assert valori.estrai("3 gusti e 2 grammi") == []


# --- Valori di riferimento del turno ---

def test_valore_da_risultato_di_strumento():
    esito = valori.controlla("Contiene 42,9 g di zuccheri.", [KINDER])
    assert esito["sconosciuti"] == []
    assert esito["verificati"] == 1


def test_valore_dal_testo_di_un_passaggio():
    passaggio = json.dumps({"esito": "ok", "passaggi": [
        {"id": "3.2", "testo": "consumare circa 400 g di frutta e verdura al giorno"}]})
    assert valori.controlla("Circa 400 g al giorno [3.2].", [passaggio])["sconosciuti"] == []


def test_valore_da_messaggio_precedente():
    testi = ["Ne mangio 30 g al giorno, va bene?"]
    assert valori.controlla("Con 30 g al giorno...", testi)["sconosciuti"] == []


# candidati di troppi_risultati: nessun valore nutrizionale (caso Coca-Cola, D22)
COCA = json.dumps({"esito": "troppi_risultati", "totale": 7, "candidati": [
    {"codice_a_barre": "5449000214799", "nome": "Coca-Cola Zero", "marca": "Coca-Cola"}]})


def test_valore_inventato():
    esito = valori.controlla("La Coca-Cola Zero ha 0 g di zuccheri.", [COCA])
    assert esito["sconosciuti"] == ["0 g"]


# --- Abbinamento della quantità al nutriente ---

ORIGINAL = json.dumps({"esito": "ok", "prodotti": [{
    "codice_a_barre": "5449000054227", "nome": "Coca-Cola Original Taste",
    "valori_100g": {"energia_kcal": 42.0, "grassi": 0.0, "zuccheri": 10.6, "sale": 0.0,
                    "proteine": 0.0}}]})


def test_zero_preso_dalla_memoria_caso_del_01_12():
    """Senza abbinamento lo «0 g» coincideva con grassi/sale/proteine a 0.0."""
    testo = "| Coca-Cola Zero | Non specificato, ma contengono **0 g** di zuccheri. |"
    assert valori.controlla(testo, [ORIGINAL])["sconosciuti"] == ["0 g"]
    assert valori.controlla("Zuccheri: 10,6 g, grassi 0 g", [ORIGINAL])["sconosciuti"] == []


def test_nutriente_che_precede_sulla_stessa_riga():
    testo = "| Grassi | 26.3 g |\nZuccheri: 42,9 g"
    assert valori.controlla(testo, [KINDER])["sconosciuti"] == []
    # stesso numero ma nutriente sbagliato: 26.3 non è uno zucchero
    assert valori.controlla("Zuccheri: 26,3 g", [KINDER])["sconosciuti"] == ["26,3 g"]


def test_nutriente_su_un_altra_riga_non_conta():
    assert valori.abbinamento("Zuccheri:\n26,3 g", 10, "g") is None


def test_unita_dell_energia():
    assert valori.controlla("Grassi 26,3 g e 510 kcal", [KINDER])["sconosciuti"] == []
    assert valori.controlla("Grassi 26,3 g e 26 kcal", [KINDER])["sconosciuti"] == ["26 kcal"]


def test_altra_quantita_in_mezzo():
    testo = "Zuccheri 42,9 g, 26,3 g"
    assert valori.abbinamento(testo, testo.index("26,3"), "g") is None
    assert valori.controlla(testo, [KINDER])["sconosciuti"] == []


def test_carboidrati_dopo_un_altro_nutriente_caso_del_12_12():
    """Prima «252 g di carboidrati» era abbinato ai grassi che lo precedono sulla riga."""
    fabbisogno = json.dumps({"esito": "ok", "fabbisogno": {"energia_kcal": 1835},
                             "macronutrienti": {"proteine": 69, "grassi": 61,
                                                "carboidrati": 252}})
    testo = "circa 69 g di proteine, 61 g di grassi e 252 g di carboidrati, rispettivamente."
    assert valori.abbinamento(testo, testo.index("252"), "g") == "carboidrati"
    assert valori.controlla(testo, [fabbisogno])["sconosciuti"] == []
    # stesso numero ma nutriente sbagliato: 61 non sono carboidrati
    assert valori.controlla("61 g di carboidrati", [fabbisogno])["sconosciuti"] == ["61 g"]


def test_fibre_di_un_alimento():
    alimento = json.dumps({"esito": "ok", "alimenti": [
        {"nome": "Mela con buccia", "valori_100g": {"energia_kcal": 44, "proteine": 0.2,
                                                    "carboidrati": 10.0, "grassi": 0.3,
                                                    "fibre": 2.4}}]})
    assert valori.controlla("2,4 g di fibre", [alimento])["sconosciuti"] == []
    assert valori.controlla("0,3 g di fibre", [alimento])["sconosciuti"] == ["0,3 g"]


def test_nome_frutta_e_fibra_non_e_un_nutriente():
    """Prodotto del catalogo: «fibre» è una parola intera, non una radice."""
    testo = "Frutta e fibra 375 g"
    assert valori.abbinamento(testo, testo.index("375"), "g") is None


def test_valore_citato_da_un_testo():
    passaggio = json.dumps({"esito": "ok", "passaggi": [
        {"id": "5.1", "testo": "non superare 5 g di sale al giorno"}]})
    assert valori.controlla("Al massimo 5 g di sale [5.1].", [passaggio])["sconosciuti"] == []


# --- Tolleranza di arrotondamento ---

def test_valore_arrotondato():
    assert valori.controlla("Sale: 0,45 g", [KINDER])["sconosciuti"] == []
    assert valori.controlla("Sale: 0,4 g", [KINDER])["sconosciuti"] == []
    assert valori.controlla("Grassi: 26 g", [KINDER])["sconosciuti"] == []


def test_arrotondamento_oltre_la_tolleranza():
    assert valori.controlla("Grassi: 27 g", ['{"grassi": 26.3}'])["sconosciuti"] == ["27 g"]


# --- Nota per i valori non verificati ---

def test_nota_aggiunta_testo_intatto_senza_duplicati():
    testo = "Zuccheri 42,9 g; la versione Zero ha 0 g, davvero 0 g."
    esito = valori.controlla(testo, ['{"zuccheri": 42.9}'])
    assert esito["risposta"].startswith(testo)
    nota = esito["risposta"][len(testo):]
    assert nota.count("0 g") == 1
    assert "Il valore 0 g non risulta" in nota
    assert "etichetta" in nota
    assert esito["sconosciuti"] == ["0 g"]
    assert esito["verificati"] == 1


def test_nota_al_plurale():
    esito = valori.controlla("Ha 0 g di zuccheri e 3 kcal.", [COCA])
    assert "I valori 0 g, 3 kcal non risultano" in esito["risposta"]


def test_nessuna_nota_se_tutto_verificato_o_senza_quantita():
    for testo in ("Zuccheri: 42,9 g, energia 510 kcal (per 100 g).", "Quale yogurt intendi?"):
        assert valori.controlla(testo, [KINDER])["risposta"] == testo


def test_nota_insieme_a_quella_delle_citazioni():
    testo = "Testo [7.1].\n\n> ⚠ La fonte [7.1] non risulta dai risultati della ricerca."
    esito = valori.controlla(testo + " Ha 0 g.", [])
    assert "La fonte [7.1]" in esito["risposta"]
    assert "Il valore 0 g" in esito["risposta"]
