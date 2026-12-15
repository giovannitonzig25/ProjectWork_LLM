import dataclasses
import hashlib
import json
from datetime import datetime

import pytest

from rag.confronto import ConfrontoNonValido, confronta, confronta_molti, leggi, main as main_confronto, \
    markdown_molti, riassunto
from rag.valutazione import (CARTELLA_RISULTATI, FILE_DOMANDE, FILE_DOMANDE_COMPOSTE, pertinente, tabella_markdown,
                             valuta_domanda)
from rag.configurazione import carica

DOMANDA = {"id": "sale", "domanda": "Quanto sale?", "direttiva_attesa": 7, "pagine_attese": [101, 102]}


def passaggio(direttiva, pagina, pagina_fine=None, punteggio=0.7, id_="d7-s1-c1"):
    return {"id": id_, "direttiva": direttiva, "pagina": pagina, "pagina_fine": pagina_fine or pagina,
            "sezione": "S", "punteggio": punteggio}


def test_pertinenza_direttiva_e_pagine_sovrapposte():
    assert pertinente(passaggio(7, 102, 103), DOMANDA)
    assert pertinente(passaggio(7, 100, 101), DOMANDA)
    assert not pertinente(passaggio(7, 103, 104), DOMANDA)      # pagine non sovrapposte
    assert not pertinente(passaggio(6, 101), DOMANDA)           # direttiva diversa
    assert not pertinente(passaggio(7, 101), {**DOMANDA, "direttiva_attesa": None, "pagine_attese": []})


def test_riga_e_tabella():
    risultato = {"esito": "ok", "passaggi": [passaggio(6, 92, punteggio=0.81, id_="d6-s1-c1"),
                                             passaggio(7, 101, punteggio=0.78)]}
    riga = valuta_domanda(DOMANDA, risultato, 5)
    assert (riga["posizione"], riga["punteggio_pertinente"], riga["punteggio_migliore"], riga["nei_primi_k"]) \
        == (2, 0.78, 0.81, True)
    senza = valuta_domanda({"id": "x", "domanda": "Tiramisù?", "direttiva_attesa": None, "pagine_attese": []},
                           {"esito": "ok", "passaggi": [passaggio(10, 148, punteggio=0.66)]}, 5)
    md = tabella_markdown([riga, senza], carica({}), 5, "oggi")
    assert "trovata nei primi 5 in 1 casi su 1" in md
    assert "| Quanto sale? | dir. 7, p. 101, 102 | 2 | 0.780 | 0.810 | sì |" in md
    assert "| Tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.660 | — |" in md


def test_file_delle_domande():
    dati = json.loads(FILE_DOMANDE.read_text(encoding="utf-8"))["domande"]
    con = [d for d in dati if d["direttiva_attesa"]]
    assert len(con) >= 8 and len(dati) - len(con) >= 2
    assert all(1 <= d["direttiva_attesa"] <= 13 and d["pagine_attese"] for d in con)


def _riga(id_, posizione, risultati, con_risposta=True):
    punteggi = {r[0]: r[1] for r in risultati}
    pertinente_id = risultati[posizione - 1][0] if posizione else None
    return {"id": id_, "domanda": id_, "con_risposta": con_risposta, "posizione": posizione, "k": 5,
            "punteggio_pertinente": punteggi.get(pertinente_id), "punteggio_migliore": risultati[0][1],
            "risultati": [{"id": i, "punteggio": p} for i, p in risultati]}


