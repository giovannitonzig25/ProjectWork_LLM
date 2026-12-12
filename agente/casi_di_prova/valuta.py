"""Caricamento dei casi, esito calcolato dal codice e tabella Markdown (spec casi-di-prova).

Funzioni pure: nessun modello, nessun server. Il comando che le usa è casi_di_prova.esegui.
"""

import json
from pathlib import Path

# le 7 righe della tabella della Spec §6.2
TIPOLOGIE = {
    "documenti": "Quesito sui documenti",
    "dati": "Quesito sui dati",
    "combinato": "Quesito combinato",
    "senza_evidenze": "Quesito senza evidenze nei documenti",
    "errore_vuoto": "Errore o risultato vuoto di uno strumento",
    "ambigua": "Richiesta ambigua",
    "fuori_ambito": "Richiesta fuori ambito",
}
ATTESE_NOTE = {"router", "strumenti_chiamati", "strumenti_non_chiamati", "nessuno_strumento",
               "max_chiamate", "argomenti", "errore", "testo_contiene", "testo_non_contiene",
               "allegato"}
LUNGHEZZA_RISPOSTA = 300

SUPERATO, NON_SUPERATO, NON_ESEGUITO = "superato", "non superato", "non eseguito"


class CasoNonValido(Exception):
    """Un caso del file ha un campo errato: il messaggio nomina il caso e il campo."""


def carica_casi(percorso: Path | str) -> list[dict]:
    """Legge il file dei casi e lo valida prima di qualsiasi chiamata al modello."""
    try:
        dati = json.loads(Path(percorso).read_text(encoding="utf-8"))
    except (OSError, ValueError) as errore:
        raise CasoNonValido(f"file dei casi illeggibile ({percorso}): {errore}") from None
    casi = dati.get("casi") if isinstance(dati, dict) else None
    if not isinstance(casi, list) or not casi:
        raise CasoNonValido(f"nessun caso nel file {percorso} (serve una lista 'casi')")
    visti = set()
    for posizione, caso in enumerate(casi, 1):
        ident = caso.get("id") if isinstance(caso, dict) else None
        if not ident or not isinstance(ident, str):
            raise CasoNonValido(f"caso n. {posizione}: campo 'id' mancante")
        if ident in visti:
            raise CasoNonValido(f"caso '{ident}': campo 'id' ripetuto")
        visti.add(ident)
        if caso.get("tipologia") not in TIPOLOGIE:
            raise CasoNonValido(f"caso '{ident}': campo 'tipologia' non valido "
                                f"(valori ammessi: {', '.join(TIPOLOGIE)})")
        messaggi = caso.get("messaggi")
        if (not isinstance(messaggi, list) or not messaggi
                or not all(isinstance(m, str) and m.strip() for m in messaggi)):
            raise CasoNonValido(f"caso '{ident}': campo 'messaggi' vuoto o non valido")
        attese = caso.setdefault("attese", {})
        sconosciute = set(attese) - ATTESE_NOTE
        if sconosciute:
            raise CasoNonValido(f"caso '{ident}': campo 'attese' con chiavi sconosciute "
                                f"{sorted(sconosciute)}")
        massimi = attese.get("max_chiamate", {})
        if not isinstance(massimi, dict) or not all(
                isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in massimi.values()):
            raise CasoNonValido(f"caso '{ident}': attesa 'max_chiamate' non valida "
                                "(serve un oggetto {strumento: numero intero >= 0})")
        if "allegato" in attese and not isinstance(attese["allegato"], bool):
            raise CasoNonValido(f"caso '{ident}': attesa 'allegato' non valida (true o false)")
        caso.setdefault("richiede", [])
        caso.setdefault("titolo", ident)
    return casi


def _uguale(atteso, ottenuto) -> bool:
    """Confronto degli argomenti: i testi senza distinguere maiuscole e minuscole."""
    if isinstance(atteso, str) and isinstance(ottenuto, str):
        return atteso.strip().lower() == ottenuto.strip().lower()
    if isinstance(atteso, list) and isinstance(ottenuto, list):
        return len(atteso) == len(ottenuto) and all(map(_uguale, atteso, ottenuto))
    return atteso == ottenuto


