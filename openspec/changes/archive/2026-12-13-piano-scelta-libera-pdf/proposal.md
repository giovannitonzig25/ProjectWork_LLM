# Proposal

## Why

Il piano settimanale di oggi (D26) è lungo da leggere: 7 giorni × 5 pasti in 8 tabelle, circa 10 mila caratteri. Inoltre è rigido: un menù fisso giorno per giorno, molto diverso da come lavora un professionista.

Il 12/12/2026 l'utente ha portato come modello un vero piano «a scelta libera» fatto da una dietista. È costruito così:
- per ogni pasto offre alternative equivalenti, con i grammi;
- a pranzo e a cena: verdura libera, un carboidrato a scelta, una proteina a scelta con le volte a settimana, e il condimento;
- in apertura ci sono i consigli generali;
- è consegnato in un PDF impaginato.

Durante la revisione è emerso un altro limite. Con BMI ≥ 30 il calcolo rinvia al medico e stima il fabbisogno dal peso totale, quindi una persona che si allena e ha molta massa magra viene esclusa, oppure riceve un fabbisogno sbagliato.

## What Changes

- **Piano a scelta libera** al posto dei 7 giorni fissi. In chat il piano completo resta in Markdown, ma più corto. Lo compone sempre il codice:
  - **colazione** con 5–6 alternative numerate («Alternativa n. 1…»), costruite da modelli in configurazione con le quote di ogni componente;
  - **spuntino e merenda** con un elenco «a scelta tra» di opzioni con le stesse kcal;
  - **pranzo e cena** con un'unica quota (la media delle due) e quindi interscambiabili:
    - verdure libere;
    - carboidrati a scelta con grammi equivalenti;
    - proteine a scelta, con la porzione CREA (2 uova per un pasto) e le volte a settimana della Tabella 9.1;
    - condimento;
  - **settimana tipo**: tabella giorno × pranzo/cena con la fonte proteica di ogni pasto, ricavata dal calendario di oggi;
  - **consigli generali** trascritti dai riquadri «Come comportarsi» delle Linee guida CREA 2018, con la pagina in testo semplice, più le regole del piano (pesi a crudo, pranzo e cena interscambiabili, dimezzare le dosi se si scelgono due carboidrati o due proteine).
- **PDF allegato, solo per le richieste di piano** (ramo `scheda`). Ha la stessa impostazione grafica del piano della dietista:
  - copertina con forme geometriche verdi;
  - data in alto a destra;
  - consigli chiave evidenziati in giallo;
  - titoli dei pasti in maiuscolo;
  - alternative sottolineate;
  - settimana tipo in tabella;
  - piè di pagina con il nome dell'assistente;
  - nessun marchio, logo o nome dello studio.
  
  Chat e PDF nascono dallo stesso modello del piano, quindi riportano gli stessi numeri. Se il PDF non si può generare, il piano in chat resta e `allegato` è nullo.
- **Contratto 2**: nuovo campo `allegato` nella risposta di `POST /chat`. Vale `null`, oppure contiene nome, tipo MIME e contenuto in base64. È un'aggiunta compatibile all'indietro. Salvataggio e pulsante di download spettano all'Applicazione.
- **Composizione corporea**:
  - `calcola_fabbisogno` accetta la massa grassa, in percentuale o in kg, oppure la massa magra, e il fatto che l'utente si alleni;
  - con la composizione, il dispendio a riposo si calcola con **Katch-McArdle** e l'esclusione si basa sulla massa grassa (obesità da 25% negli uomini e da 32% nelle donne);
  - chi si allena e non indica la massa grassa riceve un **default prudente** (17% negli uomini, 24% nelle donne), dichiarato nel piano, con il **tetto di BMI 35**, oltre il quale il rinvio al medico resta;
  - senza allenamento e senza composizione, tutto resta come oggi.