def test_confronto_tra_valutazioni():
    a = {"x": _riga("x", None, [("d1-s1-c1", 0.70), ("d8-s3-c7", 0.69)]),
         "y": _riga("y", 1, [("d4-s1-c1", 0.74), ("d8-s9-c4", 0.73)]),
         "z": _riga("z", None, [("d5-s4-c5", 0.72)], con_risposta=False)}
    b = {"x": _riga("x", 2, [("d8-s3-c7", 0.71), ("d1-s1-c1", 0.70)]),
         "y": _riga("y", None, [("d8-s9-c4", 0.75), ("d4-s2-c1", 0.70)]),
         "z": _riga("z", None, [("d5-s4-c5", 0.70)], con_risposta=False)}
    c = confronta(a, b)
    assert [d["esito"] for d in c["domande"]] == ["migliorata", "peggiorata", "—"]
    assert (c["metriche_a"]["hit"], c["metriche_a"]["mrr"]) == (0.5, 0.5)
    assert (c["metriche_b"]["hit"], c["metriche_b"]["mrr"]) == (0.5, 0.25)
    assert not c["equivalenti"]
    # stessi ID e posizioni, punteggi entro la tolleranza: equivalenti; oltre: no
    quasi = {i: {**r, "risultati": [{**x, "punteggio": x["punteggio"] + 0.001} for x in r["risultati"]]}
             for i, r in a.items()}
    assert confronta(a, quasi)["equivalenti"] and not confronta(a, quasi, tolleranza=0.0005)["equivalenti"]
    with pytest.raises(ConfrontoNonValido, match="z"):
        confronta(a, {i: r for i, r in b.items() if i != "z"})


def test_valutazione_rifiuta_arricchimento_diverso_dalla_collezione(tmp_path):
    from qdrant_client import QdrantClient

    from rag.chunking import genera_chunk
    from rag.ingestion import indicizza
    from rag.struttura import Direttiva, Documento, Sezione
    from rag.valutazione import esegui
    from tests.finti import EmbedderFinto
    base = {"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto", "EMBEDDING_ARRICCHIMENTO": "nessuno",
            "RICERCA_SOGLIA_BASSA": "0", "RICERCA_SOGLIA_ALTA": "0"}
    client = QdrantClient(":memory:")
    documento = Documento([Direttiva(7, "Il sale? Meno è meglio", 102, 110,
                                     [Sezione(7, 1, "COME COMPORTARSI", "Meno sale.", [(0, 102)])])], [])
    indicizza(carica(base), genera_chunk(documento, "sezione", 1200, 200, "imp"), embed=EmbedderFinto(), client=client)
    with pytest.raises(RuntimeError, match="arricchimento 'nessuno'.*'titoli'"):
        esegui(carica({**base, "EMBEDDING_ARRICCHIMENTO": "titoli"}), 5, cartella=tmp_path,
               embed=EmbedderFinto(), client=client)
    _, md = esegui(carica(base), 5, cartella=tmp_path, embed=EmbedderFinto(), client=client)
    assert md.name.endswith("_arr-nessuno_mod-base_k5.md") and "Arricchimento del testo indicizzato: `nessuno`" in md.read_text(
        encoding="utf-8")


# --- rag-advanced-retrieval, gruppo 6: domande composte, modalità, confronto tra più file ---

COMPOSTA = {"id": "c", "domanda": "Legumi e pesce?",
            "fonti_attese": [{"direttiva": 3, "pagine": [51]}, {"direttiva": 9, "pagine": [130]}]}
SENZA = {"id": "s", "domanda": "Tiramisù?", "direttiva_attesa": None, "pagine_attese": []}
VUOTO = {"esito": "nessun_risultato", "passaggi": []}


def test_file_delle_domande_composte():
    composte = json.loads(FILE_DOMANDE_COMPOSTE.read_text(encoding="utf-8"))
    assert "PRIMA" in composte["nota"]                                  # fonti fissate prima delle ricerche
    assert len(composte["domande"]) >= 3
    for d in composte["domande"]:
        direttive = [f["direttiva"] for f in d["fonti_attese"]]
        assert len(direttive) >= 2 and len(set(direttive)) == len(direttive)
        assert all(1 <= f["direttiva"] <= 13 and f["pagine"] for f in d["fonti_attese"])
    semplici = json.loads(FILE_DOMANDE.read_text(encoding="utf-8"))["domande"]
    assert not any("fonti_attese" in d for d in semplici)                # domande.json resta com'era


