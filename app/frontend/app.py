"""Interfaccia web della chat (Spec §5.1, Lez. 6 step 8), in Streamlit.

Avvio, dalla cartella app/frontend/:   streamlit run app.py

Streamlit esegue questo script dall'inizio alla fine a ogni interazione; ciò che deve restare
tra un'esecuzione e l'altra sta in st.session_state (design D2). La pagina parla solo con il
backend, tramite ClienteBackend.

Attesa bloccante (design D3): premendo Invio, la funzione `invia` salva la domanda in
`domanda_in_attesa`. L'esecuzione che segue disegna tutti i comandi disattivati, mostra la
domanda e lo spinner, chiama il backend (fino a qualche minuto) e poi riparte con st.rerun().
"""

import base64
import binascii
from pathlib import Path

import streamlit as st

import configurazione
from backend import ClienteBackend, ErroreBackend

ATTESA = "L'agente sta rispondendo: può richiedere alcuni minuti..."
BENVENUTO = ("Scrivi una domanda per iniziare una nuova conversazione, oppure scegline una "
             "nella barra a sinistra.")

# logo della barra laterale e della scheda del browser: per cambiarlo basta sostituire il file
LOGO = Path(__file__).with_name("static") / "logo.png"

st.set_page_config(page_title="Assistente spesa e alimentazione", page_icon=str(LOGO), layout="wide")
st.html(Path(__file__).with_name("stile.css"))  # disposizione della chat (colori e font: config.toml)
st.logo(str(LOGO), size="large")

stato = st.session_state
if "cliente" not in stato:  # nei test c'è già un backend finto
    config = configurazione.carica()
    stato.cliente = ClienteBackend(config.backend_url, config.backend_timeout)
stato.setdefault("chat_aperta", None)
stato.setdefault("domanda_in_attesa", None)
stato.setdefault("avviso", None)
stato.setdefault("da_rinominare", None)  # id della chat con il campo del nome aperto nel menu

backend = stato.cliente
bloccato = stato.domanda_in_attesa is not None  # durante l'attesa tutti i comandi sono disattivati


# --- azioni dei pulsanti (eseguite prima della nuova esecuzione dello script) ---------------

def nuova_conversazione():
    try:
        stato.chat_aperta = backend.crea()["id"]
    except ErroreBackend as errore:
        stato.avviso = errore.messaggio


def apri(conversazione_id: int):
    stato.chat_aperta = conversazione_id


def elimina(conversazione_id: int):
    try:
        backend.elimina(conversazione_id)
    except ErroreBackend as errore:
        stato.avviso = errore.messaggio
        return
    if stato.chat_aperta == conversazione_id:
        stato.chat_aperta = None


def chiedi_nome(conversazione_id: int):
    """«Rinomina» nel menu: mostra sotto il campo del nome con il pulsante «Salva»."""
    stato.da_rinominare = conversazione_id


def rinomina(conversazione_id: int):
    """«Salva»: manda il nuovo nome al backend e chiude il campo."""
    titolo = stato.get(f"nome-{conversazione_id}", "")
    if not titolo.strip():
        stato.avviso = "Il nome della conversazione non può essere vuoto."
        return
    try:
        backend.rinomina(conversazione_id, titolo)
    except ErroreBackend as errore:
        stato.avviso = errore.messaggio
        return
    stato.da_rinominare = None


def invia():
    testo = stato.testo  # valore del campo di testo
    if testo and testo.strip():
        stato.domanda_in_attesa = testo


# --- disegno dei messaggi (design D5) -------------------------------------------------------

def riga_fonte(fonte: dict) -> str:
    """[id] documento — direttiva D · titolo, sezione S, p. P (le parti assenti si omettono)."""
    testa = " ".join(p for p in (f"[{fonte.get('id', '?')}]", fonte.get("documento")) if p)
    dettagli = []
    if fonte.get("direttiva"):  # numero (1-13) o testo, stampato com'è (contratto 2)
        direttiva = f"direttiva {fonte['direttiva']}"
        if fonte.get("titolo_direttiva"):
            direttiva += f" · {fonte['titolo_direttiva']}"
        dettagli.append(direttiva)
    if fonte.get("sezione"):
        dettagli.append(f"sezione {fonte['sezione']}")
    if fonte.get("pagina") is not None:
        dettagli.append(f"p. {fonte['pagina']}")
    return testa + (" — " + ", ".join(dettagli) if dettagli else "")


