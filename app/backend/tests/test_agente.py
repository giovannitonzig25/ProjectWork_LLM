"""Client dell'agente con httpx.MockTransport: niente rete, niente agente (design D5, D8)."""

import json

import httpx

from agente import cronologia_da
from tests.finti import AgenteFinto

CRONOLOGIA = [
    {"ruolo": "utente", "contenuto": "Sono allergico alla frutta a guscio."},
    {"ruolo": "assistente", "contenuto": "Ne terrò conto. Quale prodotto ti interessa?"},
    {"ruolo": "utente", "contenuto": "Posso mangiare i Baiocchi?"},
]

RIUSCITA = {
    "risposta": "I **Baiocchi** contengono nocciole: meglio evitarli. Verifica sempre l'etichetta.",
    "fonti": [{"id": "lg-1", "documento": None, "direttiva": "2", "sezione": "Allergie", "pagina": 10}],
    "strumenti": [{"nome": "verifica_allergeni",
                   "argomenti": {"codice_a_barre": "8076809513388", "allergeni": ["frutta a guscio"]},
                   "esito": "ok", "durata_ms": 17}],
    "errore": None,
}

ERRORE_503 = {
    "risposta": "", "fonti": [], "strumenti": [],
    "errore": {"codice": "modello_non_raggiungibile",
               "messaggio": "Il modello non risponde: verificare che LM Studio sia avviato."},
}


def test_risposta_riuscita():
    esito = AgenteFinto(corpo=RIUSCITA).cliente().invia(CRONOLOGIA)
    assert esito == {"ruolo": "assistente", "contenuto": RIUSCITA["risposta"],
                     "fonti": RIUSCITA["fonti"], "strumenti": RIUSCITA["strumenti"],
                     "allegato": None, "codice_errore": None}


ALLEGATO = {"nome": "piano-alimentare.pdf", "tipo": "application/pdf", "contenuto_base64": "JVBERi0xLjQK"}


def test_allegato_copiato_con_la_risposta():
    esito = AgenteFinto(corpo={**RIUSCITA, "allegato": ALLEGATO}).cliente().invia(CRONOLOGIA)
    assert esito["ruolo"] == "assistente" and esito["allegato"] == ALLEGATO


def test_allegato_assente_nullo_o_malformato_vale_null():
    senza = {k: v for k, v in RIUSCITA.items()}  # agente precedente al 12/12: nessun campo allegato
    malformati = [None, "piano.pdf", {"nome": "piano.pdf"},
                  {"nome": "piano.pdf", "tipo": "application/pdf", "contenuto_base64": 42}]
    for corpo in [senza] + [{**RIUSCITA, "allegato": a} for a in malformati]:
        esito = AgenteFinto(corpo=corpo).cliente().invia(CRONOLOGIA)
        assert esito["ruolo"] == "assistente" and esito["allegato"] is None, corpo.get("allegato")


def test_corpo_inviato_e_timeout():
    agente = AgenteFinto(corpo=RIUSCITA)
    agente.cliente(timeout=620).invia(CRONOLOGIA)
    richiesta = agente.richieste[0]
    assert richiesta.method == "POST" and str(richiesta.url) == "http://agente:8000/chat"
    assert json.loads(richiesta.content) == {"messaggi": CRONOLOGIA}
    assert richiesta.extensions["timeout"]["read"] == 620


def test_errore_del_contratto_con_http_503():
    esito = AgenteFinto(stato=503, corpo=ERRORE_503).cliente().invia(CRONOLOGIA)
    assert esito["ruolo"] == "errore"
    assert esito["codice_errore"] == "modello_non_raggiungibile"
    assert esito["contenuto"] == ERRORE_503["errore"]["messaggio"]
    assert esito["fonti"] == [] and esito["strumenti"] == [] and esito["allegato"] is None


def test_corpo_illeggibile():
    esito = AgenteFinto(stato=502, testo="<html>Bad Gateway</html>").cliente().invia(CRONOLOGIA)
    assert esito["ruolo"] == "errore" and esito["codice_errore"] == "risposta_agente_non_valida"
    assert "<html>" not in esito["contenuto"]


def test_json_senza_i_campi_del_contratto():
    esito = AgenteFinto(corpo={"detail": "Not Found"}, stato=404).cliente().invia(CRONOLOGIA)
    assert esito["codice_errore"] == "risposta_agente_non_valida"


def test_agente_non_raggiungibile():
    esito = AgenteFinto(eccezione=httpx.ConnectError).cliente().invia(CRONOLOGIA)
    assert esito["ruolo"] == "errore" and esito["codice_errore"] == "agente_non_raggiungibile"
    assert "agente" in esito["contenuto"].lower()


def test_tempo_scaduto():
    esito = AgenteFinto(eccezione=httpx.ReadTimeout).cliente(timeout=620).invia(CRONOLOGIA)
    assert esito["ruolo"] == "errore" and esito["codice_errore"] == "tempo_scaduto"
    assert "620" in esito["contenuto"]


def test_nessun_traceback_nel_messaggio():
    for eccezione in (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError):
        esito = AgenteFinto(eccezione=eccezione).cliente().invia(CRONOLOGIA)
        assert "Traceback" not in esito["contenuto"] and "simulato" not in esito["contenuto"]


def test_cronologia_esclude_gli_errori():
    messaggi = [
        {"id": 1, "ruolo": "utente", "contenuto": "Posso mangiare i Baiocchi?", "fonti": [], "strumenti": [],
         "codice_errore": None, "creato_il": None},
        {"id": 2, "ruolo": "errore", "contenuto": "L'agente non è raggiungibile.", "fonti": [], "strumenti": [],
         "codice_errore": "agente_non_raggiungibile", "creato_il": None},
        {"id": 3, "ruolo": "utente", "contenuto": "Riprovo: posso mangiare i Baiocchi?", "fonti": [],
         "strumenti": [], "codice_errore": None, "creato_il": None},
        {"id": 4, "ruolo": "assistente", "contenuto": "  Sì, ma *verifica* l'etichetta.\n", "fonti": [],
         "strumenti": [], "codice_errore": None, "creato_il": None},
        {"id": 5, "ruolo": "utente", "contenuto": "E gli Oreo?", "fonti": [], "strumenti": [],
         "codice_errore": None, "creato_il": None},
    ]
    assert cronologia_da(messaggi) == [
        {"ruolo": "utente", "contenuto": "Posso mangiare i Baiocchi?"},
        {"ruolo": "utente", "contenuto": "Riprovo: posso mangiare i Baiocchi?"},
        {"ruolo": "assistente", "contenuto": "  Sì, ma *verifica* l'etichetta.\n"},  # invariato
        {"ruolo": "utente", "contenuto": "E gli Oreo?"},
    ]