def test_copertura_parziale_della_composta():
    risultato = {"esito": "ok", "passaggi": [passaggio(7, 101, id_="d7-s1-c1"), passaggio(3, 51, id_="d3-s2-c1")]}
    riga = valuta_domanda(COMPOSTA, risultato, 5, {"modalita": "reranking", "query_usate": ["Legumi e pesce?"],
                                                   "chiamate": [{"fase": "reranking"}], "durata_ms": 12,
                                                   "ripieghi": []})
    assert (riga["tipo"], riga["copertura"], riga["posizione"]) == ("composta", {"trovate": 1, "attese": 2}, 2)
    assert riga["fonte_attesa"] == "dir. 3, p. 51 + dir. 9, p. 130"
    assert (riga["modalita"], riga["durata_ms"], len(riga["chiamate"])) == ("reranking", 12, 1)
    md = tabella_markdown([riga], carica({}), 5, "oggi")
    assert "Copertura delle domande composte: 1 fonti su 2" in md and "| 1 su 2 |" in md


def test_liste_vuote_corrette_ed_errate():
    righe = [valuta_domanda(SENZA, VUOTO, 5), valuta_domanda(DOMANDA, VUOTO, 5),
             valuta_domanda(DOMANDA, {"esito": "ok", "passaggi": [passaggio(7, 101)]}, 5)]
    r = riassunto(righe)
    assert (r["vuote_corrette"], r["vuote_errate"]) == ((1, 1), 1)
    assert "Liste vuote corrette (senza risposta nel corpus): 1 su 1 · errate (con fonte attesa): 1" in \
        tabella_markdown(righe, carica({}), 5, "oggi")


def test_hit_e_mrr_escludono_le_composte():
    righe = [valuta_domanda(DOMANDA, {"esito": "ok", "passaggi": [passaggio(6, 92), passaggio(7, 101)]}, 5),
             valuta_domanda(COMPOSTA, {"esito": "ok", "passaggi": [passaggio(3, 51)]}, 5)]
    r = riassunto(righe)
    assert (r["n"], r["hit"], r["mrr"], r["copertura"]) == (1, 1.0, 0.5, (1, 2))
    assert "trovata nei primi 5 in 1 casi su 1" in tabella_markdown(righe, carica({}), 5, "oggi")


def _modalita(righe: dict, modalita: str, **cambi) -> dict:
    return {i: {**r, "modalita": modalita, **cambi.get(i, {})} for i, r in righe.items()}


def test_domanda_peggiorata_in_reranking():
    base = {"x": _riga("x", 1, [("d4-s1-c1", 0.74)]), "y": _riga("y", None, [("d8-s1-c1", 0.70)])}
    base = {i: {**r, "tipo": "semplice"} for i, r in base.items()}
    rerank = _modalita(base, "reranking", x={"posizione": None, "risultati": []})
    c = confronta_molti({"a.jsonl": base, "b.jsonl": rerank})
    md = markdown_molti(c)
    assert "- **reranking** — migliorate: nessuna; peggiorate: x" in md
    assert "| x | 1 | assente |" in md


def test_confronto_tra_un_file_di_prima_e_file_nuovi(tmp_path, capsys):
    vecchio = CARTELLA_RISULTATI / "2026-12-13_1608_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_k5.jsonl"
    righe = leggi(vecchio)
    assert all(r["modalita"] == "base" and r["chiamate"] == [] and r["durata_ms"] is None for r in righe.values())
    for nome, modalita in (("b.jsonl", "riscrittura"), ("c.jsonl", "reranking")):
        nuove = _modalita(righe, modalita)
        (tmp_path / nome).write_text("".join(
            json.dumps({**r, "chiamate": [{"fase": modalita}], "durata_ms": 900, "ripieghi": [modalita]},
                       ensure_ascii=False) + "\n" for r in nuove.values()), encoding="utf-8")
    assert main_confronto([str(vecchio), str(tmp_path / "b.jsonl"), str(tmp_path / "c.jsonl")]) == 0
    uscita = capsys.readouterr().out
    assert "| Metrica | base | riscrittura | reranking |" in uscita
    assert "| Latenza media (ms) | — | 900 | 900 |" in uscita and "| Ripieghi | 0 | riscrittura 10 | reranking 10 |" in uscita


