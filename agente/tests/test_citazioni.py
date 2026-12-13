"""Un test per ogni scenario della spec controllo-citazioni."""

from grafo import citazioni

PASSAGGI = {
    "12.3": {"id": "12.3", "direttiva": "frutta-verdura", "sezione": "Quanta frutta", "pagina": 41},
    "12.4": {"id": "12.4", "documento": "Linee guida CREA 2018", "direttiva": "frutta-verdura",
             "sezione": "Varietà", "pagina": 42},
    "12.5": {"id": "12.5", "direttiva": "frutta-verdura", "sezione": "Stagionalità", "pagina": 43},
}


def test_citazioni_singole_e_multiple():
    assert citazioni.estrai("5 porzioni [12.3] e varietà [12.4, 12.5]") == ["12.3", "12.4", "12.5"]


def test_collegamento_markdown_ignorato():
    assert citazioni.estrai("vedi [linee guida](https://www.crea.gov.it)") == []


def test_testo_con_spazi_non_e_citazione():
    assert citazioni.estrai("[vedi sopra] e [12.3]") == ["12.3"]


def test_citazione_valida():
    assert citazioni.verifica(["12.3"], PASSAGGI) == (["12.3"], [])


def test_citazione_sconosciuta():
    assert citazioni.verifica(["7.1"], PASSAGGI) == ([], ["7.1"])


def test_nota_aggiunta_e_testo_intatto():
    testo = "Almeno 5 porzioni [12.3]. Bere 2 litri d'acqua [7.1]."
    esito = citazioni.controlla(testo, PASSAGGI)
    assert esito["risposta"].startswith(testo)
    assert "[7.1]" in esito["risposta"][len(testo):]
    assert "verificare" in esito["risposta"]
    assert esito["sconosciute"] == ["7.1"]


def test_nessuna_nota_se_tutte_verificate_o_nessuna_citazione():
    for testo in ("Almeno 5 porzioni [12.3].", "Ciao, come posso aiutarti?"):
        assert citazioni.controlla(testo, PASSAGGI)["risposta"] == testo


def test_fonti_dai_soli_passaggi_citati_e_verificati():
    esito = citazioni.controlla("A [12.4]. B [12.4]. C [7.1].", PASSAGGI)
    assert esito["fonti"] == [{
        "id": "12.4", "documento": "Linee guida CREA 2018", "direttiva": "frutta-verdura",
        "titolo_direttiva": None, "sezione": "Varietà", "pagina": 42,
    }]


def test_fonte_con_direttiva_numerica_e_titolo():
    passaggi = {"d7-s1-c1": {"id": "d7-s1-c1", "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio",
                             "sezione": "COME COMPORTARSI", "pagina": 101}}
    [fonte] = citazioni.controlla("Meno sale [d7-s1-c1].", passaggi)["fonti"]
    assert fonte["direttiva"] == 7 and fonte["titolo_direttiva"] == "Il sale? Meno è meglio"


def test_documento_assente_resta_none():
    [fonte] = citazioni.controlla("A [12.3].", PASSAGGI)["fonti"]
    assert fonte["documento"] is None and fonte["pagina"] == 41


def test_nessuna_citazione_fonti_vuote():
    assert citazioni.controlla("Nessuna fonte qui.", PASSAGGI)["fonti"] == []


def test_ordine_della_prima_citazione():
    esito = citazioni.controlla("[12.5] poi [12.3] poi [12.5]", PASSAGGI)
    assert [f["id"] for f in esito["fonti"]] == ["12.5", "12.3"]
