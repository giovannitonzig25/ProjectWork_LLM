# Frontend: aspetto ispirato a Claude web (design breve)

**Data**: 15/12/2026 · **Branch**: `feature/app-estetica` (da `dev`) · **Richiesta**: Alberto

## Intento
Dare all'interfaccia la disposizione di Claude web, che Alberto trova più chiara: chat al centro, risposte che si leggono come testo e non come bolle, barra laterale pulita. Le parti che non abbiamo (progetti, plugin, artefatti) non si aggiungono. Il logo è di Alberto: prima uno temporaneo, dal 15/12 sera il suo (`app/frontend/static/logo.png`, mano arancione con «4.0», sfondo reso trasparente e ridotto a 256×256 dall'originale di 1024×1024).

## Obiettivi
- Colonna della chat centrata, larga circa 48rem.
- Risposte dell'assistente **senza bolla** e **senza avatar**, testo semplice sullo sfondo. Le domande dell'utente stanno in una bolla chiara a destra.
- Campo di scrittura in basso, grande e arrotondato.
- Barra laterale pulita: logo in alto, «Nuova conversazione», conversazioni come voci semplici (quella aperta evidenziata) con il cestino.
- Logo temporaneo (SVG in `app/frontend/static/logo.svg`) nella barra laterale (`st.logo`) e come icona della scheda (`page_icon`), facile da sostituire con un solo file.

## Non obiettivi
- Nessun marchio di Anthropic: niente logo, nome, font proprietari o arancione caratteristico di Claude.
- Nessuna modifica alla logica, al backend o ai contratti; le funzioni della Spec §5.1 restano tutte: nuova chat, elenco ordinato, conversazione evidenziata, Markdown, fonti, strumenti, attesa, Invio, PDF.
- Nessuna libreria nuova.

## Approcci
- **Scelto: tema e CSS di Streamlit** (`config.toml`, `stile.css`) e poche righe di `app.py`. È veloce, resta nello stack e i test esistenti continuano a valere.
- Scartato: frontend nuovo in HTML/JavaScript. È più fedele a Claude, ma è un'altra tecnologia, a un giorno dalla consegna.
- Scartato: componenti Streamlit di terze parti, perché sono librerie fuori dallo stack.

## Decisioni
- **Avatar dell'assistente: nessuno.** Alberto non ha scelto, quindi è una mia scelta (come in Claude); il logo sta nella barra laterale.
- **Colori**: tema **scuro** (richiesta di Alberto), sfondo grafite caldo, testo avorio e il terracotta `#D97757` come colore principale (richiesta di Alberto: tonalità arancioni di Claude); errori in rosso e avvisi in ambra, distinti dai pulsanti.
- **Titolo della pagina** più piccolo e centrato.
- I selettori CSS sono quelli `data-testid` di Streamlit 1.68, già usati in `stile.css`.

## Verifica
- Test del frontend (`app/frontend`, `python -m pytest`) verdi.
- Controllo a vista nel browser: avvio del frontend con un backend finto oppure con il sistema intero, su una conversazione con fonti, strumenti e PDF.

## Aggiunte del 15/12 (richieste di Alberto)
- **Tema scuro** con il terracotta `#D97757` come colore principale e **solo toni arancio**: anche i riquadri informativi (benvenuto), i link e le icone del JSON; nessun blu, verde o viola.
- **Menu «⋮»** al posto del cestino, con due pulsanti: «Rinomina» (matita) ed «Elimina» (cestino). «Rinomina» apre sotto il campo del nuovo nome con «Salva». Serve un endpoint nuovo del backend, `PATCH /conversazioni/{id}` con `{"titolo": "..."}` (estensione facoltativa della Spec §5.3). Il nome scelto non viene sovrascritto dal primo messaggio e la rinomina non cambia l'ordine dell'elenco.
