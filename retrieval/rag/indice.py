"""Passo 6 della pipeline e accesso alla collezione: Qdrant (design D9, D10, D11).

- Collezione dedicata, distanza coseno, metadati con modello e dimensione degli embedding.
- Un punto per chunk: ID UUIDv5 deterministico, vettore e payload con i metadati; upsert.
- Punti obsoleti (impronta diversa) rimossi SOLO dopo che l'upsert è riuscito.
- Nessuna cancellazione o ricreazione automatica: solo con ricrea=True, chiesto esplicitamente.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from rag.configurazione import Configurazione
from rag.documento import DOCUMENTO_ID, VERSIONE_DOCUMENTO

if TYPE_CHECKING:  # solo annotazione: importare chunking porterebbe con sé il parser e PyMuPDF
    from rag.chunking import Chunk

LOTTO_UPSERT = 64
CAMPI_COMPATIBILITA = ("modello_embedding", "dimensione", "prefisso_documento", "prefisso_domanda")


class QdrantNonRaggiungibile(Exception):
    """Qdrant non risponde all'URL configurato."""


class CollezioneAssente(Exception):
    """La collezione non esiste: va eseguita l'ingestion."""


class ModelloIncompatibile(Exception):
    """La collezione è stata creata con un altro modello di embedding o un'altra dimensione."""


def crea_client(config: Configurazione) -> QdrantClient:
    return QdrantClient(url=config.qdrant_url, timeout=10, check_compatibility=False)


def errore_connessione(config: Configurazione) -> QdrantNonRaggiungibile:
    return QdrantNonRaggiungibile(
        f"Qdrant non è raggiungibile ({config.qdrant_url}): verificare che il servizio sia avviato "
        "(docker compose up -d qdrant) e che QDRANT_URL sia corretto."
    )


def metadati_attesi(config: Configurazione, dimensione: int, stato: str = "completa") -> dict:
    """Metadati registrati nella collezione (Lez. 7: il modello usato sta nella collezione).

    `arricchimento` dice con quale testo sono stati calcolati i vettori; non blocca l'ingestion come il
    modello, perché un cambio riscrive tutti i punti con upsert. `stato` vale "in_aggiornamento" mentre
    l'ingestion scrive: una collezione rimasta così non è coerente e la ricerca la rifiuta.
    """
    return {
        "modello_embedding": config.embedding_modello,
        "dimensione": dimensione,
        "prefisso_documento": config.prefisso_documento,
        "prefisso_domanda": config.prefisso_domanda,
        "arricchimento": config.embedding_arricchimento,
        "stato": stato,
        "documento_id": DOCUMENTO_ID,
        "versione_documento": VERSIONE_DOCUMENTO,
    }


def arricchimento_registrato(metadati: dict) -> str:
    """Le collezioni create prima di rag-metadata-enrichment non hanno la chiave: valgono come baseline."""
    return metadati.get("arricchimento", "nessuno")


def in_aggiornamento(metadati: dict) -> bool:
    """Senza la chiave `stato` (collezioni della baseline) la collezione vale come completa."""
    return metadati.get("stato", "completa") == "in_aggiornamento"


def registra_metadati(client: QdrantClient, config: Configurazione, dimensione: int, stato: str) -> None:
    """Scrive sempre il dizionario completo (update_collection fonde le chiavi, verificato su 1.20)."""
    try:
        client.update_collection(config.qdrant_collezione, metadata=metadati_attesi(config, dimensione, stato))
    except ResponseHandlingException:
        raise errore_connessione(config) from None


def leggi_metadati(client: QdrantClient, config: Configurazione) -> dict | None:
    """Metadati della collezione, None se la collezione non esiste."""
    try:
        if not client.collection_exists(config.qdrant_collezione):
            return None
        return dict(client.get_collection(config.qdrant_collezione).config.metadata or {})
    except ResponseHandlingException:
        raise errore_connessione(config) from None


def differenze(registrati: dict, attesi: dict, campi=CAMPI_COMPATIBILITA) -> list[str]:
    return [f"{campo}: collezione={registrati.get(campo)!r}, configurazione={attesi.get(campo)!r}"
            for campo in campi if registrati.get(campo) != attesi.get(campo)]