def valuta(caso: dict, risultato: dict, categoria_router: str | None,
           valori_sconosciuti: list[str] | None = None) -> tuple[str, list[str]]:
    """Esito e controlli falliti. Si controlla ciò che il caso dichiara nelle attese, più il
    controllo dei valori numerici, sempre attivo (Spec §4.5, D23)."""
    attese = caso["attese"]
    falliti = []
    if valori_sconosciuti:
        falliti.append(f"valori non verificati: {', '.join(valori_sconosciuti)}")
    chiamate = risultato.get("strumenti") or []
    nomi = [s["nome"] for s in chiamate]

    errore = (risultato.get("errore") or {}).get("codice")
    if errore != attese.get("errore"):
        falliti.append(f"errore: atteso {attese.get('errore')}, ottenuto {errore}")
    if "router" in attese and categoria_router != attese["router"]:
        falliti.append(f"router: atteso {attese['router']}, ottenuto {categoria_router}")
    for nome in attese.get("strumenti_chiamati", []):
        if nome not in nomi:
            falliti.append(f"strumento non chiamato: {nome}")
    for nome in attese.get("strumenti_non_chiamati", []):
        if nome in nomi:
            falliti.append(f"strumento chiamato ma non atteso: {nome}")
    for nome, massimo in attese.get("max_chiamate", {}).items():
        if nomi.count(nome) > massimo:
            falliti.append(f"troppe chiamate a {nome}: al massimo {massimo}, "
                           f"ottenute {nomi.count(nome)}")
    if attese.get("nessuno_strumento") and nomi:
        falliti.append(f"attesi zero strumenti, chiamati: {', '.join(nomi)}")
    for nome, argomenti in attese.get("argomenti", {}).items():
        ok = any(s["nome"] == nome and all(_uguale(v, (s.get("argomenti") or {}).get(k))
                                           for k, v in argomenti.items())
                 for s in chiamate)
        if not ok:
            falliti.append(f"argomenti di {nome}: nessuna chiamata con "
                           f"{json.dumps(argomenti, ensure_ascii=False)}")
    # testo della risposta finale (es. parti scritte dal codice nel piano settimanale, D26)
    risposta = risultato.get("risposta") or ""
    for testo in attese.get("testo_contiene", []):
        if testo not in risposta:
            falliti.append(f"risposta senza il testo atteso: {testo}")
    for testo in attese.get("testo_non_contiene", []):
        if testo.lower() in risposta.lower():
            falliti.append(f"risposta con un testo vietato: {testo}")
    # PDF del piano (D27): solo nelle risposte con un piano alimentare
    if "allegato" in attese and bool(risultato.get("allegato")) != attese["allegato"]:
        falliti.append(f"allegato: atteso {'presente' if attese['allegato'] else 'assente'}, "
                       f"ottenuto {'presente' if risultato.get('allegato') else 'assente'}")
    return (SUPERATO if not falliti else NON_SUPERATO), falliti


def _cella(testo: str, massimo: int | None = None) -> str:
    """Testo sicuro per una cella Markdown: niente a capo né '|' che rompano la tabella."""
    testo = " ".join(str(testo).split()).replace("|", "\\|")
    if massimo and len(testo) > massimo:
        testo = testo[:massimo].rstrip() + "…"
    return testo


def _strumenti(chiamate: list[dict]) -> str:
    return "<br>".join(f"`{s['nome']}({json.dumps(s.get('argomenti'), ensure_ascii=False)})` → "
                       f"{s.get('esito')}" for s in chiamate) or "—"


def tabella_markdown(righe: list[dict], intestazione: dict) -> str:
    """Tabella dei risultati con intestazione (modello, data, configurazione) e riepilogo."""
    conteggio = {e: sum(r["esito"] == e for r in righe) for e in (SUPERATO, NON_SUPERATO, NON_ESEGUITO)}
    testa = [
        f"# Casi di prova — {intestazione['data']}",
        "",
        f"- Modello: `{intestazione['modello']}`",
        *(f"- {chiave}: `{valore}`" for chiave, valore in intestazione.get("configurazione", {}).items()),
        f"- Esiti: **{conteggio[SUPERATO]} superati**, {conteggio[NON_SUPERATO]} non superati, "
        f"{conteggio[NON_ESEGUITO]} non eseguiti (su {len(righe)} casi)",
        "",
        "| # | Tipologia | Richiesta | Strumenti invocati | Risposta | Esito | Controlli falliti | Durata | Note |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    corpo = []
    for numero, r in enumerate(righe, 1):
        risposta = r.get("risposta") or ""
        if r.get("errore"):
            risposta = f"[errore {r['errore']['codice']}] {r['errore']['messaggio']}"
        durata = f"{r['durata_s']:.0f} s" if r.get("durata_s") is not None else "—"
        corpo.append("| " + " | ".join([
            str(numero),
            _cella(TIPOLOGIE[r["tipologia"]]),
            _cella(" ⏎ ".join(r["messaggi"])),
            _strumenti(r.get("strumenti") or []),
            _cella(risposta, LUNGHEZZA_RISPOSTA) or "—",
            f"**{r['esito']}**",
            _cella("; ".join(r.get("controlli_falliti") or [])) or "—",
            durata,
            "",
        ]) + " |")
    return "\n".join(testa + corpo) + "\n"
