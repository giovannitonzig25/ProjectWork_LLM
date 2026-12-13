"""Comando di ingestion delle linee guida CREA (Lez. 7): script separato, non uno strumento dell'agente.

    python -m rag.ingestion --solo-analisi   # estrazione, struttura e chunk, senza servizi
    python -m rag.ingestion                  # + embedding (LM Studio) e indicizzazione (Qdrant)
    python -m rag.ingestion --ricrea         # ricrea la collezione da zero (cambio di modello)
    python -m rag.ingestion --solo-indici    # crea gli indici di payload mancanti, senza PDF né embedding

Ogni passo produce un risultato ispezionabile: dati/chunk.jsonl e il riepilogo stampato.
"""

import argparse
import collections
import json
import sys
import unicodedata
from pathlib import Path

from qdrant_client import QdrantClient

from rag.chunking import Chunk, calcola_impronta, genera_chunk
from rag.configurazione import CARTELLA_RETRIEVAL, Configurazione, ConfigurazioneNonValida, carica
from rag.embedding import (DimensioneIncoerente, EmbeddingNonDisponibile, FunzioneEmbedding, client_lm_studio,
                           embed_documenti, testo_per_embedding)
from rag.estrazione import PdfNonLeggibile, estrai_righe
from rag.indice import (CollezioneAssente, ModelloIncompatibile, QdrantNonRaggiungibile, conta_punti, crea_client,
                        crea_indici_payload, leggi_metadati, prepara_collezione, registra_metadati, rimuovi_obsoleti,
                        upsert, verifica_compatibilita)
from rag.struttura import Documento, StrutturaNonRiconosciuta, analizza, carica_esclusioni

FILE_CHUNK = CARTELLA_RETRIEVAL / "dati" / "chunk.jsonl"
CARATTERI_ATTESI = set("’‘“”«»–—…•°±≤≥×·½¼¾µ²³€")


class ErroreIngestion(Exception):
    """Errore previsto: il messaggio spiega cosa fare. Il comando termina senza traceback."""


def analisi(config: Configurazione) -> tuple[Documento, list[Chunk]]:
    """Passi 1-4: PDF -> righe -> direttive e sezioni -> chunk con metadati."""
    try:
        righe = estrai_righe(config.pdf_path)
        documento = analizza(righe, carica_esclusioni(config.esclusioni_path))
    except (PdfNonLeggibile, StrutturaNonRiconosciuta) as errore:
        raise ErroreIngestion(str(errore)) from None
    chunk = genera_chunk(documento, config.chunk_strategia, config.chunk_dimensione,
                         config.chunk_overlap, calcola_impronta(config))
    return documento, chunk


def scrivi_chunk(chunk: list[Chunk], percorso: Path = FILE_CHUNK) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        for c in chunk:
            f.write(json.dumps({"uuid": c.uuid, **c.payload()}, ensure_ascii=False) + "\n")
    return percorso


def caratteri_non_comuni(chunk: list[Chunk]) -> collections.Counter:
    """Caratteri fuori dall'italiano comune rimasti nel testo: servono a completare la tabella dei glifi."""
    conta = collections.Counter()
    for c in chunk:
        for ch in c.testo:
            if ord(ch) > 127 and ch not in CARATTERI_ATTESI and not unicodedata.category(ch).startswith("L"):
                conta[ch] += 1
    return conta


def riepilogo(documento: Documento, chunk: list[Chunk], config: Configurazione) -> str:
    righe = [f"PDF: {config.pdf_path}",
             f"Chunking: strategia={config.chunk_strategia} dimensione={config.chunk_dimensione} "
             f"overlap={config.chunk_overlap} impronta={chunk[0].impronta if chunk else '-'}",
             "", "Direttive:"]
    per_direttiva = collections.Counter(c.direttiva for c in chunk)
    for d in documento.direttive:
        righe.append(f"  {d.numero:2}. {d.titolo} — pagine {d.pagina_pdf_inizio - 1}–{d.pagina_pdf_fine - 1} "
                     f"(fisiche {d.pagina_pdf_inizio}–{d.pagina_pdf_fine}), {len(d.sezioni)} sezioni, "
                     f"{per_direttiva[d.numero]} chunk")
    lunghezze = sorted(len(c.testo) for c in chunk)
    righe += ["", f"Chunk: {len(chunk)} (caratteri: min {lunghezze[0]}, mediana {lunghezze[len(lunghezze) // 2]}, "
                  f"max {lunghezze[-1]}); con tabella {sum(c.contiene_tabella for c in chunk)}, "
                  f"qualità degradata {sum(c.qualita_estrazione == 'degradata' for c in chunk)}, "
                  f"su più pagine {sum(c.pagina != c.pagina_fine for c in chunk)}"]
    per_motivo = collections.defaultdict(list)
    for e in documento.esclusioni:
        per_motivo[e["motivo"]].append(e["pagina_pdf"])
    righe += ["", "Esclusioni (pagine fisiche):"]
    righe += [f"  - {motivo}: {sorted(set(pagine))}" for motivo, pagine in per_motivo.items()]
    rari = caratteri_non_comuni(chunk)
    righe += ["", "Caratteri non comuni rimasti: " + (", ".join(f"{ch!r}×{n}" for ch, n in rari.most_common())
                                                     or "nessuno")]
    return "\n".join(righe)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingestion delle Linee guida CREA in Qdrant.")
    parser.add_argument("--solo-analisi", action="store_true",
                        help="estrae, struttura e divide in chunk senza contattare LM Studio e Qdrant")
    parser.add_argument("--ricrea", action="store_true",
                        help="cancella e ricrea la collezione (necessario se cambia il modello di embedding)")
    parser.add_argument("--solo-indici", action="store_true",
                        help="crea gli indici di payload mancanti sulla collezione esistente, senza ricalcolare nulla")
    argomenti = parser.parse_args(argv)
    try:
        config = carica()
        if argomenti.solo_indici:
            return solo_indici(config)
        documento, chunk = analisi(config)
        percorso = scrivi_chunk(chunk)
        print(riepilogo(documento, chunk, config))
        print(f"\nChunk scritti in {percorso}")
        if argomenti.solo_analisi:
            return 0
        return indicizza(config, chunk, ricrea=argomenti.ricrea)
    except (ConfigurazioneNonValida, ErroreIngestion) as errore:
        print(f"ERRORE: {errore}", file=sys.stderr)
        return 1


