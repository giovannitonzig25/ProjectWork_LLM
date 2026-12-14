import pytest

from rag.configurazione import carica
from rag.embedding import (DimensioneIncoerente, EmbeddingNonDisponibile, client_lm_studio, embed_documenti,
                           embed_domanda)
from rag.embedding import testo_per_embedding as arricchisci  # "testo..." verrebbe raccolto da pytest
from rag.chunking import genera_chunk
from rag.struttura import Direttiva, Documento, Sezione
from tests.finti import EmbedderFinto


def test_lotti_e_prefisso():
    finto = EmbedderFinto()
    testi = [f"chunk {i}" for i in range(450)]
    vettori = embed_documenti(finto, testi, "search_document: ", 32)
    assert len(finto.chiamate) == 15                       # 450 testi a lotti di 32
    assert len(vettori) == 450 and {len(v) for v in vettori} == {16}
    assert finto.chiamate[0][0] == "search_document: chunk 0"
    assert testi[0] == "chunk 0"                           # il testo originale non cambia


def test_prefisso_della_domanda():
    finto = EmbedderFinto()
    embed_domanda(finto, "Quanto sale al giorno?", "search_query: ")
    assert finto.chiamate == [["search_query: Quanto sale al giorno?"]]


def test_dimensione_incoerente():
    risposte = iter([[[0.1] * 8], [[0.1] * 4]])
    with pytest.raises(DimensioneIncoerente):
        embed_documenti(lambda testi: next(risposte), ["a", "b"], "", 1)


def test_lm_studio_spento_messaggio_con_url_e_modello():
    config = carica({"EMBEDDING_BASE_URL": "http://127.0.0.1:9/v1"})   # porta chiusa
    embed = client_lm_studio(config)
    with pytest.raises(EmbeddingNonDisponibile, match=r"127\.0\.0\.1:9.*text-embedding-nomic-embed-text-v1\.5"):
        embed(["testo"])


def test_testo_per_embedding_con_e_senza_titoli():
    sezione = Sezione(7, 2, "1. Abbiamo bisogno del sale?", "Il sodio serve, ma meno di 5 g di sale.", [(0, 102)])
    c = genera_chunk(Documento([Direttiva(7, "Il sale? Meno è meglio", 102, 110, [sezione])], []),
                     "sezione", 1200, 200, "imp")[0]
    assert arricchisci(c, "nessuno") == c.testo                     # baseline
    assert arricchisci(c, "titoli") == ("Direttiva 7. Il sale? Meno è meglio\n"
                                               "Sezione: 1. Abbiamo bisogno del sale?\n\n" + c.testo)
