"""Funzioni sul testo dei passaggi, senza dipendenze (change rag-advanced-retrieval, D9).

`accorcia` la usano il server MCP (testo restituito all'agente) e il reranking (testo dei candidati
nel prompt): sta qui perché la ricerca avanzata non debba importare il server MCP e, con lui, fastmcp.
"""

QUOTA_CONFINE = 0.8  # si taglia all'ultimo spazio solo se cade oltre l'80% del massimo
PUNTEGGIATURA_DI_CODA = " \t\n,;:.–-("


def accorcia(testo: str, massimo: int) -> tuple[str, bool]:
    """Testo entro `massimo` caratteri più «…», tagliato a un confine di parola. Restituisce (testo, accorciato)."""
    if len(testo) <= massimo:
        return testo, False
    taglio = testo[:massimo]
    spazio = max(taglio.rfind(" "), taglio.rfind("\n"))
    if spazio > massimo * QUOTA_CONFINE:
        taglio = taglio[:spazio]
    return taglio.rstrip(PUNTEGGIATURA_DI_CODA) + "…", True
