"""Acquisizione una tantum del catalogo da Open Food Facts (design D3, D4, D5).

Uso (dalla cartella agente/):
    python -m catalogo.acquisizione             # crea il catalogo se manca o è incompleto
    python -m catalogo.acquisizione --aggiorna  # riscarica e aggiorna (senza duplicati)

Rispetta i limiti per IP di Open Food Facts (10 ricerche/min, 15 prodotti/min),
condivisi con tutta l'aula: le richieste sono distanziate e i 429/503 gestiti con attesa.
"""

import argparse
import datetime
import os
import sys
import time
from pathlib import Path

import httpx

from catalogo import db

URL_BASE = "https://world.openfoodfacts.org"

# intervallo minimo tra due richieste dello stesso tipo: 60 s / limite al minuto
INTERVALLO_SECONDI = {"ricerca": 60 / 10, "prodotto": 60 / 15}

# categoria del catalogo -> valore del filtro categories_tags_en di Open Food Facts
CATEGORIE_OFF = {
    "biscotti": "Biscuits",
    "cereali": "Breakfast cereals",
    "yogurt": "Yogurts",
    "bevande": "Beverages",
}

CAMPI_OFF = (
    "code,product_name,product_name_it,brands,nutriscore_grade,nutriments,"
    "allergens_tags,traces_tags,states_tags"
)
MINIMO_TOTALE = 50
MINIMO_PER_CATEGORIA = 10
PAGINE_MASSIME = 3
CODICI_EXTRA = Path(__file__).with_name("codici_extra.txt")


class ErroreAcquisizione(Exception):
    """Errore previsto: il messaggio è pensato per chi lancia lo script."""


class Limitatore:
    """Ricorda l'ultima richiesta per tipo e attende quanto serve prima della successiva."""

    def __init__(self, margine: float = 1.0, orologio=time.monotonic, dormi=time.sleep):
        self.margine = margine
        self.orologio = orologio
        self.dormi = dormi
        self.ultima: dict[str, float] = {}

    def attendi(self, tipo: str) -> None:
        minimo = INTERVALLO_SECONDI[tipo] + self.margine
        if tipo in self.ultima:
            trascorso = self.orologio() - self.ultima[tipo]
            if trascorso < minimo:
                self.dormi(minimo - trascorso)
        self.ultima[tipo] = self.orologio()


class ClientOFF:
    """Le sole due chiamate usate: ricerca per categoria e prodotto per codice."""

    def __init__(self, user_agent: str, limitatore: Limitatore, max_tentativi: int = 3,
                 http: httpx.Client | None = None):
        self.limitatore = limitatore
        self.max_tentativi = max_tentativi
        self.http = http or httpx.Client(base_url=URL_BASE, timeout=60)
        self.http.headers["User-Agent"] = user_agent

    def _get(self, tipo: str, percorso: str, parametri: dict) -> dict:
        for tentativo in range(1, self.max_tentativi + 1):
            self.limitatore.attendi(tipo)
            try:
                risposta = self.http.get(percorso, params=parametri)
                if risposta.status_code not in (429, 503) and risposta.status_code < 500:
                    risposta.raise_for_status()
                    return risposta.json()
                motivo = f"HTTP {risposta.status_code}"
            except (httpx.TransportError, ValueError) as errore:
                # rete assente o risposta non JSON (es. pagina HTML di servizio)
                motivo = type(errore).__name__
            except httpx.HTTPStatusError as errore:
                raise ErroreAcquisizione(
                    f"Open Food Facts ha risposto HTTP {errore.response.status_code} a {percorso}."
                ) from None
            print(f"  {motivo} su {percorso}: tentativo {tentativo}/{self.max_tentativi}",
                  file=sys.stderr)
            if tentativo < self.max_tentativi:
                attesa = INTERVALLO_SECONDI[tipo] * 2 ** tentativo  # 12 s, 24 s, ... per le ricerche
                print(f"  attendo {attesa:.0f} s prima di riprovare", file=sys.stderr)
                self.limitatore.dormi(attesa)
        raise ErroreAcquisizione(
            f"Open Food Facts non risponde ({motivo}) dopo {self.max_tentativi} tentativi. "
            "Il servizio potrebbe essere sovraccarico o il limite dell'IP superato: riprovare più tardi."
        )

    def cerca_categoria(self, categoria_off: str, pagina: int, per_pagina: int) -> list[dict]:
        dati = self._get("ricerca", "/api/v2/search", {
            "categories_tags_en": categoria_off,
            "countries_tags_en": "Italy",
            "fields": CAMPI_OFF,
            "sort_by": "unique_scans_n",
            "page": pagina,
            "page_size": per_pagina,
        })
        return dati.get("products", [])

    def prodotto(self, codice: str) -> dict | None:
        dati = self._get("prodotto", f"/api/v2/product/{codice}", {"fields": CAMPI_OFF})
        return dati.get("product") if dati.get("status") == 1 else None  # inesistente: status 0


