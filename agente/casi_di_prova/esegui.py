"""Esegue i casi di prova con l'agente reale e scrive la tabella dei risultati (Spec §6.2).

Uso, dalla cartella agente/ con LM Studio avviato e LLM_MODELLO impostata:
    python -m casi_di_prova.esegui                      # tutti i casi
    python -m casi_di_prova.esegui --solo dati_nutriscore_codice,ambigua_yogurt
    python -m casi_di_prova.esegui --casi altri_casi.json

Scrive in casi_di_prova/risultati/ una tabella Markdown (per il rapporto di valutazione) e un
file JSONL con le risposte complete; il PDF dei casi con un piano alimentare si salva accanto,
come <data>_<modello>_<caso>.pdf (nel JSONL solo nome e dimensione). Codice d'uscita: 0 se
nessun caso è "non superato".
"""

import argparse
import asyncio
import base64
import datetime
import json
import logging
import re
import sys
import time
from pathlib import Path

from casi_di_prova.valuta import (NON_ESEGUITO, NON_SUPERATO, CasoNonValido, carica_casi,
                                  tabella_markdown, valuta)
from grafo import configurazione
from grafo.strumenti_mcp import StrumentiNonDisponibili, strumenti_mcp
from grafo.turno import esegui_turno

CARTELLA = Path(__file__).resolve().parent
RIGA_ROUTER = re.compile(r"^router categoria=(\w+)")  # formato del log in grafo/grafo.py
RIGA_VALORI = re.compile(r"^valori verificati=\d+ sconosciuti=(\[.*\])$")  # idem (D23)


class Raccoglitore(logging.Handler):
    """Tiene i messaggi del logger 'agente' di un turno, per leggere la categoria del router
    e i valori non verificati."""

    def __init__(self):
        super().__init__(level=logging.INFO)
        self.righe: list[str] = []

    def emit(self, record):
        self.righe.append(record.getMessage())

    def categoria_router(self) -> str | None:
        trovate = [m.group(1) for r in self.righe if (m := RIGA_ROUTER.match(r))]
        return trovate[-1] if trovate else None

    def valori_sconosciuti(self) -> list[str]:
        """Valori non verificati dell'ultimo controllo; vuoto se il controllo non c'è stato."""
        trovate = [m.group(1) for r in self.righe if (m := RIGA_VALORI.match(r))]
        return json.loads(trovate[-1]) if trovate else []


async def esegui_caso(caso: dict, strumenti: list, esegui, raccoglitore: Raccoglitore) -> dict:
    """Un caso: eventualmente più turni come una conversazione; esito sull'ultimo turno."""
    riga = {"id": caso["id"], "tipologia": caso["tipologia"], "titolo": caso["titolo"],
            "messaggi": caso["messaggi"], "strumenti": [], "risposta": "", "errore": None,
            "router": None, "durata_s": None, "valori_sconosciuti": [], "allegato": None}
    disponibili = {s.name for s in strumenti}
    mancanti = [n for n in caso["richiede"] if n not in disponibili]
    if mancanti:  # nessuna chiamata al modello
        riga.update(esito=NON_ESEGUITO,
                    controlli_falliti=[f"strumento {n} non disponibile" for n in mancanti])
        return riga

    cronologia: list[dict] = []
    inizio = time.perf_counter()
    for messaggio in caso["messaggi"]:
        cronologia.append({"ruolo": "utente", "contenuto": messaggio})
        raccoglitore.righe.clear()
        risultato = await esegui(cronologia, strumenti=strumenti)
        if risultato["errore"]:
            break  # un turno fallito: i successivi non avrebbero senso
        cronologia.append({"ruolo": "assistente", "contenuto": risultato["risposta"]})
    riga["durata_s"] = round(time.perf_counter() - inizio, 1)
    riga["router"] = raccoglitore.categoria_router()
    riga["valori_sconosciuti"] = raccoglitore.valori_sconosciuti()
    riga.update(strumenti=risultato["strumenti"], risposta=risultato["risposta"],
                errore=risultato["errore"], fonti=risultato.get("fonti", []))
    if allegato := risultato.get("allegato"):  # il contenuto resta fuori dal JSONL (design 9)
        riga["pdf"] = base64.b64decode(allegato["contenuto_base64"])
        riga["allegato"] = {"nome": allegato["nome"], "dimensione": len(riga["pdf"])}
    riga["esito"], riga["controlli_falliti"] = valuta(caso, risultato, riga["router"],
                                                      riga["valori_sconosciuti"])
    return riga


