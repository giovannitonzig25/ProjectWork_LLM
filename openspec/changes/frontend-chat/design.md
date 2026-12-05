# Design

## Context

- Motivazione e perimetro: vedi `proposal.md`. Requisiti: `specs/interfaccia-chat/spec.md`.
- Il backend (change `backend-chat`) espone `POST/GET /conversazioni`, `GET/DELETE /conversazioni/{id}` e `POST /conversazioni/{id}/messaggi`. L'invio risponde sempre 201 con `domanda` e `risposta`; se l'agente fallisce la `risposta` ha ruolo `errore`. Gli errori propri del backend sono 404, 422 e 503, con un `detail` in italiano. Riferimento: `app/README.md` e `/docs`.
- Un invio può durare fino a circa 10 minuti: il backend aspetta l'agente fino a 620 s.
- **Streamlit esegue lo script della pagina dall'inizio alla fine a ogni interazione** (clic, invio). Lo stato che deve sopravvivere tra un'esecuzione e l'altra sta in `st.session_state`.
- Versioni verificate il 05/12: Streamlit 1.68.0 su Python 3.14.10, con `streamlit.testing.v1.AppTest` disponibile.

## Goals / Non-Goals

**Goals:**
- Una pagina leggibile, che si spieghi in pochi minuti alla lavagna.
- Separare le chiamate HTTP (testabili da sole) dal disegno della pagina.
- Test della pagina e delle chiamate senza browser, senza backend e senza rete.

**Non-Goals:**
- Tema grafico personalizzato: si usa quello standard di Streamlit (modificabile poi in `.streamlit/config.toml`).
- Aggiornamento automatico della pagina se un'altra scheda modifica le conversazioni.
- Dockerfile e servizio compose del frontend (tappa 3).

## Decisions

### D1. Struttura: `app/frontend/` con pagina e client separati (decisioni A17, A19)
```
app/frontend/
  app.py             la pagina Streamlit: barra laterale, messaggi, campo di testo, attesa
  backend.py         ClienteBackend: le cinque chiamate HTTP, errori -> ErroreBackend con messaggio in italiano
  configurazione.py  BACKEND_URL, BACKEND_TIMEOUT
  tests/             finti.py (BackendFinto), test_backend.py, test_app.py, test_configurazione.py
  requirements.txt
```
Avvio dalla cartella `app/frontend/`: `streamlit run app.py`. `app.py` non conosce httpx: usa solo i metodi di `ClienteBackend`, così nei test lo si sostituisce con `BackendFinto`.
*Alternativa scartata*: tutto in `app.py`. È più corto, ma le chiamate HTTP non si possono testare da sole.