def _numero(valore) -> float | None:
    try:
        return float(valore)
    except (TypeError, ValueError):
        return None


def converti(prodotto_off: dict, categoria: str, oggi: str) -> dict | None:
    """Campi Open Food Facts -> riga del catalogo. None se mancano codice o nome."""
    codice = str(prodotto_off.get("code") or "").strip()
    nome = (prodotto_off.get("product_name_it") or prodotto_off.get("product_name") or "").strip()
    if not codice.isdigit() or not nome:
        return None
    marche = [m.strip() for m in (prodotto_off.get("brands") or "").split(",") if m.strip()]
    nutriscore = (prodotto_off.get("nutriscore_grade") or "").lower()
    nutrienti = prodotto_off.get("nutriments") or {}
    return {
        "codice_a_barre": codice,
        "nome": nome,
        "marca": marche[0] if marche else None,
        "categoria": categoria,
        "nutriscore": nutriscore if nutriscore in ("a", "b", "c", "d", "e") else None,
        "energia_kcal": _numero(nutrienti.get("energy-kcal_100g")),
        "grassi": _numero(nutrienti.get("fat_100g")),
        "zuccheri": _numero(nutrienti.get("sugars_100g")),
        "sale": _numero(nutrienti.get("salt_100g")),
        "proteine": _numero(nutrienti.get("proteins_100g")),
        "allergens_tags": prodotto_off.get("allergens_tags") or [],
        "traces_tags": prodotto_off.get("traces_tags") or [],
        # una lista allergeni vuota è affidabile solo se gli ingredienti sono completati (D5)
        "allergeni_verificabili": "en:ingredients-completed" in (prodotto_off.get("states_tags") or []),
        "scaricato_il": oggi,
    }


def catalogo_completo(conteggi: dict) -> bool:
    return conteggi["totale"] >= MINIMO_TOTALE and all(
        n >= MINIMO_PER_CATEGORIA for n in conteggi["per_categoria"].values()
    )


def leggi_codici_extra(percorso: Path) -> list[tuple[str, str]]:
    """Righe 'codice categoria'; righe vuote e commenti (#) ignorati."""
    if not percorso.is_file():
        return []
    coppie = []
    for riga in percorso.read_text(encoding="utf-8").splitlines():
        riga = riga.split("#", 1)[0].strip()
        if riga:
            codice, categoria = riga.split()
            if categoria not in db.CATEGORIE:
                raise ErroreAcquisizione(f"Categoria '{categoria}' non valida in {percorso.name}.")
            coppie.append((codice, categoria))
    return coppie


def acquisisci(conn, client: ClientOFF, per_categoria: int, codici_extra: list[tuple[str, str]],
               oggi: str, aggiorna: bool = False) -> None:
    visti: set[str] = set()
    gia_presenti = db.conteggi(conn)["per_categoria"]
    for categoria, categoria_off in CATEGORIE_OFF.items():
        if not aggiorna and gia_presenti[categoria] >= per_categoria:
            # ripresa dopo un'interruzione: non si sprecano richieste per categorie già pronte
            print(f"  {categoria}: già {gia_presenti[categoria]} prodotti, saltata", file=sys.stderr)
            continue
        salvati = 0
        for pagina in range(1, PAGINE_MASSIME + 1):
            prodotti = client.cerca_categoria(categoria_off, pagina, per_categoria * 2)
            for prodotto_off in prodotti:
                riga = converti(prodotto_off, categoria, oggi)
                if riga is None or riga["codice_a_barre"] in visti:
                    continue
                db.upsert(conn, riga)
                visti.add(riga["codice_a_barre"])
                salvati += 1
                if salvati >= per_categoria:
                    break
            if salvati >= per_categoria or not prodotti:
                break
        print(f"  {categoria}: {salvati} prodotti salvati", file=sys.stderr)
    scarica_codici(conn, client, codici_extra, oggi)


