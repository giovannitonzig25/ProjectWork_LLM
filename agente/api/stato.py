"""Controlli di GET /health (design api-agente, D6): modello, catalogo, stato complessivo.

Nessun controllo genera testo con il modello: per LM Studio basta l'elenco dei modelli
(`GET /v1/models`, endpoint standard compatibile con OpenAI).
"""

import sqlite3

import httpx

from catalogo import db
from catalogo.acquisizione import MINIMO_PER_CATEGORIA, MINIMO_TOTALE, catalogo_completo
from grafo.configurazione import Configurazione

COMANDO_CATALOGO = "python -m catalogo.acquisizione"


async def controlla_modello(config: Configurazione, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    """Il server del modello risponde e il modello configurato è tra quelli disponibili?"""
    nome = config.llm_modello
    if not nome:
        return {"disponibile": False, "nome": None,
                "messaggio": "Modello non configurato: impostare la variabile LLM_MODELLO."}
    url = config.llm_base_url.rstrip("/") + "/models"
    try:
        async with httpx.AsyncClient(timeout=config.health_timeout, transport=transport) as client:
            risposta = await client.get(url, headers={"Authorization": f"Bearer {config.llm_api_key}"})
    except httpx.HTTPError:  # connessione rifiutata, timeout, nome host sconosciuto
        return {"disponibile": False, "nome": nome, "messaggio": (
            f"Il server del modello non risponde ({config.llm_base_url}): "
            "verificare che LM Studio sia avviato.")}
    if risposta.status_code != 200:
        return {"disponibile": False, "nome": nome, "messaggio": (
            f"Il server del modello ha risposto con un errore (HTTP {risposta.status_code}).")}
    try:
        disponibili = {m["id"] for m in risposta.json().get("data", [])}
    except (ValueError, TypeError, KeyError, AttributeError):
        return {"disponibile": False, "nome": nome,
                "messaggio": "Il server del modello ha restituito un elenco di modelli non leggibile."}
    if nome not in disponibili:
        return {"disponibile": False, "nome": nome, "messaggio": (
            f"Il modello '{nome}' non risulta tra i modelli disponibili in LM Studio: "
            "caricarlo oppure correggere LLM_MODELLO.")}
    return {"disponibile": True, "nome": nome, "messaggio": None}


def controlla_catalogo(percorso=None) -> dict:
    """Numero di prodotti e copertura del minimo richiesto. Non crea il file se manca."""
    try:
        conn = db.apri_in_lettura(percorso)
    except db.CatalogoAssente:
        return {"completo": False, "prodotti": 0, "messaggio": (
            f"Catalogo assente: generarlo con '{COMANDO_CATALOGO}' (al primo avvio del container "
            "parte da solo).")}
    try:
        conteggi = db.conteggi(conn)
    except sqlite3.Error:
        return {"completo": False, "prodotti": 0,
                "messaggio": f"Catalogo illeggibile: rigenerarlo con '{COMANDO_CATALOGO}'."}
    finally:
        conn.close()
    if not catalogo_completo(conteggi):
        return {"completo": False, "prodotti": conteggi["totale"], "messaggio": (
            f"Catalogo incompleto: {conteggi['totale']} prodotti (minimo {MINIMO_TOTALE}, almeno "
            f"{MINIMO_PER_CATEGORIA} per categoria). Rilanciare '{COMANDO_CATALOGO}'.")}
    return {"completo": True, "prodotti": conteggi["totale"], "messaggio": None}


def componi_stato(strumenti: dict, modello: dict, catalogo: dict) -> dict:
    """Stato complessivo: `ok` solo se tutti i componenti sono disponibili."""
    tutto_ok = strumenti["disponibili"] and modello["disponibile"] and catalogo["completo"]
    return {"stato": "ok" if tutto_ok else "degradato",
            "strumenti": strumenti, "modello": modello, "catalogo": catalogo}