### D2. Stato della pagina in `st.session_state`
| Chiave | Contenuto |
|---|---|
| `cliente` | il `ClienteBackend` (nei test: un `BackendFinto` impostato prima dell'esecuzione) |
| `chat_aperta` | id della conversazione aperta, oppure `None` |
| `domanda_in_attesa` | testo appena inviato, ancora senza risposta; `None` se non c'è attesa |
| `avviso` | messaggio d'errore da mostrare in alto una volta, oppure `None` |

### D3. Attesa bloccante in due esecuzioni dello script (decisione A18)
```
esecuzione 1: l'utente preme Invio
  -> domanda_in_attesa = testo; st.rerun()
esecuzione 2: domanda_in_attesa presente
  -> barra laterale e campo di testo disegnati con disabled=True
  -> si mostra la domanda e lo spinner "L'agente sta rispondendo, può richiedere alcuni minuti..."
  -> se chat_aperta è None: crea la conversazione
  -> invia(chat_aperta, testo)          <- dura fino a BACKEND_TIMEOUT
  -> domanda_in_attesa = None (anche in caso di errore); st.rerun()
esecuzione 3: pagina normale, con la risposta letta dal backend
```
Disegnare i comandi disattivati **prima** della chiamata lunga garantisce che l'utente li veda bloccati per tutta l'attesa. Dopo l'invio la conversazione si rilegge dal backend: la pagina mostra sempre ciò che è salvato.
*Alternativa scartata*: bloccare solo il campo di testo (decisione A18). Un clic su un'altra chat farebbe ripartire lo script durante l'attesa, con casi difficili da gestire.

### D4. Client del backend ed errori
`ClienteBackend(url, timeout, transport=None)` con `elenca()`, `leggi(id)`, `crea()`, `elimina(id)`, `invia(id, testo)`. Ogni metodo restituisce i dati del backend oppure solleva `ErroreBackend(messaggio, stato)`:
| Situazione | Messaggio (italiano) |
|---|---|
| connessione rifiutata, nome host sconosciuto | "Il backend non è raggiungibile: verificare che il servizio sia avviato." |
| nessuna risposta entro `BACKEND_TIMEOUT` | "Il backend non ha risposto entro N secondi." |
| HTTP 4xx/5xx con `detail` testuale | il `detail` del backend (es. "Il database non è raggiungibile: riprovare tra poco.") |
| altra risposta non valida | messaggio generico, senza dettagli tecnici |

`app.py` cattura `ErroreBackend` e mostra `st.error(messaggio)`: nessun traceback raggiunge la pagina. Se la conversazione aperta non esiste più (404), torna allo stato senza conversazione aperta.

### D5. Disegno dei messaggi
- `utente` → `st.chat_message("user")`; `assistente` → `st.chat_message("assistant")` con `st.markdown(contenuto)`. Streamlit non esegue l'HTML nel Markdown, salvo `unsafe_allow_html=True`, che **non** si usa.
- Fonti → sotto la risposta, `st.caption` con una riga per fonte: `[id] documento — direttiva D, sezione S, p. P` (le parti assenti si omettono).
- Strumenti → `st.expander("Strumenti usati (n)")` con nome, esito, durata e argomenti (`st.json`).
- `errore` → `st.chat_message("assistant")` con `st.error(contenuto)`.
- Elenco nella barra laterale: un pulsante per conversazione (`type="primary"` per quella aperta) e accanto un pulsante con l'icona del cestino (`icon=":material/delete:"`, `type="tertiary"`).

### D6. Configurazione da variabili d'ambiente
| Variabile | Predefinito | Uso |
|---|---|---|
| `BACKEND_URL` | `http://backend:8000` | indirizzo del backend (servizio compose; in locale es. `http://localhost:8080`) |
| `BACKEND_TIMEOUT` | `640` | secondi di attesa per le chiamate al backend; più dei 620 s che il backend aspetta l'agente |

Si aggiungono in fondo a `.env.example`, nella sezione dell'Applicazione.

### D7. Test senza browser e senza backend
- `test_backend.py`: `ClienteBackend` con `httpx.MockTransport`. Verifica URL e corpi delle cinque chiamate, il timeout e la conversione degli errori della tabella D4.
- `test_app.py`: `AppTest.from_file("app.py")` con un `BackendFinto` (in `tests/finti.py`) messo in `session_state["cliente"]` prima dell'esecuzione. Verifica elenco ed evidenziazione, creazione, apertura, eliminazione, Markdown, fonti, strumenti, messaggi d'errore, primo invio senza chat aperta, avvisi con backend spento.
- Lo stato "comandi disattivati durante l'attesa" si verifica impostando `domanda_in_attesa` con un finto che registra lo stato dei comandi al momento della chiamata, e con la prova manuale nel browser (tasks, gruppo finale).

### D8. Dipendenze e versioni
Python 3.14. `streamlit==1.68.0`, `httpx==0.29.0` e `pytest==9.2.0`, come il backend.

### D9. Stile grafico "routine alimentare" (decisione A20, richiesta dell'utente)
- **Tema** in `.streamlit/config.toml`, cioè tutto ciò che Streamlit sa impostare da solo:
  - sfondo `#F8F9FA`;
  - pulsanti principali `#2D6A4F`;
  - accento `#3A6EA5`;
  - testo `#1E242B`;
  - bordi `#DCE3E8`;
  - avvisi (`st.error`, `st.warning`) in arancione `#D97736` invece del rosso, con testo `#8A4517` per la leggibilità;
  - font Plus Jakarta Sans da Google Fonts;
  - angoli di 12px e pulsanti a pillola (20px);
  - barra in alto senza il pulsante "Deploy".
- **`stile.css`**, caricato da `app.py` con `st.html(Path(...))`. È solo CSS, senza JavaScript e senza contenuti degli utenti, e copre ciò che il tema non copre:
  - bolle dell'assistente `#EBF3EE` a sinistra e dell'utente `#E3ECF5` a destra, arrotondate 18px con angolo di 4px dal lato di chi parla, larghe al massimo 65ch;
  - avatar dell'assistente a cerchio con gradiente;
  - DM Sans con `tabular-nums` per tabelle, fonti e strumenti;
  - scurimento `#23533D` sul verde al passaggio del mouse, e pillole con sfondo salvia sull'elenco.
  I selettori usano gli attributi `data-testid` di Streamlit (`stChatMessage`, `stChatMessageAvatarUser`, ...).
- Icone: le Material Symbols Rounded di Streamlit (outline arrotondate). Lucide richiederebbe codice in più.
- *Alternativa scartata*: `st.markdown(..., unsafe_allow_html=True)` per il CSS. `st.html` con un file `.css` non occupa spazio nella pagina e non richiede di abilitare l'HTML nel Markdown (requisito "HTML non eseguito").

## Risks / Trade-offs

- [Lo stile dipende dagli attributi `data-testid` interni di Streamlit] → Le versioni sono fissate in `requirements.txt`. Aggiornando Streamlit, va ricontrollato l'aspetto della pagina; la logica non ne risente.

- [Pagina ricaricata durante l'attesa] → Lo script in corso sul server termina comunque e il backend salva la risposta. Riaprendo la chat, la risposta compare. Lo stesso limite noto del backend.
- [Più schede aperte] → Ogni scheda ha la sua sessione Streamlit. Le modifiche fatte in una scheda compaiono nell'altra al primo clic, perché ogni esecuzione rilegge l'elenco dal backend.
- [Un'esecuzione rilegge sempre elenco e conversazione dal backend] → Sono due richieste brevi per ogni clic: accettabile per un prototipo, e la pagina mostra sempre lo stato salvato.
- [AppTest non può osservare la pagina durante una chiamata bloccante] → Il blocco si verifica con un finto che registra lo stato al momento della chiamata, più la prova manuale.