- **Tabella degli alimenti CREA** ampliata con 21 voci: patate, farro, orzo, farina di mais, gnocchi, couscous, crackers, fiocchi d'avena, biscotti secchi, marmellata, miele, mandorle, noci, nocciole, yogurt greco 0%, Parmigiano Reggiano, fagioli cannellini, piselli secchi, sgombro, spigola, lombo di maiale. Ogni voce ha valori, porzione standard e URL della pagina CREA. Si aggiungono nuovi gruppi (frutta secca, dolci, tuberi).
- **Tolto il formato a 7 giorni**: tabelle giornaliere, rotazione per giorno e cena con due cereali. Resta il calendario delle fonti proteiche, che ora alimenta la settimana tipo.
- **Casi di prova**: nuova attesa `allegato` (presente solo nei piani) e testi attesi aggiornati al formato nuovo. Due casi nuovi: chi si allena con BMI 30,7 e chi si allena con BMI ≥ 35.

## Capabilities

### New Capabilities
- `piano-pdf`: il documento PDF del piano alimentare, cioè quando viene generato, cosa contiene, l'impaginazione, la riproducibilità e il comportamento in caso di errore. È una parte che può evolvere da sola, per esempio con stili o lingue diversi.

### Modified Capabilities
- `scheda-alimentare`:
  - formato a scelta libera (alternative, pasto principale unico, settimana tipo, consigli con la pagina);
  - redazione dal modello del piano;
  - composizione corporea nel profilo;
  - richiesta dei dati mancanti con la massa grassa facoltativa;
  - tolti i 7 giorni, la rotazione per giorno e la cena con due cereali.
- `strumenti-scheda`:
  - `calcola_fabbisogno` con massa grassa o magra e allenamento, Katch-McArdle, esclusione sulla massa grassa e tetto BMI 35 con il default;
  - nuovi gruppi nella tabella degli alimenti.
- `servizio-agente`: campo `allegato` nella risposta di `POST /chat`, sempre presente.
- `casi-di-prova`: attesa sull'allegato e salvataggio del PDF accanto ai risultati.

## Impact

- **Codice**:
  - `agente/grafo/scheda.py`: modello del piano, Markdown, profilo;
  - `agente/grafo/piano_pdf.py`, nuovo;
  - `agente/grafo/grafo.py`: nodo `allega_pdf` e campi dello stato;
  - `agente/grafo/turno.py`, `agente/grafo/prompt.py`, `agente/api/schemi.py`;
  - `agente/mcp_scheda/calcolo.py` e `server.py`;
  - `agente/grafo/prova.py`: opzione `--pdf`;
  - `agente/casi_di_prova/` (`casi.json`, `valuta.py`, `esegui.py`).
- **Configurazione**: `agente/config/alimenti.json` (21 voci) e `agente/config/ripartizione.json` (modelli di colazione, opzioni degli spuntini, porzioni per pasto, consigli, composizione corporea con le fonti).
- **Dipendenze**: `fpdf2`, nuova, fuori dallo stack del corso: serve l'accordo del gruppo. Va aggiunta a `agente/requirements.txt` e richiede di ricostruire l'immagine.
- **Contratti**: `docs/contratti.md`, contratto 2, campo `allegato`. Il backend e il frontend di `app/` vanno adeguati dal loro proprietario.
- **Test**: `test_scheda.py` (riscrittura sul formato nuovo, con l'invariante del controllo dei valori), `test_calcolo.py`, `test_server_scheda.py`, `test_turno.py`, `test_api.py`, più il nuovo `test_piano_pdf.py`.
- **Documentazione**: `docs/agente.md` (D27 e diario), `agente/README.md`, `README.md`.
- **Rischi**:
  - quattro giorni alla consegna: il PDF è isolato e può saltare senza bloccare il piano in chat;
  - il controllo dei valori sui grammi vicini alle parole dei nutrienti: da qui la regola «una quantità per riga, prima del nome»;
  - le fasce di massa grassa sono linee guida ACE, non soglie cliniche, e il piano lo dice.