def solo_indici(config: Configurazione, client: QdrantClient | None = None) -> int:
    """Indici di payload sulla collezione esistente: nessun PDF, nessun embedding, punti invariati."""
    client = client or crea_client(config)
    try:
        if leggi_metadati(client, config) is None:
            raise ErroreIngestion(f"La collezione {config.qdrant_collezione} non esiste: eseguire prima "
                                  "l'ingestion con 'python -m rag.ingestion'.")
        crea_indici_payload(client, config)
        punti = conta_punti(client, config)
    except (QdrantNonRaggiungibile, CollezioneAssente) as errore:
        raise ErroreIngestion(str(errore)) from None
    schema = client.get_collection(config.qdrant_collezione).payload_schema or {}
    print(f"Collezione {config.qdrant_collezione}: {punti} punti, indici di payload: "
          + (", ".join(f"{c} ({i.data_type.value})" for c, i in schema.items()) or "non visibili (Qdrant in memoria)"))
    return 0


def indicizza(config: Configurazione, chunk: list[Chunk], ricrea: bool = False,
              embed: FunzioneEmbedding | None = None, client: QdrantClient | None = None) -> int:
    """Passi 5-6. L'ordine protegge la collezione: nessuna modifica finché gli embedding non sono
    tutti calcolati; i punti obsoleti si rimuovono solo dopo un upsert riuscito. Durante la scrittura la
    collezione è segnata "in_aggiornamento" (la ricerca la rifiuta) e torna "completa" solo alla fine."""
    if not chunk:
        raise ErroreIngestion("Nessun chunk da indicizzare.")
    embed = embed or client_lm_studio(config)
    client = client or crea_client(config)
    try:
        if not ricrea:
            verifica_compatibilita(client, config)          # prima di calcolare gli embedding
        prima = conta_punti(client, config) if leggi_metadati(client, config) is not None else 0
        print(f"\nEmbedding di {len(chunk)} chunk con {config.embedding_modello} (lotti da "
              f"{config.embedding_lotto}, arricchimento {config.embedding_arricchimento})...", flush=True)
        testi = [testo_per_embedding(c, config.embedding_arricchimento) for c in chunk]
        vettori = embed_documenti(embed, testi, config.prefisso_documento, config.embedding_lotto)
        dimensione = len(vettori[0])
        creata = prepara_collezione(client, config, dimensione, ricrea=ricrea)
        registra_metadati(client, config, dimensione, "in_aggiornamento")
        upsert(client, config, chunk, vettori)
        rimossi = rimuovi_obsoleti(client, config, chunk[0].impronta)
        dopo = conta_punti(client, config)
        if dopo != len(chunk):
            raise ErroreIngestion(f"Attesi {len(chunk)} punti, trovati {dopo}: la collezione resta in aggiornamento "
                                  "e la ricerca la rifiuta; controllare la collezione e rieseguire l'ingestion.")
        registra_metadati(client, config, dimensione, "completa")
    except (EmbeddingNonDisponibile, DimensioneIncoerente, QdrantNonRaggiungibile,
            ModelloIncompatibile, CollezioneAssente) as errore:
        raise ErroreIngestion(f"{errore} Nessun punto esistente è stato cancellato. Se l'errore è avvenuto durante "
                              "la scrittura, la collezione resta segnata come in aggiornamento e la ricerca la "
                              "rifiuta finché l'ingestion non viene rieseguita fino in fondo.") from None
    print(f"Collezione {config.qdrant_collezione} ({config.qdrant_url}): "
          f"{'creata' if creata else 'esistente'}, dimensione {dimensione}, distanza coseno, "
          f"arricchimento {config.embedding_arricchimento}, stato completa")
    print(f"Punti: prima {prima}, scritti {len(chunk)} (upsert), obsoleti rimossi {rimossi}, dopo {dopo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
