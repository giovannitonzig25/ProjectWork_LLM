"""Comportamento dell'archivio (design D8), verificato su due implementazioni:

- `finto`: tests.finti.ArchivioFinto, sempre eseguito;
- `postgres`: db.Archivio su un PostgreSQL reale, saltato se manca TEST_DATABASE_URL.

Gli stessi test sulle due implementazioni garantiscono che il finto usato dai test dell'API
si comporti come il vero archivio.

ATTENZIONE: ogni test su PostgreSQL cancella le tabelle, quindi TEST_DATABASE_URL deve
puntare a un database usa e getta, per esempio:

    docker run -d --name chat-postgres-prova -e POSTGRES_USER=chat -e POSTGRES_PASSWORD=chat \
        -e POSTGRES_DB=chat -p 5433:5432 postgres:17
    TEST_DATABASE_URL=postgresql://chat:chat@localhost:5433/chat python -m pytest tests/test_db.py
"""

import os

import psycopg
import pytest

from db import TITOLO_INIZIALE, Archivio, DatabaseNonRaggiungibile, titolo_da
from tests.finti import ArchivioFinto

URL = os.environ.get("TEST_DATABASE_URL")
richiede_postgres = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL non impostata")

FONTI = [{"id": "lg-3-2", "documento": "Linee guida CREA 2018", "direttiva": "3",
          "sezione": "Frutta e verdura", "pagina": 42}]
STRUMENTI = [{"nome": "cerca_prodotto", "argomenti": {"nome": "Baiocchi", "categoria": None},
              "esito": "ok", "durata_ms": 17}]
ALLEGATO = {"nome": "piano-alimentare.pdf", "tipo": "application/pdf", "contenuto_base64": "JVBERi0xLjQK"}


@pytest.fixture(params=["finto", pytest.param("postgres", marks=richiede_postgres)])
def archivio(request):
    if request.param == "finto":
        archivio = ArchivioFinto()
    else:
        with psycopg.connect(URL) as conn:
            conn.execute("DROP TABLE IF EXISTS messaggi, conversazioni")
        archivio = Archivio(URL)
    archivio.crea_schema()
    return archivio


def conta_messaggi(archivio) -> int:
    if isinstance(archivio, ArchivioFinto):
        return len(archivio.messaggi)
    with psycopg.connect(URL) as conn:
        return conn.execute("SELECT count(*) FROM messaggi").fetchone()[0]


def test_schema_due_volte_non_perde_dati(archivio):
    c = archivio.crea_conversazione()
    archivio.aggiungi_domanda(c["id"], "Ciao")
    archivio.crea_schema()
    assert len(archivio.leggi_conversazione(c["id"])["messaggi"]) == 1


def test_crea_conversazione_vuota(archivio):
    c = archivio.crea_conversazione()
    assert c["titolo"] == TITOLO_INIZIALE
    assert c["creata_il"] == c["aggiornata_il"]
    assert archivio.leggi_conversazione(c["id"])["messaggi"] == []


def test_elenco_vuoto(archivio):
    assert archivio.elenca_conversazioni() == []


def test_elenco_dalla_piu_recente(archivio):
    a = archivio.crea_conversazione()
    b = archivio.crea_conversazione()
    assert [c["id"] for c in archivio.elenca_conversazioni()] == [b["id"], a["id"]]
    archivio.aggiungi_domanda(a["id"], "Domanda in A")
    elenco = archivio.elenca_conversazioni()
    assert [c["id"] for c in elenco] == [a["id"], b["id"]]
    assert set(elenco[0]) == {"id", "titolo", "aggiornata_il"}


def test_leggi_conversazione_inesistente(archivio):
    assert archivio.leggi_conversazione(999999) is None


def test_messaggi_in_ordine_con_fonti_e_strumenti(archivio):
    c = archivio.crea_conversazione()
    domanda = archivio.aggiungi_domanda(c["id"], "Che Nutri-Score hanno i Baiocchi?")
    risposta = archivio.aggiungi_risposta(c["id"], "assistente", "Hanno Nutri-Score **D**.",
                                          fonti=FONTI, strumenti=STRUMENTI)
    assert domanda["ruolo"] == "utente" and domanda["fonti"] == [] and domanda["codice_errore"] is None
    assert risposta["fonti"] == FONTI and risposta["strumenti"] == STRUMENTI
    messaggi = archivio.leggi_conversazione(c["id"])["messaggi"]
    assert [m["ruolo"] for m in messaggi] == ["utente", "assistente"]
    assert messaggi[1]["fonti"] == FONTI and messaggi[1]["strumenti"] == STRUMENTI
    assert set(messaggi[0]) == {"id", "ruolo", "contenuto", "fonti", "strumenti", "allegato",
                                "codice_errore", "creato_il"}
    assert messaggi[0]["allegato"] is None and messaggi[1]["allegato"] is None


def test_allegato_salvato_e_riletto(archivio):
    c = archivio.crea_conversazione()
    archivio.aggiungi_domanda(c["id"], "Mi prepari un piano alimentare?")
    risposta = archivio.aggiungi_risposta(c["id"], "assistente", "# Piano", allegato=ALLEGATO)
    assert risposta["allegato"] == ALLEGATO
    assert archivio.leggi_conversazione(c["id"])["messaggi"][1]["allegato"] == ALLEGATO


