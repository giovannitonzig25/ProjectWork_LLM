"""Indicizzazione con Qdrant in memoria ed embedder finto: nessun servizio necessario."""


import pytest
from qdrant_client import QdrantClient

from rag.chunking import genera_chunk
from rag.configurazione import carica
from rag.embedding import EmbeddingNonDisponibile
from rag.indice import conta_punti, leggi_metadati
from rag.ingestion import ErroreIngestion, indicizza, main, solo_indici
from rag.struttura import Direttiva, Documento, Sezione
from tests.finti import EmbedderFinto



def documento() -> Documento:
    testo = " ".join(f"Frase {i} sul sale e sulla salute del cuore, con qualche parola in più." for i in range(60))
    sezioni = [Sezione(7, 1, "COME COMPORTARSI", testo, [(0, 102)]),
               Sezione(7, 2, "1. Abbiamo bisogno del sale?", "Il sodio serve. " * 20, [(0, 102)])]
    return Documento([Direttiva(7, "Il sale? Meno è meglio", 102, 110, sezioni)], [])


def chunk(dimensione=1200, overlap=200, impronta="imp-1"):
    return genera_chunk(documento(), "sezione", dimensione, overlap, impronta)


@pytest.fixture
def config():
    return carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto"})


@pytest.fixture
def client():
    return QdrantClient(":memory:")


def test_due_ingestion_stesso_numero_di_punti(config, client):
    c = chunk()
    indicizza(config, c, embed=EmbedderFinto(), client=client)
    ids_1 = sorted(str(p.id) for p in client.scroll("prova", limit=1000)[0])
    indicizza(config, c, embed=EmbedderFinto(), client=client)
    ids_2 = sorted(str(p.id) for p in client.scroll("prova", limit=1000)[0])
    assert conta_punti(client, config) == len(c) and ids_1 == ids_2
    meta = leggi_metadati(client, config)
    assert meta["modello_embedding"] == "modello-finto" and meta["dimensione"] == 16
    info = client.get_collection("prova").config.params.vectors
    assert info.distance.value == "Cosine" and info.size == 16


def test_cambio_di_chunking_lascia_solo_i_nuovi_punti(config, client):
    indicizza(config, chunk(1200, 200, "imp-1200"), embed=EmbedderFinto(), client=client)
    nuovi = chunk(500, 100, "imp-500")
    indicizza(config, nuovi, embed=EmbedderFinto(), client=client)
    punti = client.scroll("prova", limit=1000, with_payload=True)[0]
    assert len(punti) == len(nuovi)
    assert {p.payload["impronta"] for p in punti} == {"imp-500"}


def test_errore_di_embedding_non_tocca_la_collezione(config, client):
    c = chunk()
    indicizza(config, c, embed=EmbedderFinto(), client=client)
    guasto = EmbedderFinto(guasto=EmbeddingNonDisponibile("LM Studio spento (http://x) modello y"))
    with pytest.raises(ErroreIngestion, match="LM Studio spento"):
        indicizza(config, chunk(500, 100, "imp-nuova"), embed=guasto, client=client)
    punti = client.scroll("prova", limit=1000, with_payload=True)[0]
    assert len(punti) == len(c) and {p.payload["impronta"] for p in punti} == {"imp-1"}


def test_modello_diverso_rifiutato_senza_modifiche(config, client):
    c = chunk()
    indicizza(config, c, embed=EmbedderFinto(), client=client)
    altro = carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "altro-modello"})
    embed = EmbedderFinto(modello="altro-modello")
    with pytest.raises(ErroreIngestion, match=r"modello-finto.*altro-modello.*--ricrea"):
        indicizza(altro, c, embed=embed, client=client)
    assert embed.chiamate == []                                 # fermato prima degli embedding
    assert leggi_metadati(client, config)["modello_embedding"] == "modello-finto"
    assert conta_punti(client, config) == len(c)


def test_ricrea_esplicito(config, client):
    indicizza(config, chunk(), embed=EmbedderFinto(), client=client)
    altro = carica({"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "altro-modello"})
    nuovi = chunk(500, 100, "imp-altro")
    indicizza(altro, nuovi, ricrea=True, embed=EmbedderFinto(dimensione=8), client=client)
    meta = leggi_metadati(client, altro)
    assert meta["modello_embedding"] == "altro-modello" and meta["dimensione"] == 8
    assert conta_punti(client, altro) == len(nuovi)


def test_comando_con_pdf_mancante(monkeypatch, capsys):
    monkeypatch.setenv("CREA_PDF_PATH", "dati/non-esiste.pdf")
    assert main(["--solo-analisi"]) == 1
    assert "non trovato" in capsys.readouterr().err


def test_solo_indici_senza_embedding_e_punti_invariati(config, client, capsys):
    finto = EmbedderFinto()
    indicizza(config, chunk(), embed=finto, client=client)
    chiamate, prima = len(finto.chiamate), sorted((str(p.id), tuple(p.vector)) for p in
                                                  client.scroll("prova", limit=100, with_vectors=True)[0])
    assert solo_indici(config, client=client) == 0
    dopo = sorted((str(p.id), tuple(p.vector)) for p in client.scroll("prova", limit=100, with_vectors=True)[0])
    assert dopo == prima and len(finto.chiamate) == chiamate
    assert f"{len(prima)} punti" in capsys.readouterr().out
    with pytest.raises(ErroreIngestion, match="python -m rag.ingestion"):
        solo_indici(config, client=QdrantClient(":memory:"))