def mostra_allegato(messaggio: dict):
    """Pulsante per scaricare il PDF del piano (design D4): il backend lo passa in base64."""
    allegato = messaggio["allegato"]
    try:
        dati = base64.b64decode(allegato["contenuto_base64"], validate=True)
    except (binascii.Error, ValueError):
        st.warning(f"L'allegato «{allegato['nome']}» non si può scaricare: il file ricevuto non è valido.")
        return
    st.download_button(f"Scarica {allegato['nome']}", dati, file_name=allegato["nome"],
                       mime=allegato["tipo"], key=f"allegato-{messaggio['id']}", on_click="ignore",
                       icon=":material/download:", disabled=bloccato)


def mostra_messaggio(messaggio: dict):
    ruolo = messaggio["ruolo"]
    if ruolo == "utente":
        with st.chat_message("user"):
            st.markdown(messaggio["contenuto"])
        return
    with st.chat_message("assistant"):
        if ruolo == "errore":
            st.error(messaggio["contenuto"])
            return
        st.markdown(messaggio["contenuto"])
        if messaggio["fonti"]:
            st.caption("**Fonti**  \n" + "  \n".join(riga_fonte(f) for f in messaggio["fonti"]))
        if messaggio["strumenti"]:
            with st.expander(f"Strumenti usati ({len(messaggio['strumenti'])})"):
                for strumento in messaggio["strumenti"]:
                    st.markdown(f"`{strumento['nome']}` — esito {strumento['esito']}, "
                                f"{strumento['durata_ms']} ms")
                    st.json(strumento["argomenti"], expanded=False)
        if messaggio.get("allegato"):
            mostra_allegato(messaggio)


# --- avviso lasciato da un'azione o da un invio precedente ----------------------------------

if stato.avviso:
    st.error(stato.avviso)
    stato.avviso = None

# --- barra laterale: nuova conversazione ed elenco ------------------------------------------

with st.sidebar:
    st.header("Conversazioni")
    st.button("Nuova conversazione", key="nuova", icon=":material/add:", type="primary",
              on_click=nuova_conversazione, disabled=bloccato, width="stretch")
    try:
        conversazioni = backend.elenca()
    except ErroreBackend as errore:
        conversazioni = []
        st.error(errore.messaggio)
    for conversazione in conversazioni:
        cid = conversazione["id"]
        colonna_titolo, colonna_menu = st.columns([5, 1], vertical_alignment="center")
        colonna_titolo.button(conversazione["titolo"], key=f"apri-{cid}", on_click=apri, args=(cid,),
                              type="primary" if cid == stato.chat_aperta else "secondary",
                              disabled=bloccato, width="stretch")
        # menu «⋮»: «Rinomina» (matita) apre il campo del nome con «Salva»; «Elimina» (cestino)
        with colonna_menu.popover("", icon=":material/more_vert:", type="tertiary",
                                  help="Rinomina o elimina", disabled=bloccato):
            st.button("Rinomina", icon=":material/edit:", key=f"rinomina-{cid}", on_click=chiedi_nome,
                      args=(cid,), width="stretch", disabled=bloccato)
            st.button("Elimina", icon=":material/delete:", key=f"elimina-{cid}", on_click=elimina,
                      args=(cid,), width="stretch", disabled=bloccato)
            if stato.da_rinominare == cid:
                st.text_input("Nuovo nome", value=conversazione["titolo"], key=f"nome-{cid}",
                              max_chars=50, disabled=bloccato)
                st.button("Salva", icon=":material/check:", key=f"salva-{cid}", type="primary",
                          on_click=rinomina, args=(cid,), width="stretch", disabled=bloccato)

# --- conversazione aperta -------------------------------------------------------------------

st.title("Assistente per la spesa e l'alimentazione")

if stato.chat_aperta is not None:
    try:
        for messaggio in backend.leggi(stato.chat_aperta)["messaggi"]:
            mostra_messaggio(messaggio)
    except ErroreBackend as errore:
        if errore.stato == 404:  # eliminata, per esempio da un'altra scheda
            stato.chat_aperta = None
            st.warning("La conversazione non esiste più.")
        else:
            st.error(errore.messaggio)
elif not bloccato:
    st.info(BENVENUTO)

# il campo di testo va disegnato prima della chiamata lunga, così resta disattivato durante l'attesa
st.chat_input("Scrivi un messaggio", key="testo", on_submit=invia, disabled=bloccato)

# --- attesa della risposta (design D3) ------------------------------------------------------

if bloccato:
    with st.chat_message("user"):
        st.markdown(stato.domanda_in_attesa)
    with st.chat_message("assistant"), st.spinner(ATTESA):
        try:
            if stato.chat_aperta is None:
                stato.chat_aperta = backend.crea()["id"]
            backend.invia(stato.chat_aperta, stato.domanda_in_attesa)
        except ErroreBackend as errore:
            stato.avviso = errore.messaggio
    stato.domanda_in_attesa = None
    st.rerun()
