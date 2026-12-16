"""Archivio delle conversazioni su PostgreSQL (design D3, D4).

Due tabelle: `conversazioni` e `messaggi`. Fonti, strumenti e allegato (il PDF del piano) di
ogni risposta sono salvati in colonne jsonb così come arrivano dall'agente. Ogni metodo apre una connessione, esegue
le sue query con parametri e la chiude: nessuna connessione resta aperta mentre il backend
aspetta l'agente.
"""

from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

TITOLO_INIZIALE = "Nuova conversazione"
LUNGHEZZA_TITOLO = 50

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversazioni (
    id            serial PRIMARY KEY,
    titolo        text        NOT NULL DEFAULT 'Nuova conversazione',
    creata_il     timestamptz NOT NULL DEFAULT now(),
    aggiornata_il timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS messaggi (
    id               serial PRIMARY KEY,
    conversazione_id integer     NOT NULL REFERENCES conversazioni(id) ON DELETE CASCADE,
    ruolo            text        NOT NULL CHECK (ruolo IN ('utente', 'assistente', 'errore')),
    contenuto        text        NOT NULL,
    fonti            jsonb       NOT NULL DEFAULT '[]',
    strumenti        jsonb       NOT NULL DEFAULT '[]',
    allegato         jsonb,
    codice_errore    text,
    creato_il        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS messaggi_per_conversazione ON messaggi (conversazione_id, id);
-- CREATE TABLE IF NOT EXISTS non tocca una tabella già presente nel volume: le colonne aggiunte
-- dopo il primo avvio si aggiungono qui (null per i messaggi già salvati)
ALTER TABLE messaggi ADD COLUMN IF NOT EXISTS allegato jsonb;
"""

COLONNE_MESSAGGIO = "id, ruolo, contenuto, fonti, strumenti, allegato, codice_errore, creato_il"


class DatabaseNonRaggiungibile(Exception):
    """Il database non risponde: il backend risponde HTTP 503."""


def titolo_da(testo: str) -> str:
    """Titolo dal primo messaggio: spazi ridotti, al massimo 50 caratteri, "…" se troncato."""
    compatto = " ".join(testo.split())
    if len(compatto) <= LUNGHEZZA_TITOLO:
        return compatto
    return compatto[:LUNGHEZZA_TITOLO].rstrip() + "…"


class Archivio:
    """Le query del backend. Ogni metodo è una transazione breve."""

    def __init__(self, database_url: str):
        self.database_url = database_url

    @contextmanager
    def _transazione(self):
        """Connessione con commit all'uscita (rollback se c'è un errore), poi chiusa."""
        try:
            with psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=5) as conn:
                yield conn
        except psycopg.OperationalError as errore:  # server spento, rete, credenziali
            raise DatabaseNonRaggiungibile(str(errore)) from errore

    def crea_schema(self) -> None:
        """Crea le tabelle se mancano; i dati esistenti restano."""
        with self._transazione() as conn:
            conn.execute(SCHEMA)

    def crea_conversazione(self) -> dict:
        with self._transazione() as conn:
            return conn.execute(
                "INSERT INTO conversazioni DEFAULT VALUES "
                "RETURNING id, titolo, creata_il, aggiornata_il"
            ).fetchone()

    def elenca_conversazioni(self) -> list[dict]:
        """Dalla più recente: aggiornata_il è la data dell'ultimo messaggio."""
        with self._transazione() as conn:
            return conn.execute(
                "SELECT id, titolo, aggiornata_il FROM conversazioni "
                "ORDER BY aggiornata_il DESC, id DESC"
            ).fetchall()

    def leggi_conversazione(self, conversazione_id: int) -> dict | None:
        """La conversazione con i messaggi in ordine cronologico; None se non esiste."""
        with self._transazione() as conn:
            conversazione = conn.execute(
                "SELECT id, titolo, creata_il, aggiornata_il FROM conversazioni WHERE id = %s",
                (conversazione_id,),
            ).fetchone()
            if conversazione is None:
                return None
            messaggi = conn.execute(
                f"SELECT {COLONNE_MESSAGGIO} FROM messaggi WHERE conversazione_id = %s ORDER BY id",
                (conversazione_id,),
            ).fetchall()
        return {**conversazione, "messaggi": messaggi}

    def elimina_conversazione(self, conversazione_id: int) -> bool:
        """Elimina la conversazione; i messaggi spariscono con ON DELETE CASCADE."""
        with self._transazione() as conn:
            cursore = conn.execute("DELETE FROM conversazioni WHERE id = %s", (conversazione_id,))
            return cursore.rowcount == 1

    def rinomina_conversazione(self, conversazione_id: int, titolo: str) -> dict | None:
        """Cambia il titolo (spazi ridotti, al massimo 50 caratteri). L'ordine dell'elenco non
        cambia: aggiornata_il resta la data dell'ultimo messaggio. None se la chat non esiste."""
        with self._transazione() as conn:
            return conn.execute(
                "UPDATE conversazioni SET titolo = %s WHERE id = %s "
                "RETURNING id, titolo, creata_il, aggiornata_il",
                (titolo_da(titolo), conversazione_id),
            ).fetchone()

    def aggiungi_domanda(self, conversazione_id: int, contenuto: str) -> dict | None:
        """Salva la domanda dell'utente; alla prima imposta il titolo, se l'utente non ne ha
        già scelto uno. None se la chat non esiste."""
        with self._transazione() as conn:
            if not _esiste(conn, conversazione_id):
                return None
            prima = conn.execute(
                "SELECT NOT EXISTS (SELECT 1 FROM messaggi "
                "WHERE conversazione_id = %s AND ruolo = 'utente') AS prima",
                (conversazione_id,),
            ).fetchone()["prima"]
            messaggio = conn.execute(
                f"INSERT INTO messaggi (conversazione_id, ruolo, contenuto) VALUES (%s, 'utente', %s) "
                f"RETURNING {COLONNE_MESSAGGIO}",
                (conversazione_id, contenuto),
            ).fetchone()
            if prima:  # solo se l'utente non ha già scelto un nome
                conn.execute("UPDATE conversazioni SET titolo = %s WHERE id = %s AND titolo = %s",
                             (titolo_da(contenuto), conversazione_id, TITOLO_INIZIALE))
            _aggiorna_data(conn, conversazione_id)
            return messaggio

    def aggiungi_risposta(self, conversazione_id: int, ruolo: str, contenuto: str,
                          fonti: list | None = None, strumenti: list | None = None,
                          allegato: dict | None = None, codice_errore: str | None = None) -> dict | None:
        """Salva la risposta dell'agente (ruolo 'assistente') o un errore (ruolo 'errore').
        None se nel frattempo la conversazione è stata eliminata."""
        with self._transazione() as conn:
            if not _esiste(conn, conversazione_id):
                return None
            messaggio = conn.execute(
                "INSERT INTO messaggi (conversazione_id, ruolo, contenuto, fonti, strumenti, allegato, "
                f"codice_errore) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING {COLONNE_MESSAGGIO}",
                (conversazione_id, ruolo, contenuto, Jsonb(fonti or []), Jsonb(strumenti or []),
                 Jsonb(allegato) if allegato is not None else None, codice_errore),
            ).fetchone()
            _aggiorna_data(conn, conversazione_id)
            return messaggio


def _esiste(conn, conversazione_id: int) -> bool:
    riga = conn.execute("SELECT 1 FROM conversazioni WHERE id = %s", (conversazione_id,)).fetchone()
    return riga is not None


def _aggiorna_data(conn, conversazione_id: int) -> None:
    conn.execute("UPDATE conversazioni SET aggiornata_il = now() WHERE id = %s", (conversazione_id,))
