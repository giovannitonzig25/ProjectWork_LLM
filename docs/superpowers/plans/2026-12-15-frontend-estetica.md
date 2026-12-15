# Frontend con aspetto ispirato a Claude web: piano di implementazione

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** chat centrata, risposte senza bolla e senza avatar, barra laterale pulita con un logo temporaneo, senza cambiare la logica del frontend.

**Architecture:** solo presentazione. Cambiano il tema (`.streamlit/config.toml`), il foglio di stile (`stile.css`) e poche righe di `app.py` (logo, icona della scheda, titolo). La logica, il client del backend e i test esistenti non cambiano.

**Tech Stack:** Streamlit 1.68.0 (`st.logo`, `st.set_page_config`, `st.html`), CSS sui selettori `data-testid`, pytest con `streamlit.testing.v1.AppTest`.

**Spec:** `docs/superpowers/specs/2026-12-15-frontend-estetica-design.md`

## Global Constraints
- Nessun marchio di Anthropic: niente logo, nome, font proprietari o arancione caratteristico di Claude.
- Nessuna modifica alla logica, al backend o ai contratti; restano tutte le funzioni della Spec §5.1.
- Nessuna libreria nuova (`requirements.txt` invariato).
- Colore principale: il verde attuale `#2D6A4F`.
- Il logo si sostituisce cambiando un solo file: `app/frontend/static/logo.svg`.
- Comandi da `app/frontend/`; i test girano con `python -m pytest`.

## Review Focus
- La pagina avviata da un'altra cartella (nel container o nei test) trova comunque il logo: il percorso si costruisce da `Path(__file__)`. Test: `test_logo_trovato_da_qualsiasi_cartella`.
- I messaggi di errore (`st.error`) dentro una risposta dell'assistente restano visibili anche senza la bolla: lo controlla il test esistente `test_messaggio_di_errore`, più il controllo a vista.
- Durante l'attesa i comandi restano disattivati: test esistenti `test_comandi_disattivati_durante_l_attesa` e `test_comandi_riattivati_alla_fine`.
- La conversazione aperta resta distinguibile nella barra laterale (Spec §5.1 punto 2): il pulsante resta di tipo `primary`, lo verifica il test esistente `test_elenco_nell_ordine_del_backend_con_la_chat_aperta_evidenziata`; il CSS non deve renderlo uguale agli altri (controllo a vista).
- Tabelle Markdown larghe (il piano settimanale) dentro la colonna di 48rem: scorrono in orizzontale invece di uscire dalla colonna (controllo a vista sul piano).

---

### Task 1: Logo temporaneo, icona della scheda e titolo

**Files:**
- Create: `app/frontend/static/logo.svg`
- Modify: `app/frontend/app.py` (righe di `st.set_page_config` e `st.title`)
- Test: `app/frontend/tests/test_app.py`

**Interfaces:**
- Produces: costante `LOGO = Path(__file__).with_name("static") / "logo.svg"` in `app.py`.

- [ ] **Step 1: Scrivere i test**

```python
def test_logo_trovato_da_qualsiasi_cartella():
    logo = PAGINA.parent / "static" / "logo.svg"
    testo = logo.read_text(encoding="utf-8")
    assert testo.lstrip().startswith("<svg") and "</svg>" in testo

def test_logo_e_titolo_nella_pagina(backend):
    at = pagina(backend).run()
    assert not at.exception
    assert at.title[0].value == "Assistente per la spesa e l'alimentazione"
```

- [ ] **Step 2: Eseguirli**: `python -m pytest tests/test_app.py -k "logo" -v` → il primo FALLISCE (file assente).
- [ ] **Step 3: Creare il logo e modificare `app.py`.** Logo: SVG quadrato 64×64, generico (un cerchio verde `#2D6A4F` con una foglia stilizzata bianca), sfondo trasparente. In `app.py`: `page_icon=str(LOGO)` in `st.set_page_config`; `st.logo(str(LOGO), size="large")` subito dopo `st.html(...)`; il titolo resta `st.title(...)` con lo stesso testo (lo rimpicciolisce il CSS del Task 2). Il commento accanto a `LOGO` dice che per cambiare logo basta sostituire il file.
- [ ] **Step 4: Eseguire tutta la suite**: `python -m pytest -q` → tutti verdi.

### Task 2: Tema e foglio di stile

**Files:**
- Modify: `app/frontend/.streamlit/config.toml` (sezione `[theme]` e `[theme.sidebar]`)
- Modify: `app/frontend/stile.css` (riscritto)
- Test: `app/frontend/tests/test_app.py`

**Interfaces:**
- Consumes: nulla dal Task 1, tranne il titolo `h1` della pagina.

- [ ] **Step 1: Scrivere il test sul foglio di stile**

```python
def test_stile_chat_centrata_senza_bolla_e_senza_avatar():
    css = (PAGINA.parent / "stile.css").read_text(encoding="utf-8")
    assert "48rem" in css                                # colonna centrata
    assert "stChatMessageAvatarAssistant" in css         # avatar nascosto
    assert "stChatInput" in css                          # campo di scrittura arrotondato
```

- [ ] **Step 2: Eseguirlo**: `python -m pytest tests/test_app.py -k stile -v` → FALLISCE (manca `48rem`).
- [ ] **Step 3: Tema.** `backgroundColor = "#FAF9F5"` (crema), `secondaryBackgroundColor = "#F0EEE6"`, `textColor = "#2B2A27"` (grafite), `borderColor = "#E3E0D6"`, `[theme.sidebar] backgroundColor = "#F3F1EA"`; `primaryColor` resta `#2D6A4F`; avvisi in arancione invariati; `buttonRadius = "10px"`.
- [ ] **Step 4: Foglio di stile.** Regole, tutte sui selettori `data-testid` di Streamlit 1.68:
  - `[data-testid="stMainBlockContainer"]` e il contenitore di `stBottom`: `max-width: 48rem; margin: 0 auto`.
  - `h1` della pagina principale: circa 1.25rem, centrato, peso 500.
  - Messaggio dell'assistente: nessuno sfondo, nessun padding a bolla, larghezza piena; `stChatMessageAvatarAssistant` con `display: none`.
  - Messaggio dell'utente: `row-reverse`, bolla `#F0EEE6` con raggio 18px, `max-width: 80%`; `stChatMessageAvatarUser` con `display: none`.
  - Tabelle Markdown: `display: block; overflow-x: auto`.
  - `[data-testid="stChatInput"]`: raggio 24px, bordo `#E3E0D6`, ombra leggera, altezza minima maggiore.
  - Barra laterale: pulsanti `secondary` senza bordo e senza sfondo, testo allineato a sinistra; al passaggio del mouse sfondo `#E8E5DC`. Il pulsante `primary` della chat aperta nella lista resta evidenziato con sfondo `#E3EDE6` e testo `#2D6A4F` (il «Nuova conversazione» resta verde pieno).
  - Restano le regole su numeri, didascalie, cestino e icone del file attuale.
- [ ] **Step 5: Eseguire tutta la suite**: `python -m pytest -q` → tutti verdi.

### Task 3: Controllo a vista

- [ ] **Step 1:** avviare il frontend su una porta libera (8502, perché la 8501 è di `prova-zero`), puntato al backend di `prova-zero` (`BACKEND_URL=http://localhost:8080`): `streamlit run app.py --server.port 8502`.
- [ ] **Step 2:** aprire una conversazione con fonti, strumenti e PDF e controllare i punti di «Review Focus».
- [ ] **Step 3:** fermare il processo avviato.