def verifica_compatibilita(client: QdrantClient, config: Configurazione, dimensione: int | None = None) -> None:
    """Ferma l'ingestion prima di toccare la collezione se modello, prefissi o dimensione non coincidono."""
    registrati = leggi_metadati(client, config)
    if registrati is None:
        return
    campi = CAMPI_COMPATIBILITA if dimensione is not None else tuple(c for c in CAMPI_COMPATIBILITA if c != "dimensione")
    diverse = differenze(registrati, metadati_attesi(config, dimensione), campi)
    if diverse:
        raise ModelloIncompatibile(
            f"La collezione {config.qdrant_collezione} è stata creata con una configurazione di embedding "
            f"diversa ({'; '.join(diverse)}). Embedding incompatibili non si mescolano: rieseguire con "
            "--ricrea per cancellare e ricreare la collezione, oppure ripristinare la configurazione precedente."
        )


def prepara_collezione(client: QdrantClient, config: Configurazione, dimensione: int, ricrea: bool = False) -> bool:
    """Crea la collezione se manca (o la ricrea se richiesto). Restituisce True se è stata (ri)creata."""
    try:
        esiste = client.collection_exists(config.qdrant_collezione)
        if esiste and not ricrea:
            verifica_compatibilita(client, config, dimensione)
            crea_indici_payload(client, config)
            return False
        if esiste:
            client.delete_collection(config.qdrant_collezione)
        client.create_collection(
            config.qdrant_collezione,
            vectors_config=models.VectorParams(size=dimensione, distance=models.Distance.COSINE),
            metadata=metadati_attesi(config, dimensione),
        )
        crea_indici_payload(client, config)
        return True
    except ResponseHandlingException:
        raise errore_connessione(config) from None


INDICI_PAYLOAD = {"direttiva": models.PayloadSchemaType.INTEGER, "contiene_tabella": models.PayloadSchemaType.BOOL}


def crea_indici_payload(client: QdrantClient, config: Configurazione) -> None:
    """Indici sui campi filtrabili durante la ricerca. Idempotente; in memoria non ha effetto."""
    for campo, tipo in INDICI_PAYLOAD.items():
        client.create_payload_index(config.qdrant_collezione, campo, tipo)


def upsert(client: QdrantClient, config: Configurazione, chunk: list[Chunk], vettori: list[list[float]]) -> None:
    try:
        for inizio in range(0, len(chunk), LOTTO_UPSERT):
            client.upsert(config.qdrant_collezione, wait=True, points=[
                models.PointStruct(id=c.uuid, vector=v, payload=c.payload())
                for c, v in zip(chunk[inizio:inizio + LOTTO_UPSERT], vettori[inizio:inizio + LOTTO_UPSERT])
            ])
    except ResponseHandlingException:
        raise errore_connessione(config) from None


def _filtro_obsoleti(impronta: str) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key="documento_id", match=models.MatchValue(value=DOCUMENTO_ID))],
        must_not=[models.FieldCondition(key="impronta", match=models.MatchValue(value=impronta))],
    )


def rimuovi_obsoleti(client: QdrantClient, config: Configurazione, impronta: str) -> int:
    """Elimina i punti del documento con impronta diversa dalla corrente. Da chiamare solo dopo un upsert riuscito."""
    try:
        quanti = client.count(config.qdrant_collezione, count_filter=_filtro_obsoleti(impronta), exact=True).count
        if quanti:
            client.delete(config.qdrant_collezione, wait=True,
                          points_selector=models.FilterSelector(filter=_filtro_obsoleti(impronta)))
        return quanti
    except ResponseHandlingException:
        raise errore_connessione(config) from None


def conta_punti(client: QdrantClient, config: Configurazione) -> int:
    try:
        return client.count(config.qdrant_collezione, exact=True).count
    except ResponseHandlingException:
        raise errore_connessione(config) from None
    except (UnexpectedResponse, ValueError):
        raise CollezioneAssente(f"La collezione {config.qdrant_collezione} non esiste.") from None
