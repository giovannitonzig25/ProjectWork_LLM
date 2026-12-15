"""La pagina Streamlit con AppTest e un backend finto: niente browser, niente backend (design D7).

Il backend finto si mette in session_state["cliente"] prima della prima esecuzione: app.py lo
usa al posto di ClienteBackend.
"""

import base64
from pathlib import Path

import pytest
import streamlit
from streamlit.testing.v1 import AppTest

from tests.finti import NON_RAGGIUNGIBILE, BackendFinto

PAGINA = str(Path(__file__).resolve().parent.parent / "app.py")

FONTE = {"id": "lg-2-1", "documento": "Linee guida CREA 2018", "direttiva": "2", "sezione": "Grassi",
         "pagina": 31}
PDF = b"%PDF-1.4 piano di prova"
ALLEGATO = {"nome": "piano-alimentare.pdf", "tipo": "application/pdf",
            "contenuto_base64": base64.b64encode(PDF).decode()}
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


def test_fonte_con_il_titolo_della_direttiva(backend):
    con_titolo = {"id": "lg-7-2", "documento": None, "direttiva": 7,
                  "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "Quanto sale", "pagina": 120}
    senza_titolo = {"id": "lg-9-1", "documento": None, "direttiva": 9, "titolo_direttiva": None,
                    "sezione": "Bevande", "pagina": None}
    c = backend.aggiungi("Sale", [{"ruolo": "utente", "contenuto": "Quanto sale al giorno?"},
                                  {"ruolo": "assistente", "contenuto": "Meno di 5 g [lg-7-2].",
                                   "fonti": [con_titolo, senza_titolo]}])
    righe = pagina(backend, chat_aperta=c).chat_message[1].caption[0].value.split("\n")
    assert righe[1].strip() == "[lg-7-2] — direttiva 7 · Il sale? Meno è meglio, sezione Quanto sale, p. 120"
    assert righe[2].strip() == "[lg-9-1] — direttiva 9, sezione Bevande"


def test_risposta_senza_fonti_ne_strumenti(backend):
    c = backend.aggiungi("Chat", [{"ruolo": "utente", "contenuto": "Ciao"},
                                  {"ruolo": "assistente", "contenuto": "Ciao!"}])
    at = pagina(backend, chat_aperta=c)
    assert len(at.chat_message[1].caption) == 0
    assert len(at.chat_message[1].expander) == 0


# --- allegato del piano alimentare -----------------------------------------------------------

@pytest.fixture
def scaricamenti(monkeypatch):
    """Registra gli argomenti di st.download_button: i byte non sono leggibili da AppTest."""
    chiamate = []
    originale = streamlit.download_button

    def spia(*args, **kwargs):
        chiamate.append(kwargs | {"label": args[0], "data": args[1]})
        return originale(*args, **kwargs)

    monkeypatch.setattr(streamlit, "download_button", spia)
    return chiamate


def chat_con_allegato(backend, allegato) -> int:
    return backend.aggiungi("Piano", [{"ruolo": "utente", "contenuto": "Mi prepari un piano?"},
                                      {"ruolo": "assistente", "contenuto": "# Piano", "allegato": allegato}])


def test_pulsante_per_scaricare_il_pdf(backend, scaricamenti):
    at = pagina(backend, chat_aperta=chat_con_allegato(backend, ALLEGATO))
    pulsanti = at.chat_message[1].get("download_button")
    assert len(pulsanti) == 1 and not pulsanti[0].proto.disabled
    assert len(scaricamenti) == 1
    chiamata = scaricamenti[0]
    assert chiamata["data"] == PDF
    assert chiamata["file_name"] == "piano-alimentare.pdf" and chiamata["mime"] == "application/pdf"
    assert chiamata["on_click"] == "ignore"  # scaricare non riesegue la pagina


def test_nessun_pulsante_senza_allegato(backend):
    at = pagina(backend, chat_aperta=chat_con_allegato(backend, None))
    assert len(at.get("download_button")) == 0


def test_allegato_illeggibile(backend):
    rotto = {**ALLEGATO, "contenuto_base64": "non è base64!"}
    at = pagina(backend, chat_aperta=chat_con_allegato(backend, rotto))
    assert not at.exception
    assert len(at.get("download_button")) == 0
    assert "non si può scaricare" in at.chat_message[1].warning[0].value
    assert at.chat_message[1].markdown[0].value == "# Piano"


def test_pulsante_disattivato_durante_l_attesa(backend):
    c = chat_con_allegato(backend, ALLEGATO)

    def ferma(conversazione_id, testo):
        raise Interrompi()

    backend.al_invio = ferma
    at = pagina(backend, chat_aperta=c)
    at.chat_input[0].set_value("E per la colazione?").run()
    assert at.exception  # fermata durante la chiamata
    assert at.get("download_button")[0].proto.disabled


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


# --- aspetto: logo e stile (design 2026-12-15-frontend-estetica) ---------------------------

def test_logo_trovato_da_qualsiasi_cartella():
    logo = Path(PAGINA).parent / "static" / "logo.svg"
    testo = logo.read_text(encoding="utf-8")
    assert testo.lstrip().startswith("<svg") and "</svg>" in testo


def test_logo_e_titolo_nella_pagina(backend):
    at = pagina(backend)
    assert not at.exception
    assert at.title[0].value == "Assistente per la spesa e l'alimentazione"


def test_stile_chat_centrata_senza_bolla_e_senza_avatar():
    css = (Path(PAGINA).parent / "stile.css").read_text(encoding="utf-8")
    assert "48rem" in css                          # colonna centrata
    assert "stChatMessageAvatarAssistant" in css   # avatar nascosto
    assert "stChatInput" in css                    # campo di scrittura arrotondato


def test_stile_senza_parentesi_angolari():
    """Il browser ripulisce l'HTML di st.html e scarta un <style> che contiene '<' seguito da una
    lettera (anche in un commento): tutto lo stile sparirebbe senza errori."""
    css = (Path(PAGINA).parent / "stile.css").read_text(encoding="utf-8")
    assert "<" not in css


# --- menu della conversazione: rinomina ed elimina (Spec §5.3) ----------------------------

def campo_nome(at, cid):
    return [t for t in at.sidebar.text_input if t.key == f"nome-{cid}"]


def apri_rinomina(backend, titolo="Frutta"):
    c = backend.aggiungi(titolo)
    at = pagina(backend)
    pulsante(at, f"rinomina-{c}").click().run()
    return at, c


def test_menu_con_solo_rinomina_ed_elimina(backend):
    c = backend.aggiungi("Frutta")
    at = pagina(backend)
    assert pulsante(at, f"rinomina-{c}").label == "Rinomina"
    assert pulsante(at, f"elimina-{c}").label == "Elimina"
    assert campo_nome(at, c) == []                         # il campo compare solo dopo «Rinomina»
    assert not [b for b in at.sidebar.button if b.key == f"salva-{c}"]


def test_rinomina_mostra_campo_e_salva(backend):
    at, c = apri_rinomina(backend)
    assert campo_nome(at, c)[0].value == "Frutta"
    assert pulsante(at, f"salva-{c}").label == "Salva"


def test_rinomina_conversazione(backend):
    at, c = apri_rinomina(backend)
    campo_nome(at, c)[0].set_value("Spesa della settimana")
    pulsante(at, f"salva-{c}").click().run()
    assert backend.conversazioni[0]["titolo"] == "Spesa della settimana"
    assert [p.label for p in pulsanti_chat(at)] == ["Spesa della settimana"]
    assert campo_nome(at, c) == []                         # dopo il salvataggio il campo sparisce
    assert not at.exception


def test_rinomina_con_nome_vuoto_non_chiama_il_backend(backend):
    at, c = apri_rinomina(backend)
    campo_nome(at, c)[0].set_value("   ")
    pulsante(at, f"salva-{c}").click().run()
    assert backend.conversazioni[0]["titolo"] == "Frutta"
    assert not any(ch[0] == "rinomina" for ch in backend.chiamate)
    assert any("vuoto" in e.value for e in at.error)


def test_rinomina_con_backend_spento(backend):
    at, c = apri_rinomina(backend)
    campo_nome(at, c)[0].set_value("Nuovo")
    backend.spento = True
    pulsante(at, f"salva-{c}").click().run()
    assert any(NON_RAGGIUNGIBILE in e.value for e in at.error)
    assert not at.exception
