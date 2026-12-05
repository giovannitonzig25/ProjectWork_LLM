"""La pagina Streamlit con AppTest e un backend finto: niente browser, niente backend (design D7).

Il backend finto si mette in session_state["cliente"] prima della prima esecuzione: app.py lo
usa al posto di ClienteBackend.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tests.finti import NON_RAGGIUNGIBILE, BackendFinto

PAGINA = str(Path(__file__).resolve().parent.parent / "app.py")

FONTE = {"id": "lg-2-1", "documento": "Linee guida CREA 2018", "direttiva": "2", "sezione": "Grassi",
         "pagina": 31}
STRUMENTO = {"nome": "cerca_prodotto", "argomenti": {"nome": "Baiocchi"}, "esito": "ok", "durata_ms": 12}


class Interrompi(Exception):
    """Ferma la pagina durante l'invio, per osservare com'è disegnata mentre aspetta."""


@pytest.fixture
def backend():
    return BackendFinto()


def pagina(backend, **stato) -> AppTest:
    at = AppTest.from_file(PAGINA, default_timeout=10)
    at.session_state["cliente"] = backend
    for chiave, valore in stato.items():
        at.session_state[chiave] = valore
    return at.run()


def pulsanti_chat(at):
    """Pulsanti della barra laterale che aprono una conversazione (esclusi "nuova" ed eliminazione)."""
    return [b for b in at.sidebar.button if b.key and b.key.startswith("apri-")]


def pulsante(at, chiave):
    return next(b for b in at.sidebar.button if b.key == chiave)


# --- barra laterale ------------------------------------------------------------------------

def test_elenco_nell_ordine_del_backend_con_la_chat_aperta_evidenziata(backend):
    a = backend.aggiungi("Prima chat")
    b = backend.aggiungi("Seconda chat")
    at = pagina(backend, chat_aperta=a)
    assert [p.label for p in pulsanti_chat(at)] == ["Seconda chat", "Prima chat"]
    assert [p.proto.type for p in pulsanti_chat(at)] == ["secondary", "primary"]
    assert not at.exception


def test_nuova_conversazione_crea_e_apre(backend):
    at = pagina(backend)
    pulsante(at, "nuova").click().run()
    assert len(backend.conversazioni) == 1
    assert at.session_state["chat_aperta"] == backend.conversazioni[0]["id"]
    assert len(at.chat_message) == 0
    assert [p.proto.type for p in pulsanti_chat(at)] == ["primary"]


def test_apertura_di_una_conversazione(backend):
    c = backend.aggiungi("Frutta", [{"ruolo": "utente", "contenuto": "Quante porzioni di frutta?"},
                                    {"ruolo": "assistente", "contenuto": "Almeno due porzioni."}])
    at = pagina(backend)
    pulsante(at, f"apri-{c}").click().run()
    assert at.session_state["chat_aperta"] == c
    assert [m.name for m in at.chat_message] == ["user", "assistant"]
    assert [m.value for m in at.markdown] == ["Quante porzioni di frutta?", "Almeno due porzioni."]


def test_eliminazione_della_conversazione_aperta(backend):
    a = backend.aggiungi("Da tenere")
    b = backend.aggiungi("Da eliminare")
    at = pagina(backend, chat_aperta=b)
    pulsante(at, f"elimina-{b}").click().run()
    assert [c["id"] for c in backend.conversazioni] == [a]
    assert at.session_state["chat_aperta"] is None
    assert [p.label for p in pulsanti_chat(at)] == ["Da tenere"]


def test_eliminazione_di_un_altra_conversazione(backend):
    a = backend.aggiungi("Aperta")
    b = backend.aggiungi("Altra")
    at = pagina(backend, chat_aperta=a)
    pulsante(at, f"elimina-{b}").click().run()
    assert at.session_state["chat_aperta"] == a


# --- messaggi ------------------------------------------------------------------------------

def test_messaggi_con_markdown_fonti_e_strumenti(backend):
    risposta = "I **Baiocchi** hanno Nutri-Score D.\n\n| Prodotto | Nutri-Score |\n|---|---|\n| Baiocchi | D |"
    c = backend.aggiungi("Baiocchi", [
        {"ruolo": "utente", "contenuto": "Che Nutri-Score hanno i Baiocchi?"},
        {"ruolo": "assistente", "contenuto": risposta, "fonti": [FONTE], "strumenti": [STRUMENTO]}])
    at = pagina(backend, chat_aperta=c)
    assert [m.name for m in at.chat_message] == ["user", "assistant"]
    assert at.markdown[1].value == risposta
    assert all(not m.proto.allow_html for m in at.markdown)
    fonti = at.chat_message[1].caption[0].value
    for parte in ("lg-2-1", "Linee guida CREA 2018", "direttiva 2", "Grassi", "p. 31"):
        assert parte in fonti
    riquadro = at.chat_message[1].expander[0]
    assert riquadro.label == "Strumenti usati (1)"
    dettaglio = " ".join(m.value for m in riquadro.markdown)
    assert "cerca_prodotto" in dettaglio and "ok" in dettaglio and "12 ms" in dettaglio
    assert riquadro.json[0].value == '{"nome": "Baiocchi"}'


def test_risposta_senza_fonti_ne_strumenti(backend):
    c = backend.aggiungi("Chat", [{"ruolo": "utente", "contenuto": "Ciao"},
                                  {"ruolo": "assistente", "contenuto": "Ciao!"}])
    at = pagina(backend, chat_aperta=c)
    assert len(at.chat_message[1].caption) == 0
    assert len(at.chat_message[1].expander) == 0


def test_html_non_eseguito():
    sorgente = Path(PAGINA).read_text(encoding="utf-8")
    assert "unsafe_allow_html" not in sorgente


def test_messaggio_di_errore(backend):
    c = backend.aggiungi("Chat", [
        {"ruolo": "utente", "contenuto": "Ciao"},
        {"ruolo": "errore", "contenuto": "Il modello non risponde.", "codice_errore": "modello_non_raggiungibile"}])
    at = pagina(backend, chat_aperta=c)
    assert at.chat_message[1].error[0].value == "Il modello non risponde."
    assert len(at.chat_message[1].markdown) == 0  # non mostrato come una risposta


# --- invio ---------------------------------------------------------------------------------

def test_primo_messaggio_senza_conversazione_aperta(backend):
    at = pagina(backend)
    at.chat_input[0].set_value("Quante porzioni di frutta al giorno?").run()
    assert len(backend.conversazioni) == 1
    c = backend.conversazioni[0]
    assert at.session_state["chat_aperta"] == c["id"]
    assert [(m["ruolo"], m["contenuto"]) for m in c["messaggi"]][0] == ("utente", "Quante porzioni di frutta al giorno?")
    assert [m.name for m in at.chat_message] == ["user", "assistant"]
    assert at.session_state["domanda_in_attesa"] is None


def test_invio_in_una_conversazione_aperta(backend):
    c = backend.aggiungi("Chat", [{"ruolo": "utente", "contenuto": "Prima"},
                                  {"ruolo": "assistente", "contenuto": "Risposta 1"}])
    at = pagina(backend, chat_aperta=c)
    at.chat_input[0].set_value("Seconda").run()
    assert ("invia", c, "Seconda") in backend.chiamate
    assert [m.value for m in at.markdown] == ["Prima", "Risposta 1", "Seconda", "Risposta di prova."]


def test_comandi_disattivati_durante_l_attesa(backend):
    c = backend.aggiungi("Chat")

    def ferma(conversazione_id, testo):
        raise Interrompi()

    backend.al_invio = ferma
    at = pagina(backend, chat_aperta=c)
    at.chat_input[0].set_value("Domanda lenta").run()
    # la pagina si è fermata durante la chiamata: com'era disegnata in quel momento?
    assert at.exception
    assert at.chat_input[0].disabled
    assert at.sidebar.button and all(b.disabled for b in at.sidebar.button)
    # la domanda appena inviata, seguita dal riquadro dell'assistente con lo spinner
    assert at.chat_message[-2].name == "user" and at.chat_message[-2].markdown[0].value == "Domanda lenta"
    assert at.chat_message[-1].name == "assistant"


def test_comandi_riattivati_alla_fine(backend):
    c = backend.aggiungi("Chat")
    at = pagina(backend, chat_aperta=c)
    at.chat_input[0].set_value("Ciao").run()
    assert not at.chat_input[0].disabled
    assert all(not b.disabled for b in at.sidebar.button)


# --- errori --------------------------------------------------------------------------------

def test_backend_spento_all_apertura(backend):
    backend.spento = True
    at = pagina(backend)
    assert not at.exception
    assert NON_RAGGIUNGIBILE in [e.value for e in at.error]
    assert not at.chat_input[0].disabled


def test_503_durante_l_invio(backend):
    c = backend.aggiungi("Chat")
    backend.errore_invio = (503, "Il database non è raggiungibile: riprovare tra poco.")
    at = pagina(backend, chat_aperta=c)
    at.chat_input[0].set_value("Ciao").run()
    assert not at.exception
    assert "Il database non è raggiungibile: riprovare tra poco." in [e.value for e in at.error]
    assert not at.chat_input[0].disabled
    assert at.session_state["domanda_in_attesa"] is None


def test_conversazione_aperta_non_piu_esistente(backend):
    backend.aggiungi("Altra")
    at = pagina(backend, chat_aperta=999)
    assert not at.exception
    assert at.session_state["chat_aperta"] is None


def test_nessun_traceback_nella_pagina(backend):
    backend.spento = True
    at = pagina(backend)
    at.chat_input[0].set_value("Ciao").run()
    assert not at.exception
    assert all("Traceback" not in e.value for e in at.error)
