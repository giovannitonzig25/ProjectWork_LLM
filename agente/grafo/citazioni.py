"""Controllo deterministico delle citazioni a fine turno (Lez. 8 p.3, p.19, p.24).

L'host osserva e registra: il testo del modello non viene modificato; se ci sono
citazioni sconosciute si aggiunge solo una nota in fondo (decisione D14).
"""

import re

# [12.3] oppure [12.3, 12.4]; esclude i collegamenti Markdown [testo](url)
CITAZIONE = re.compile(r"\[([^\[\]\s,]+(?:\s*,\s*[^\[\]\s,]+)*)\](?!\()")


def estrai(testo: str) -> list[str]:
    """Id citati, nell'ordine della prima comparsa e senza duplicati."""
    ids: list[str] = []
    for gruppo in CITAZIONE.findall(testo):
        for id_ in gruppo.split(","):
            id_ = id_.strip()
            if id_ not in ids:
                ids.append(id_)
    return ids


def verifica(citati: list[str], passaggi: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Divide gli id citati in (verificati, sconosciuti) rispetto ai passaggi del turno."""
    verificati = [i for i in citati if i in passaggi]
    sconosciuti = [i for i in citati if i not in passaggi]
    return verificati, sconosciuti


def nota(sconosciuti: list[str]) -> str:
    """Testo da aggiungere in fondo alla risposta; vuoto se non ci sono sconosciute."""
    if not sconosciuti:
        return ""
    elenco = ", ".join(f"[{i}]" for i in sconosciuti)
    soggetto = "La fonte" if len(sconosciuti) == 1 else "Le fonti"
    verbo = "non risulta" if len(sconosciuti) == 1 else "non risultano"
    return (
        f"\n\n> ⚠ {soggetto} {elenco} {verbo} dai risultati della ricerca: "
        "verificare prima di usare queste informazioni."
    )


def fonti(verificati: list[str], passaggi: dict[str, dict]) -> list[dict]:
    """Fonti mostrabili sotto la risposta: solo passaggi citati e verificati."""
    return [
        {
            "id": i,
            "documento": passaggi[i].get("documento"),
            "direttiva": passaggi[i].get("direttiva"),
            "titolo_direttiva": passaggi[i].get("titolo_direttiva"),
            "sezione": passaggi[i].get("sezione"),
            "pagina": passaggi[i].get("pagina"),
        }
        for i in verificati
    ]


def controlla(risposta: str, passaggi: dict[str, dict]) -> dict:
    """Esegue l'intero controllo e restituisce risposta finale, fonti ed esito per il log."""
    verificati, sconosciuti = verifica(estrai(risposta), passaggi)
    return {
        "risposta": risposta + nota(sconosciuti),
        "fonti": fonti(verificati, passaggi),
        "verificate": verificati,
        "sconosciute": sconosciuti,
    }