@richiede_postgres
def test_colonna_allegato_aggiunta_a_un_database_esistente():
    """Volume creato prima della colonna: crea_schema la aggiunge, i vecchi messaggi restano."""
    with psycopg.connect(URL) as conn:
        conn.execute("DROP TABLE IF EXISTS messaggi, conversazioni")
        conn.execute(SCHEMA_SENZA_ALLEGATO)
        conn.execute("INSERT INTO conversazioni (titolo) VALUES ('Vecchia')")
        conn.execute("INSERT INTO messaggi (conversazione_id, ruolo, contenuto) VALUES (1, 'utente', 'Ciao')")
    archivio = Archivio(URL)
    archivio.crea_schema()
    vecchia = archivio.leggi_conversazione(1)
    assert vecchia["titolo"] == "Vecchia"
    assert [(m["contenuto"], m["allegato"]) for m in vecchia["messaggi"]] == [("Ciao", None)]
    assert archivio.aggiungi_risposta(1, "assistente", "Ecco", allegato=ALLEGATO)["allegato"] == ALLEGATO


# schema del change backend-chat, prima della colonna allegato (change allegato-e-fonti)
SCHEMA_SENZA_ALLEGATO = """
CREATE TABLE conversazioni (
    id serial PRIMARY KEY, titolo text NOT NULL DEFAULT 'Nuova conversazione',
    creata_il timestamptz NOT NULL DEFAULT now(), aggiornata_il timestamptz NOT NULL DEFAULT now());
CREATE TABLE messaggi (
    id serial PRIMARY KEY,
    conversazione_id integer NOT NULL REFERENCES conversazioni(id) ON DELETE CASCADE,
    ruolo text NOT NULL CHECK (ruolo IN ('utente', 'assistente', 'errore')), contenuto text NOT NULL,
    fonti jsonb NOT NULL DEFAULT '[]', strumenti jsonb NOT NULL DEFAULT '[]', codice_errore text,
    creato_il timestamptz NOT NULL DEFAULT now());
"""


def test_messaggio_di_errore(archivio):
    c = archivio.crea_conversazione()
    archivio.aggiungi_domanda(c["id"], "Ciao")
    errore = archivio.aggiungi_risposta(c["id"], "errore", "Il modello non è raggiungibile.",
                                        codice_errore="modello_non_raggiungibile")
    assert errore["ruolo"] == "errore" and errore["codice_errore"] == "modello_non_raggiungibile"


def test_titolo_solo_al_primo_messaggio_utente(archivio):
    c = archivio.crea_conversazione()
    primo = "Sono allergico alla frutta a guscio: quale di questi due biscotti posso acquistare?"
    archivio.aggiungi_domanda(c["id"], primo)
    archivio.aggiungi_risposta(c["id"], "assistente", "Dimmi quali biscotti.")
    archivio.aggiungi_domanda(c["id"], "Baiocchi e Oreo")
    assert archivio.leggi_conversazione(c["id"])["titolo"] == titolo_da(primo)


def test_risposta_aggiorna_la_data(archivio):
    a = archivio.crea_conversazione()
    archivio.aggiungi_domanda(a["id"], "Domanda in A")
    b = archivio.crea_conversazione()
    archivio.aggiungi_risposta(a["id"], "errore", "Agente spento.", codice_errore="agente_non_raggiungibile")
    assert archivio.elenca_conversazioni()[0]["id"] == a["id"]
    assert archivio.leggi_conversazione(a["id"])["aggiornata_il"] > b["aggiornata_il"]


def test_eliminazione_a_cascata(archivio):
    c = archivio.crea_conversazione()
    archivio.aggiungi_domanda(c["id"], "Ciao")
    archivio.aggiungi_risposta(c["id"], "assistente", "Ciao!")
    assert archivio.elimina_conversazione(c["id"]) is True
    assert archivio.leggi_conversazione(c["id"]) is None
    assert archivio.elenca_conversazioni() == []
    assert conta_messaggi(archivio) == 0


def test_eliminazione_inesistente(archivio):
    assert archivio.elimina_conversazione(999999) is False


def test_messaggi_a_conversazione_inesistente(archivio):
    assert archivio.aggiungi_domanda(999999, "Ciao") is None
    assert archivio.aggiungi_risposta(999999, "assistente", "Ciao!") is None
    assert conta_messaggi(archivio) == 0


def test_database_non_raggiungibile(monkeypatch):
    # si simula l'errore di psycopg quando il server non risponde: non serve PostgreSQL
    def connessione_rifiutata(*args, **kwargs):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(psycopg, "connect", connessione_rifiutata)
    with pytest.raises(DatabaseNonRaggiungibile):
        Archivio("postgresql://chat:chat@localhost:5432/chat").elenca_conversazioni()


# --- ridenominazione (Spec §5.3) ----------------------------------------------------------

def test_rinomina_conversazione(archivio):
    c = archivio.crea_conversazione()
    archivio.aggiungi_domanda(c["id"], "Quante porzioni di frutta?")
    prima = archivio.elenca_conversazioni()[0]["aggiornata_il"]
    rinominata = archivio.rinomina_conversazione(c["id"], "  Frutta   e verdura ")
    assert rinominata["titolo"] == "Frutta e verdura"
    assert archivio.leggi_conversazione(c["id"])["titolo"] == "Frutta e verdura"
    assert archivio.elenca_conversazioni()[0]["aggiornata_il"] == prima  # l'ordine non cambia


def test_rinomina_titolo_troppo_lungo(archivio):
    c = archivio.crea_conversazione()
    titolo = archivio.rinomina_conversazione(c["id"], "x" * 80)["titolo"]
    assert titolo == "x" * 50 + "…"


def test_rinomina_inesistente(archivio):
    assert archivio.rinomina_conversazione(999999, "Nuovo nome") is None


def test_nome_scelto_non_sovrascritto_dal_primo_messaggio(archivio):
    c = archivio.crea_conversazione()
    archivio.rinomina_conversazione(c["id"], "La mia spesa")
    archivio.aggiungi_domanda(c["id"], "Che Nutri-Score hanno i Baiocchi?")
    assert archivio.leggi_conversazione(c["id"])["titolo"] == "La mia spesa"