def test_uscita_con_due_file_invariata(capsys):
    """Stessa uscita, byte per byte, prodotta da rag.confronto prima di rag-advanced-retrieval sugli stessi due
    JSONL versionati (MD5 del testo, con a capo \\n, salvato prima della modifica)."""
    a = CARTELLA_RISULTATI / "2026-12-13_1557_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_k5.jsonl"
    b = CARTELLA_RISULTATI / "2026-12-13_1608_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_k5.jsonl"
    assert main_confronto([str(a), str(b)]) == 0
    testo = capsys.readouterr().out[:-1]                                    # print aggiunge un a capo
    assert hashlib.md5(testo.encode("utf-8")).hexdigest() == "79e31be099c6d0b71e6a5a3454663b08"


@pytest.fixture()
def collezione():
    from qdrant_client import QdrantClient

    from rag.chunking import genera_chunk
    from rag.ingestion import indicizza
    from rag.struttura import Direttiva, Documento, Sezione
    from tests.finti import EmbedderFinto
    base = {"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto", "EMBEDDING_ARRICCHIMENTO": "nessuno",
            "RICERCA_SOGLIA_BASSA": "0", "RICERCA_SOGLIA_ALTA": "0"}
    client = QdrantClient(":memory:")
    documento = Documento([Direttiva(7, "Il sale? Meno è meglio", 102, 110,
                                     [Sezione(7, 1, "COME COMPORTARSI", "Meno sale.", [(0, 102)])])], [])
    indicizza(carica(base), genera_chunk(documento, "sezione", 1200, 200, "imp"), embed=EmbedderFinto(), client=client)
    return carica(base), client


def test_un_file_per_modalita_senza_sovrascrivere(tmp_path, collezione):
    from rag.generativo import GenerazioneNonRiuscita
    from rag.valutazione import esegui
    from tests.finti import EmbedderFinto, GenerativoFinto
    config, client = collezione
    adesso = datetime(2026, 12, 14, 18, 0)
    genera = GenerativoFinto({"reranking": GenerazioneNonRiuscita("timeout")})
    _, md_base = esegui(config, 5, cartella=tmp_path, adesso=adesso, embed=EmbedderFinto(), client=client)
    righe, md = esegui(dataclasses.replace(config, modalita="reranking"), 5, cartella=tmp_path, adesso=adesso,
                       embed=EmbedderFinto(), client=client, genera=genera)
    assert md.name.endswith("_mod-reranking_k5.md") and "Modalità di ricerca: `reranking`" in md.read_text(
        encoding="utf-8")
    assert md_base.exists() and md_base.name.endswith("_mod-base_k5.md")
    assert len(list(tmp_path.glob("*.jsonl"))) == 2
    assert {r["tipo"] for r in righe} == {"semplice", "senza_risposta", "composta"}   # default: i due file
    assert all(r["modalita"] == "reranking" and r["ripieghi"] == ["reranking"] and r["durata_ms"] is not None
               for r in righe)


