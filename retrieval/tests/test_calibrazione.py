"""Calibrazione delle soglie dai risultati della valutazione (rag-soglie-affidabilita D6, D7)."""

import json

import pytest

from rag.calibrazione import CalibrazioneNonValida, calibra, griglia, main, markdown


def _p(direttiva, pagina, punteggio, id_=None):
    return {"id": id_ or f"d{direttiva}-s1-c{pagina}", "direttiva": direttiva, "pagina": pagina,
            "pagina_fine": pagina, "sezione": "S", "punteggio": punteggio}


def _riga(id_, risultati, fonte_attesa=None, tipo=None, **altro):
    con = fonte_attesa is not None
    riga = {"id": id_, "domanda": id_, "tipo": tipo or ("semplice" if con else "senza_risposta"),
            "fonte_attesa": fonte_attesa or "nessuna (senza risposta nel corpus)", "con_risposta": con,
            "esito_ricerca": "ok" if risultati else "nessun_risultato", "posizione": None,
            "punteggio_pertinente": None, "punteggio_migliore": risultati[0]["punteggio"] if risultati else None,
            "nei_primi_k": False, "k": 5, "risultati": risultati, "modalita": "base",
            "soglia_bassa": 0.0, "soglia_alta": 0.0, "direttiva_filtro": None}
    riga.update(altro)
    return riga


def _righe(*righe):
    return {r["id"]: r for r in righe}


# una domanda con la fonte in posizione 2 a 0.709, una senza risposta con migliore 0.698
GIROVITA = _riga("girovita", [_p(1, 30, 0.72), _p(1, 26, 0.709)], "dir. 1, p. 26")
TIRAMISU = _riga("tiramisu", [_p(10, 148, 0.698), _p(5, 80, 0.66)])
OLIO = _riga("olio", [_p(13, 229, 0.719)])


def test_griglia():
    valori = griglia()
    assert (valori[0], valori[-1], len(valori)) == (0.60, 0.80, 21)
    assert 0.70 in valori and 0.71 in valori                 # nessun errore di arrotondamento


def test_fonte_persa():
    c = calibra(_righe(GIROVITA, TIRAMISU))
    per_soglia = {r["soglia"]: r for r in c["bassa"]}
    assert per_soglia[0.70]["fonti_perse"] == 0
    assert per_soglia[0.71]["fonti_perse"] == 1
    assert c["scelta"]["bassa"] == 0.70                      # la più alta che non perde fonti


def test_lista_vuota_corretta():
    c = calibra(_righe(GIROVITA, TIRAMISU))
    per_soglia = {r["soglia"]: r for r in c["bassa"]}
    assert per_soglia[0.69]["vuote_corrette"] == 0
    assert per_soglia[0.70]["vuote_corrette"] == 1           # 0.698 < 0.70: la lista resta vuota
    assert c["senza_risposta"] == 1


def test_alta_sopra_il_migliore_senza_risposta():
    c = calibra(_righe(GIROVITA, TIRAMISU, OLIO))
    assert c["scelta"] == {"bassa": 0.70, "alta": 0.72}     # 0.72 > 0.719
    alta = {r["soglia"]: r for r in c["alta"]}
    assert alta[0.72]["senza_risposta_alta"] == 0 and alta[0.71]["senza_risposta_alta"] == 1
    # la fonte del girovita (0.709) è trovata ma sotto la alta: costo della scelta
    assert (alta[0.72]["fonti_alta"], alta[0.72]["fonti_media"]) == (0, 1)
    uguale = _riga("uguale", [_p(13, 229, 0.72)])           # migliore uguale a un valore della griglia
    assert calibra(_righe(GIROVITA, TIRAMISU, uguale))["scelta"]["alta"] == 0.73


def test_alta_uguale_alla_bassa_se_minore():
    forte = _riga("forte", [_p(2, 46, 0.78)], "dir. 2, p. 46")
    c = calibra(_righe(forte, TIRAMISU))
    assert c["scelta"] == {"bassa": 0.78, "alta": 0.78}      # alta dal criterio 0.70, minore della bassa


def test_composte_fonte_per_fonte_e_vuote_con_risposta():
    composta = _riga("composta", [_p(3, 51, 0.80), _p(9, 70, 0.75), _p(5, 75, 0.73)],
                     "dir. 3, p. 51 + dir. 5, p. 75, 82", tipo="composta")
    alcol = _riga("alcol", [_p(8, 120, 0.705)], "dir. 8, p. 111")       # fonte non trovata: non vincola
    c = calibra(_righe(composta, alcol, TIRAMISU))
    per_soglia = {r["soglia"]: r for r in c["bassa"]}
    assert per_soglia[0.73]["fonti_perse"] == 0 and per_soglia[0.74]["fonti_perse"] == 1
    assert per_soglia[0.71]["vuote_con_risposta"] == 1                   # alcol: tutto sotto 0.71
    assert c["fonti_trovate"] == 2 and c["scelta"]["bassa"] == 0.73


def test_rifiuta_file_con_soglie_o_modalita_avanzata():
    with pytest.raises(CalibrazioneNonValida, match="soglie a 0"):
        calibra(_righe(GIROVITA, {**TIRAMISU, "soglia_bassa": 0.70}))
    with pytest.raises(CalibrazioneNonValida, match="base"):
        calibra(_righe(GIROVITA, {**TIRAMISU, "modalita": "reranking"}))


def test_main_rifiuta_senza_tabella(tmp_path, capsys):
    file = tmp_path / "con_soglie.jsonl"
    file.write_text(json.dumps({**GIROVITA, "soglia_bassa": 0.70}) + "\n", encoding="utf-8")
    uscita = tmp_path / "calibrazione.md"
    assert main([str(file), "--uscita", str(uscita)]) == 1
    assert "soglie a 0" in capsys.readouterr().err and not uscita.exists()


def test_ripetibilita(tmp_path):
    file = tmp_path / "base.jsonl"
    file.write_text("".join(json.dumps(r) + "\n" for r in (GIROVITA, TIRAMISU, OLIO)), encoding="utf-8")
    uscite = [tmp_path / "a.md", tmp_path / "b.md"]
    for u in uscite:
        assert main([str(file), "--uscita", str(u)]) == 0
    a, b = (u.read_text(encoding="utf-8") for u in uscite)
    assert a == b
    assert "**Coppia scelta: soglia bassa 0.70, soglia alta 0.72**" in a
    assert markdown(calibra(_righe(GIROVITA, TIRAMISU, OLIO)), ["base.jsonl"]) == \
        markdown(calibra(_righe(GIROVITA, TIRAMISU, OLIO)), ["base.jsonl"])