def scarica_codici(conn, client: ClientOFF, codici: list[tuple[str, str]], oggi: str) -> None:
    """Scarica i prodotti indicati per codice (una richiesta "prodotto" ciascuno)."""
    for codice, categoria in codici:
        prodotto_off = client.prodotto(codice)
        riga = converti(prodotto_off, categoria, oggi) if prodotto_off else None
        if riga is None:
            print(f"  codice extra {codice}: non trovato o senza nome", file=sys.stderr)
            continue
        db.upsert(conn, riga)
        print(f"  codice extra {codice}: salvato ({riga['nome']})", file=sys.stderr)


def codici_mancanti(conn, codici_extra: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """I codici extra non ancora presenti nel catalogo."""
    return [(codice, categoria) for codice, categoria in codici_extra
            if db.per_codice(conn, codice) is None]


def stampa_riepilogo(conteggi: dict) -> None:
    print(f"Catalogo: {conteggi['totale']} prodotti")
    for categoria, n in conteggi["per_categoria"].items():
        print(f"  {categoria}: {n}")
    print(f"Con allergeni: {conteggi['con_allergeni']}")
    print(f"Con tracce: {conteggi['con_tracce']}")
    print(f"Con dati allergeni non verificabili: {conteggi['non_verificabili']}")


def main(argv: list[str] | None = None, http: httpx.Client | None = None,
         orologio=time.monotonic, dormi=time.sleep) -> int:
    argomenti = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argomenti.add_argument("--aggiorna", action="store_true",
                           help="riscarica i prodotti anche se il catalogo è già completo")
    opzioni = argomenti.parse_args(argv)

    user_agent = os.environ.get("OFF_USER_AGENT", "").strip()
    if not user_agent:
        print("Variabile OFF_USER_AGENT non impostata (es. 'NomeApp/0.1 (contatto)'): "
              "nessuna richiesta inviata.", file=sys.stderr)
        return 2

    conn = db.connetti(db.percorso_predefinito())
    try:
        codici_extra = leggi_codici_extra(CODICI_EXTRA)
    except ErroreAcquisizione as errore:
        print(f"Acquisizione non avviata: {errore}", file=sys.stderr)
        return 1
    client = ClientOFF(
        user_agent,
        Limitatore(float(os.environ.get("OFF_MARGINE_SECONDI", "1")), orologio, dormi),
        int(os.environ.get("OFF_MAX_TENTATIVI", "3")),
        http,
    )
    if not opzioni.aggiorna and catalogo_completo(db.conteggi(conn)):
        mancanti = codici_mancanti(conn, codici_extra)
        if not mancanti:
            print("Il catalogo è già presente e completo: nessuna richiesta a Open Food Facts. "
                  "Usare --aggiorna per riscaricarlo.")
        else:
            # solo i codici extra nuovi: nessuna ricerca, il resto del catalogo non cambia
            print(f"Catalogo completo: scarico solo i codici extra mancanti ({len(mancanti)}).")
            try:
                scarica_codici(conn, client, mancanti, datetime.date.today().isoformat())
            except ErroreAcquisizione as errore:
                print(f"Acquisizione interrotta: {errore}", file=sys.stderr)
                return 1
        stampa_riepilogo(db.conteggi(conn))
        return 0

    try:
        acquisisci(
            conn, client,
            int(os.environ.get("CATALOGO_PRODOTTI_PER_CATEGORIA", "15")),
            codici_extra,
            datetime.date.today().isoformat(),
            opzioni.aggiorna,
        )
    except ErroreAcquisizione as errore:
        print(f"Acquisizione interrotta: {errore}", file=sys.stderr)
        print("I prodotti già salvati restano nel catalogo; rilanciare lo script più tardi.",
              file=sys.stderr)
        return 1

    conteggi = db.conteggi(conn)
    stampa_riepilogo(conteggi)
    if not catalogo_completo(conteggi):
        print(f"Attenzione: il catalogo non raggiunge il minimo ({MINIMO_TOTALE} prodotti, "
              f"{MINIMO_PER_CATEGORIA} per categoria).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # accenti leggibili anche nel terminale di Windows
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