def test_modalita_tutte(tmp_path, collezione):
    from rag.generativo import GenerazioneNonRiuscita
    from rag.valutazione import esegui_tutte
    from tests.finti import EmbedderFinto, GenerativoFinto
    config, client = collezione
    guasto = GenerazioneNonRiuscita("errore", "modello non raggiungibile")
    jsonl, confronto = esegui_tutte(config, 5, FILE_DOMANDE, cartella=tmp_path, embed=EmbedderFinto(),
                                    client=client, genera=GenerativoFinto({"riscrittura": guasto,
                                                                           "reranking": guasto}))
    assert [p.name.split("_mod-")[1] for p in jsonl] == ["base_k5.jsonl", "riscrittura_k5.jsonl",
                                                        "reranking_k5.jsonl", "entrambe_k5.jsonl"]
    testo = confronto.read_text(encoding="utf-8")
    assert confronto.name.startswith("confronto_modalita_")
    assert "| Metrica | base | riscrittura | reranking | entrambe |" in testo
    assert "| Chiamate al modello | 0 | 10 | 10 | 20 |" in testo


# --- rag-soglie-affidabilita, task 4.2: filtro per domanda, soglie e affidabilità (D8, D9) ---

def _file_domande(tmp_path, domande):
    percorso = tmp_path / "domande_prova.json"
    percorso.write_text(json.dumps({"nota": "prova", "domande": domande}, ensure_ascii=False), encoding="utf-8")
    return percorso


def test_filtro_per_direttiva_della_domanda(tmp_path, collezione):
    from rag.valutazione import esegui
    from tests.finti import EmbedderFinto
    config, client = collezione
    domande = [{**DOMANDA, "id": "senza_filtro"}, {**DOMANDA, "id": "filtro_7", "direttiva_filtro": 7},
               {**DOMANDA, "id": "filtro_6", "direttiva_filtro": 6}]
    righe, md = esegui(config, 5, _file_domande(tmp_path, domande), cartella=tmp_path, embed=EmbedderFinto(),
                       client=client)
    per_id = {r["id"]: r for r in righe}
    assert [per_id[i]["direttiva_filtro"] for i in ("senza_filtro", "filtro_7", "filtro_6")] == [None, 7, 6]
    assert per_id["filtro_7"]["esito_ricerca"] == "ok" and per_id["filtro_7"]["risultati"]
    assert per_id["filtro_6"]["esito_ricerca"] == "nessun_risultato"     # la collezione ha solo la direttiva 7
    assert "filtro per direttiva per domanda" in md.read_text(encoding="utf-8")


def test_soglie_nel_jsonl_e_nel_nome(tmp_path, collezione):
    from rag.valutazione import esegui
    from tests.finti import EmbedderFinto
    config, client = collezione
    adesso = datetime(2026, 12, 15, 10, 0)
    domande = _file_domande(tmp_path, [DOMANDA])
    _, md_zero = esegui(config, 5, domande, cartella=tmp_path, adesso=adesso, embed=EmbedderFinto(), client=client)
    assert md_zero.name.endswith("_mod-base_k5.md") and "_soglie-" not in md_zero.name
    assert "soglie sullo score: nessuna (0 e 0)" in md_zero.read_text(encoding="utf-8")
    con_soglie = dataclasses.replace(config, soglia_bassa=0.0, soglia_alta=0.99)
    righe, md = esegui(con_soglie, 5, domande, cartella=tmp_path, adesso=adesso, embed=EmbedderFinto(),
                       client=client)
    assert md.name.endswith("_mod-base_soglie-0.00-0.99_k5.md")
    assert "soglie sullo score: bassa 0.00 · alta 0.99" in md.read_text(encoding="utf-8")
    riga = json.loads(md.with_suffix(".jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert (riga["soglia_bassa"], riga["soglia_alta"], riga["direttiva_filtro"]) == (0.0, 0.99, None)
    assert riga["risultati"] and all(r["affidabilita"] == "media" for r in riga["risultati"])
    assert len(list(tmp_path.glob("*.jsonl"))) == 2                       # con e senza soglie non si sovrascrivono


def test_file_vecchio_letto_come_soglie_zero():
    vecchio = CARTELLA_RISULTATI / "2026-12-14_1436_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-base_k5.jsonl"
    righe = leggi(vecchio)
    assert all((r["soglia_bassa"], r["soglia_alta"], r["direttiva_filtro"]) == (0.0, 0.0, None)
               for r in righe.values())