async def esegui_casi(casi: list[dict], strumenti: list, esegui=esegui_turno) -> list[dict]:
    raccoglitore = Raccoglitore()
    logger = logging.getLogger("agente")
    logger.addHandler(raccoglitore)
    livello = logger.level
    logger.setLevel(logging.INFO)
    righe = []
    try:
        for numero, caso in enumerate(casi, 1):
            riga = await esegui_caso(caso, strumenti, esegui, raccoglitore)
            righe.append(riga)
            durata = f"{riga['durata_s']:.0f} s" if riga["durata_s"] is not None else "-"
            print(f"[{numero}/{len(casi)}] {caso['id']}: {riga['esito']} ({durata})"
                  + (f" — {'; '.join(riga['controlli_falliti'])}" if riga["controlli_falliti"] else ""),
                  flush=True)
    finally:
        logger.removeHandler(raccoglitore)
        logger.setLevel(livello)
    return righe


def nome_file(modello: str, adesso: datetime.datetime) -> str:
    return f"{adesso:%Y-%m-%d_%H%M}_{re.sub(r'[^A-Za-z0-9._-]+', '-', modello).strip('-')}"


def scrivi_risultati(righe: list[dict], intestazione: dict, cartella: Path, base: str) -> tuple[Path, Path]:
    cartella.mkdir(parents=True, exist_ok=True)
    md, jsonl = cartella / f"{base}.md", cartella / f"{base}.jsonl"
    md.write_text(tabella_markdown(righe, intestazione), encoding="utf-8")
    with jsonl.open("w", encoding="utf-8") as uscita:
        for riga in righe:
            riga = dict(riga)
            if (pdf := riga.pop("pdf", None)) is not None:
                file_pdf = cartella / f"{base}_{riga['id']}.pdf"
                file_pdf.write_bytes(pdf)
                riga["allegato"] = {**riga["allegato"], "file": file_pdf.name}
            uscita.write(json.dumps(riga, ensure_ascii=False) + "\n")
    return md, jsonl


async def principale(opzioni) -> int:
    try:
        casi = carica_casi(opzioni.casi)
    except CasoNonValido as errore:
        print(f"Casi non validi: {errore}", file=sys.stderr)
        return 2
    if opzioni.solo:
        richiesti = [s.strip() for s in opzioni.solo.split(",") if s.strip()]
        sconosciuti = set(richiesti) - {c["id"] for c in casi}
        if sconosciuti:
            print(f"Casi inesistenti in --solo: {', '.join(sorted(sconosciuti))}", file=sys.stderr)
            return 2
        casi = [c for c in casi if c["id"] in richiesti]
    try:
        config = configurazione.carica()
    except configurazione.ConfigurazioneMancante as errore:
        print(str(errore), file=sys.stderr)
        return 2

    adesso = datetime.datetime.now()
    try:
        async with strumenti_mcp(config) as strumenti:  # sessioni aperte una volta per tutti i casi
            righe = await esegui_casi(casi, strumenti)
            disponibili = ", ".join(s.name for s in strumenti)
    except StrumentiNonDisponibili as errore:
        print(f"Strumenti non disponibili: {errore}", file=sys.stderr)
        return 1
    intestazione = {
        "data": f"{adesso:%d/%m/%Y %H:%M}",
        "modello": config.llm_modello,
        "configurazione": {
            "LLM_REASONING": config.llm_reasoning or "(vuoto: ragionamento attivo)",
            "MAX_PASSI": config.max_passi,
            "TURNO_TIMEOUT": f"{config.turno_timeout:.0f} s",
            "strumenti disponibili": disponibili,
        },
    }
    md, jsonl = scrivi_risultati(righe, intestazione, Path(opzioni.uscita),
                                 nome_file(config.llm_modello, adesso))
    print(f"\nTabella: {md}\nRisposte complete: {jsonl}")
    return 1 if any(r["esito"] == NON_SUPERATO for r in righe) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Esegue i casi di prova (Spec §6.2) con l'agente reale.")
    parser.add_argument("--casi", default=str(CARTELLA / "casi.json"), help="file dei casi (JSON)")
    parser.add_argument("--solo", help="id dei casi da eseguire, separati da virgole")
    parser.add_argument("--uscita", default=str(CARTELLA / "risultati"), help="cartella dei risultati")
    opzioni = parser.parse_args(argv)
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    return asyncio.run(principale(opzioni))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
