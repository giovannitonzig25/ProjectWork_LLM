"""Passo 5 della pipeline: embedding con LM Studio tramite l'API compatibile OpenAI (design D10).

Un solo modello, letto dalla configurazione, per documenti e domande. I prefissi di
nomic-embed-text-v1.5 ("search_document: " / "search_query: ") si aggiungono SOLO al
testo inviato al modello: il testo dei chunk salvato e restituito resta quello originale.
"""

from collections.abc import Callable

from openai import APIConnectionError, APIError, APITimeoutError, OpenAI

from rag.configurazione import Configurazione

# Funzione che trasforma una lista di testi in una lista di vettori: quella reale chiama
# LM Studio, nei test si usa un embedder finto con la stessa firma.
FunzioneEmbedding = Callable[[list[str]], list[list[float]]]


class EmbeddingNonDisponibile(Exception):
    """LM Studio non risponde o il modello non è caricato: il messaggio indica URL e modello."""


class DimensioneIncoerente(Exception):
    """Il modello ha restituito vettori di dimensioni diverse."""


def client_lm_studio(config: Configurazione) -> FunzioneEmbedding:
    """Embedder reale: una richiesta a /v1/embeddings per ogni lista di testi."""
    client = OpenAI(base_url=config.embedding_base_url, api_key=config.embedding_api_key,
                    timeout=60, max_retries=1)

    def embed(testi: list[str]) -> list[list[float]]:
        try:
            risposta = client.embeddings.create(model=config.embedding_modello, input=testi)
        except (APIConnectionError, APITimeoutError):
            raise EmbeddingNonDisponibile(
                f"Il servizio di embedding non risponde ({config.embedding_base_url}): verificare che "
                f"LM Studio sia avviato con il modello {config.embedding_modello} caricato."
            ) from None
        except APIError as errore:  # es. modello inesistente o non caricato
            raise EmbeddingNonDisponibile(
                f"LM Studio ha rifiutato la richiesta per il modello {config.embedding_modello} "
                f"({config.embedding_base_url}): {errore.message}"
            ) from None
        return [d.embedding for d in sorted(risposta.data, key=lambda d: d.index)]

    return embed


def testo_per_embedding(chunk, arricchimento: str) -> str:
    """Testo del chunk da inviare al modello (il prefisso si aggiunge dopo, in embed_documenti).

    Con "titoli" il chunk è preceduto da direttiva e sezione, per dare al vettore il contesto che il testo
    da solo non ha (Lez. 7, es. 2B). Il testo salvato nel payload e restituito dalla ricerca non cambia.
    """
    if arricchimento == "nessuno":
        return chunk.testo
    return f"Direttiva {chunk.direttiva}. {chunk.titolo_direttiva}\nSezione: {chunk.sezione}\n\n{chunk.testo}"


def embed_documenti(embed: FunzioneEmbedding, testi: list[str], prefisso: str, lotto: int) -> list[list[float]]:
    """Vettori dei chunk, calcolati a lotti; tutti devono avere la stessa dimensione."""
    vettori: list[list[float]] = []
    for inizio in range(0, len(testi), lotto):
        vettori += embed([prefisso + t for t in testi[inizio:inizio + lotto]])
    dimensioni = {len(v) for v in vettori}
    if len(dimensioni) > 1:
        raise DimensioneIncoerente(f"Il modello ha restituito vettori di dimensioni diverse: {sorted(dimensioni)}.")
    if len(vettori) != len(testi):
        raise DimensioneIncoerente(f"Attesi {len(testi)} vettori, ricevuti {len(vettori)}.")
    return vettori


def embed_domanda(embed: FunzioneEmbedding, domanda: str, prefisso: str) -> list[float]:
    """Vettore della domanda originale, con il prefisso per le domande."""
    return embed([prefisso + domanda])[0]
