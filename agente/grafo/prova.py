"""Prova manuale dell'agente con il modello reale (LM Studio) e i server MCP configurati.

Uso, dalla cartella agente/ con LLM_MODELLO impostata:
    python -m grafo.prova "Che Nutri-Score ha l'Oreo Original?"
    python -m grafo.prova "Sono allergico alla frutta a guscio." "Posso mangiare i Baiocchi?"
    python -m grafo.prova "Mi prepari un piano alimentare? Ho 30 anni, ..." --pdf piano.pdf

Più argomenti = più turni della stessa conversazione: dopo ogni turno la risposta
dell'agente entra nella cronologia, come farà il backend. I log vanno su stderr.
Con --pdf il PDF allegato al piano (D27) si salva nel file indicato; se più turni
contengono un piano, resta l'ultimo.
"""

import argparse
import asyncio
import base64
import json
import logging
import sys
from pathlib import Path

from grafo.turno import esegui_turno


def stampa_risultato(risultato: dict) -> None:
    if risultato["errore"]:
        print(f"ERRORE [{risultato['errore']['codice']}]: {risultato['errore']['messaggio']}")
        return
    print(risultato["risposta"])
    if risultato["fonti"]:
        print("\nFonti:")
        for fonte in risultato["fonti"]:
            direttiva = " · ".join(str(v) for v in (fonte.get("direttiva"), fonte.get("titolo_direttiva"))
                                   if v not in (None, ""))
            direttiva = f"Direttiva {direttiva}, " if direttiva else ""
            print(f"  [{fonte['id']}] {fonte.get('documento') or ''} {direttiva}{fonte.get('sezione') or ''}"
                  f" p.{fonte.get('pagina')}")
    if risultato["strumenti"]:
        print("\nStrumenti usati:")
        for s in risultato["strumenti"]:
            print(f"  {s['nome']}({json.dumps(s['argomenti'], ensure_ascii=False)}) "
                  f"-> {s['esito']} in {s['durata_ms']} ms")


def salva_allegato(risultato: dict, percorso: Path) -> str | None:
    """Scrive il PDF del piano, se il turno ne ha uno; restituisce il messaggio da stampare."""
    allegato = risultato.get("allegato")
    if not allegato:
        return None
    contenuto = base64.b64decode(allegato["contenuto_base64"])
    percorso.write_bytes(contenuto)
    return f"PDF salvato in {percorso} ({len(contenuto)} byte)"


async def conversazione(domande: list[str], pdf: Path | None = None) -> int:
    cronologia: list[dict] = []
    esito = 0
    for numero, domanda in enumerate(domande, 1):
        print(f"\n=== Turno {numero} — utente: {domanda}\n", flush=True)
        cronologia.append({"ruolo": "utente", "contenuto": domanda})
        risultato = await esegui_turno(cronologia)
        stampa_risultato(risultato)
        if pdf and (messaggio := salva_allegato(risultato, pdf)):
            print(f"\n{messaggio}")
        if risultato["errore"]:
            esito = 1
            break
        cronologia.append({"ruolo": "assistente", "contenuto": risultato["risposta"]})
    return esito


def main() -> int:
    parser = argparse.ArgumentParser(description="Prova manuale dell'agente con LM Studio.")
    parser.add_argument("domande", nargs="+", help="una o più domande, una per turno")
    parser.add_argument("-q", "--silenzioso", action="store_true", help="senza log su stderr")
    parser.add_argument("--pdf", type=Path, help="file in cui salvare il PDF del piano alimentare")
    opzioni = parser.parse_args()
    if not opzioni.silenzioso:
        logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
        for rumoroso in ("httpx", "mcp", "openai"):
            logging.getLogger(rumoroso).setLevel(logging.WARNING)
    return asyncio.run(conversazione(opzioni.domande, opzioni.pdf))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
