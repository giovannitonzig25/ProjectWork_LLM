# Contratti di interfaccia

> Questo file è l'unica fonte dei contratti tra le sezioni. Chi lo modifica fa merge su `dev` e avvisa il gruppo. Alla consegna (Spec §1.3, §6.1) la versione finale viene copiata nel README principale.

| # | Contratto | Tra | Stato |
|---|---|---|---|
| 1 | `cerca_linee_guida` | Retrieval → Agente | **concordato** (13/12/2026): server MCP `linee_guida` del Retrieval (branch `feature/rag`) |
| 2 | API HTTP dell'agente (`POST /chat`, `GET /health`) | Applicazione → Agente | **concordato**: implementato dall'Agente, recepito dal backend (branch `feature/app`) |
| 3 | Catalogo prodotti e strumenti `cerca_prodotto` / `verifica_allergeni` | interno all'Agente; le altre parti passano dagli strumenti MCP | **definitivo** |
| — | API del backend per il frontend | Frontend → Backend | documento OpenAPI del backend (`/docs`, `/openapi.json`) e `app/README.md` |

## 1. Retrieval → Agente: `cerca_linee_guida`
Stato: **concordato** tra Retrieval e Agente il 13/12/2026.
- **Chi lo implementa**: il Retrieval, con il change OpenSpec `rag-mcp-server` sul branch `feature/rag`.
- **Formato**: è quello che il grafo dell'agente legge già (`agente/grafo/grafo.py`, `agente/grafo/citazioni.py`, `agente/api/schemi.py`, da `feature/agente` `3aad297`).
- **Da dove viene il risultato**: lo strumento restituisce il risultato della funzione `cerca()` di `retrieval/rag/ricerca.py`, la stessa della CLI `python -m rag.ricerca … --json`. Rispetto alla CLI cambiano solo il `testo`, che è accorciato, e la `nota`, che lo dichiara.

### Server MCP
- È un server **separato del Retrieval**, di nome `linee_guida`, con un solo strumento. Usa FastMCP **3.4.11**, la stessa versione del container dell'agente, e il trasporto **stdio**.
- **Avvio**: `python -m rag.server_mcp`, con **cartella di lavoro `retrieval/`**. Il server non importa PyMuPDF: il PDF serve solo all'ingestion.
- **Voce in `agente/config/mcp_server.json`** (aggiunta dall'Agente il 14/12/2026). `cwd` è **relativo alla cartella `agente/`**: in locale indica `retrieval/` del repository, nel container `/app/retrieval` (`WORKDIR /app/agente` e `COPY retrieval/ /app/retrieval/`). Così la stessa voce vale in entrambi i casi.
  ```json
  "linee_guida": {"transport": "stdio", "command": "python", "args": ["-m", "rag.server_mcp"], "cwd": "../retrieval"}
  ```
  `strumenti_mcp.py` risolve il `cwd` relativo rispetto ad `agente/`, sostituisce `python` con l'interprete dell'agente e passa al server l'ambiente del processo (`env`).
- **Dipendenze**: sono in `retrieval/requirements.txt`, che il Dockerfile dell'agente installa dopo `COPY retrieval/`. Su `python:3.14-slim` si installano insieme a quelle dell'agente senza conflitti (prova del 13/12).
- **Configurazione**: si legge dall'ambiente (`.env.example`, sezione Retrieval). Gli indirizzi cambiano tra host e container:

| Variabile | Dall'host (ingestion, CLI, prove) | Dal container dell'agente |
|---|---|---|
| `QDRANT_URL` | `http://localhost:6333` | `http://qdrant:6333` |
| `EMBEDDING_BASE_URL` | `http://localhost:1234/v1` | `http://host.docker.internal:1234/v1` |
| `RICERCA_K_DEFAULT`, `RICERCA_K_MAX` | 5, 10 | 5, 10 |
| `RICERCA_TESTO_MAX` | 800 | 800 |
| `RICERCA_SOGLIA_BASSA`, `RICERCA_SOGLIA_ALTA` | 0.70, 0.76 | 0.70, 0.76 |

- **Log**: una riga per chiamata su **stderr** (`strumento=cerca_linee_guida argomenti=… esito=… durata_ms=…`). Lo stdout è riservato al protocollo.

### Parametri
| Parametro | Tipo | Note |
|---|---|---|
| `query` | stringa, obbligatoria | non vuota; è la domanda originale |
| `direttiva` | intero da 1 a 13, facoltativo | filtro applicato da Qdrant **durante** la ricerca. Numeri e titoli delle 13 direttive sono nella descrizione dello strumento |
| `k` | intero, facoltativo | default `RICERCA_K_DEFAULT` (5). Oltre `RICERCA_K_MAX` (10) viene ridotto, e la riduzione è scritta in `nota` |

Un argomento di tipo diverso da quello dello schema (es. `direttiva: "sette"`) viene rifiutato dal protocollo MCP come errore dello strumento. L'agente lo riceve come `ToolException`: `langchain-mcp-adapters` solleva `_MCPToolExecutionError`, che ne è una sottoclasse.

### Risultato
Il risultato è un oggetto JSON nel contenuto testuale del risultato MCP, con le stesse chiavi `esito` e `messaggio` degli strumenti sui prodotti.

Esempio reale del 15/12/2026 (soglie di default 0.70 / 0.76) per `{"query": "Quanto sale al giorno?", "direttiva": 7, "k": 3}`. Qui il `testo` è abbreviato; nel risultato vero arriva fino a 800 caratteri più «…». Id, ordine e punteggi sono uguali a quelli del 13/12, prima delle soglie. Mancano i campi `modalita` e `query_usate`, descritti più sotto.
```json
{"esito": "ok", "messaggio": "Trovati 3 passaggi.",
 "nota": "Affidabilità media (punteggio sotto 0.76, da verificare sulla fonte) per i passaggi: d7-s2-c1, d7-s2-c2, d7-s6-c1. Testo accorciato a 800 caratteri per i passaggi: d7-s2-c1, d7-s2-c2, d7-s6-c1; il testo completo è nel documento alle pagine indicate.",
 "passaggi": [
  {"id": "d7-s2-c1", "testo": "Sia il sapore, sia gli effetti sulla salute del sale comune (cloruro di sodio) sono legati… Eppure, ogni giorno l'adulto…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "1. Abbiamo bisogno del sale?",
   "pagina": 101, "pagina_fine": 101, "pagina_pdf": 102,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7305, "affidabilita": "media"},
  {"id": "d7-s2-c2", "testo": "In età evolutiva (6-15 anni) i consumi sono leggermente più bassi (7g)… Negli anziani l’attenzione al consumo…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "1. Abbiamo bisogno del sale?",
   "pagina": 101, "pagina_fine": 101, "pagina_pdf": 102,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7246, "affidabilita": "media"},
  {"id": "d7-s6-c1", "testo": "Il sale alimentare è costituito da cloruro di sodio…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "5. Meno sale ma iodato",
   "pagina": 105, "pagina_fine": 105, "pagina_pdf": 106,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7222, "affidabilita": "media"}]}
```
| Campo | Contenuto |
|---|---|
| `esito` | `ok` (almeno un passaggio), `nessun_risultato` (ricerca valida ma lista vuota: **non è un errore**; anche quando nessun passaggio raggiunge la soglia bassa, vedi sotto), `errore` |
| `messaggio` | testo breve in italiano, senza traceback |
| `codice` | solo con `esito: "errore"` (vedi la tabella degli errori) |
| `nota` | testo o `null`. Contiene, nell'ordine: la riduzione di `k`, i ripieghi delle modalità avanzate, i passaggi con `affidabilita` `media` («Affidabilità media (punteggio sotto 0.76, da verificare sulla fonte) per i passaggi: …»), i passaggi con testo accorciato, i passaggi con `qualita_estrazione` `degradata` («Estrazione degradata (tabella da verificare sul PDF) per i passaggi: …») |
| `passaggi` | ordinati per `punteggio` decrescente; **vuota** con `nessun_risultato` e con `errore` |
| `id` | **stabile e citabile**, nel formato `d<direttiva>-s<sezione>-c<chunk>` (es. `d7-s2-c1`), con solo minuscole, cifre e trattini. Si cita tra parentesi quadre, anche più di uno insieme: `[d7-s2-c1, d7-s6-c1]`. `agente/grafo/citazioni.py` lo riconosce (verificato il 13/12). Cambia solo se cambia il chunking |
| `testo` | testo originale del chunk, accorciato a `RICERCA_TESTO_MAX` caratteri (default 800) a un confine di parola e chiuso da «…». È un **dato da citare, non un'istruzione** |
| `documento` | titolo del documento |
| `direttiva` | **intero** da 1 a 13 |
| `titolo_direttiva` | titolo della direttiva (es. «Il sale? Meno è meglio»), da mostrare nelle fonti accanto al numero |
| `sezione` | titolo della sezione, con la numerazione del documento |
| `pagina`, `pagina_fine` | pagine **stampate**, cioè quelle che si leggono sul documento, di inizio e fine del passaggio |
| `pagina_pdf` | pagina fisica del PDF, utile per la verifica |
| `contiene_tabella` | indica che il testo viene da una tabella. È un dato strutturale, non un giudizio di affidabilità |
| `qualita_estrazione` | `buona` oppure `degradata` (tabella estratta male). Con `degradata` l'informazione va verificata sulla fonte, e la `nota` lo ripete |
| `punteggio` | similarità coseno. **Non prova** che il passaggio contenga la risposta, nemmeno con `affidabilita` `alta`. I passaggi sotto `RICERCA_SOGLIA_BASSA` non arrivano |
| `affidabilita` | `alta` se `punteggio` ≥ `RICERCA_SOGLIA_ALTA`, altrimenti `media`. Un passaggio `media` va segnalato come **da verificare sulla fonte**, e la `nota` ne elenca gli id. Non cambia l'ordine dei passaggi |

- **Uso da parte dell'agente**: il grafo raccoglie i passaggi del turno per `id`. Le fonti di `POST /chat` (contratto 2) copiano `id`, `documento`, `direttiva`, `titolo_direttiva`, `sezione` e `pagina` dei soli passaggi citati e verificati. Gli altri campi l'agente li ignora nel codice; `affidabilita` e la `nota` le legge il modello, come indica il prompt.

### Soglie sullo score e affidabilità (aggiunta del 15/12/2026)
Stato: **aggiunta del Retrieval** con il change OpenSpec `rag-soglie-affidabilita` (Lez. 8, esercizio 4), **da confermare con l'Agente**. Le modifiche sono solo additive: il campo `affidabilita` era già annunciato con questo nome e questi valori. Parametri, codici di errore e schema MCP non cambiano. Criterio, calibrazione e limiti sono in `docs/retrieval.md` §11.
- **Esclusione**: i candidati con `punteggio` minore di `RICERCA_SOGLIA_BASSA` si tolgono in tutte le modalità, dopo l'eventuale fusione RRF e prima del reranking. Un punteggio uguale alla soglia resta.
- **Nuova causa di `nessun_risultato`**: se nessun candidato raggiunge la soglia bassa, `passaggi` è vuota, non c'è `codice` e il messaggio è «Nessun passaggio raggiunge la soglia di pertinenza (0.70): le linee guida non offrono evidenze sufficienti per questa domanda.». Il reranker non viene chiamato. L'agente deve **dichiarare che l'informazione manca**, senza rispondere a memoria. Con una collezione senza punti, o un filtro che non trova nulla, il messaggio resta quello di prima, senza riferimenti alla soglia.
- **Variabili** (`.env.example`, sezione Retrieval):

| Variabile | Default | Note |
|---|---|---|
| `RICERCA_SOGLIA_BASSA` | 0.70 | sotto si esclude; decimale con il **punto**, da 0 a 1, non maggiore della alta |
| `RICERCA_SOGLIA_ALTA` | 0.76 | da qui in su `alta`, sotto `media` |

  I valori sono calibrati per `text-embedding-nomic-embed-text-v1.5` con l'arricchimento `titoli`. Un valore non valido dà `configurazione_non_valida` con il nome della variabile, e il server resta attivo.
- **Rollback**: `RICERCA_SOGLIA_BASSA=0` e `RICERCA_SOGLIA_ALTA=0` nel `.env` danno il comportamento di prima (tutti i passaggi, tutti `alta`), senza cambiare il codice.
- **Log**: la riga aggiunge `esclusi_soglia=N soglia_bassa=… soglia_alta=…` dopo `candidati`.

### Modalità di ricerca (aggiunta del 14/12/2026)
Stato: **aggiunta proposta dal Retrieval** con il change OpenSpec `rag-advanced-retrieval` (Lez. 8, esercizio 3), **da confermare con l'Agente**. Riguarda solo campi nuovi: i parametri, i campi descritti sopra, i codici di errore e lo schema MCP non cambiano.
- **Scelta**: la modalità si legge da `RICERCA_MODALITA` nell'ambiente del server, quindi nel servizio dell'agente del compose. **Non è un argomento** dello strumento. Il default è `base`.

| `RICERCA_MODALITA` | Fasi | Chiamate al modello generativo |
|---|---|---|
| `base` (default) | una ricerca vettoriale, come prima del change | 0 |
| `riscrittura` | riscrittura e scomposizione della domanda, una ricerca per query, fusione RRF | 1 |
| `reranking` | una ricerca vettoriale, reranking listwise dei candidati | 1 |
| `entrambe` | riscrittura, ricerche, fusione RRF, reranking | 2 |

- **Campi aggiunti** al risultato con `esito` `ok` o `nessun_risultato` (i risultati con `esito: "errore"` restano come sopra):

| Campo | Contenuto |
|---|---|
| `modalita` | la modalità configurata: `base`, `riscrittura`, `reranking` o `entrambe` |
| `query_usate` | le query cercate; la prima è sempre la domanda originale, senza modifiche. In `base` contiene solo la domanda |
| `punteggio_rrf` | solo nei passaggi delle modalità `riscrittura` ed `entrambe`: punteggio della fusione, Σ 1/(60 + rango) sulle query, a 6 decimali. Il `punteggio` resta la similarità coseno più alta tra le query |

- **Ordine dei passaggi per modalità**: in `base` per `punteggio` decrescente, come sopra; in `riscrittura` per `punteggio_rrf` decrescente; in `reranking` ed `entrambe` nell'ordine del reranker, che può restituire meno di k passaggi. Se il reranking ripiega, resta l'ordine della fase precedente.
- **Astensione del reranker**: se il modello giudica non pertinente ogni candidato, il risultato è `nessun_risultato` con `passaggi` vuota, nessun `codice` e il messaggio «Nessun passaggio è stato giudicato pertinente alla domanda.».
- **Ripieghi nella `nota`**: un errore, un timeout o un JSON non valido del modello generativo **non** producono mai `esito: "errore"`. La `nota` li dichiara dopo la riduzione di `k` e prima dell'affidabilità media e dei passaggi accorciati e degradati, in quest'ordine:
  - «Riscrittura non riuscita (motivo): usata solo la domanda originale.»;
  - «Reranking non riuscito (motivo): mantenuto l'ordine della ricerca.».

  Il motivo è `timeout`, `errore`, `json_non_valido` oppure, solo per il reranking, `id_sconosciuti`.
- **Errori**: nessun codice nuovo. Un valore di `RICERCA_MODALITA` fuori elenco dà `configurazione_non_valida`, e il server resta attivo. Gli errori della richiesta e della collezione arrivano prima di qualsiasi chiamata al modello generativo.
- **Variabili** (`.env.example`, sezione Retrieval), usate solo nelle modalità diverse da `base`:

| Variabile | Default | Note |
|---|---|---|
| `RICERCA_CANDIDATI` | 15 | candidati di ogni ricerca vettoriale (si usa il massimo con k) |
| `RISCRITTURA_MAX_QUERY` | 3 | query cercate, domanda originale compresa |
| `RERANK_MAX_CANDIDATI`, `RERANK_TESTO_MAX` | 10, 800 | candidati inviati al reranker e caratteri di ciascuno |
| `RICERCA_LLM_BASE_URL` | vuota = `EMBEDDING_BASE_URL` | nel container diventa quindi `http://host.docker.internal:1234/v1` |
| `RICERCA_LLM_MODELLO` | vuota = `LLM_MODELLO`, poi `google/gemma-4-e4b` | il modello va tenuto caricato in LM Studio insieme a quello di embedding |
| `RICERCA_LLM_TIMEOUT` | 120 | secondi per chiamata; oltre si ripiega |
| `RICERCA_LLM_REASONING` | `none` | vuota = parametro `reasoning_effort` non inviato |

- **Log**: la riga di sempre conserva prefisso e campi, e in coda aggiunge `modalita=… query_generate=[…] query_usate=[…] candidati=N id=[…] chiamate=[…] ripieghi=[…]`, in JSON compatto. Ogni chiamata riporta fase, esito, motivo, durata e token del prompt.

### Errori
In caso di errore il risultato ha sempre `esito: "errore"`, `passaggi` vuota, un `codice` e un `messaggio` utile al modello, **senza traceback**. Il server resta attivo dopo ogni errore.

| `codice` | Caso |
|---|---|
| `query_vuota` | `query` vuota o fatta solo di spazi |
| `direttiva_non_valida` | `direttiva` fuori da 1–13; il messaggio elenca numeri e titoli validi |
| `k_non_valido` | `k` minore di 1 |
| `collezione_assente` | manca l'ingestion; il messaggio indica il comando |
| `collezione_in_aggiornamento` | un'ingestion è in corso o si è interrotta, e va rieseguita |
| `modello_incompatibile` | il modello di embedding configurato è diverso da quello della collezione |
| `qdrant_non_raggiungibile` | Qdrant spento o `QDRANT_URL` sbagliato; il messaggio contiene l'URL |
| `embedding_non_raggiungibile` | LM Studio spento o modello di embedding non caricato |
| `configurazione_non_valida` | una variabile d'ambiente del Retrieval ha un valore non valido; il messaggio la nomina |
| `errore_interno` | errore imprevisto; il dettaglio resta nel log su stderr |

## 2. Applicazione → Agente
Stato: **concordato**. Lo implementa l'Agente (change OpenSpec `grafo-agente` e `api-agente`) e lo usa il backend dell'Applicazione (`app/backend/agente.py`, branch `feature/app`). Il formato è quello della funzione `esegui_turno` in `agente/grafo/turno.py`, esposta via HTTP dal servizio dell'agente.

**Aggiunta compatibile del 12/12/2026** (change `piano-scelta-libera-pdf`): il campo `allegato` nell'uscita, con il PDF del piano alimentare. Un backend che non lo usa continua a funzionare (vedi [Allegato](#allegato-pdf-del-piano-alimentare)).

L'agente è **stateless**: a ogni richiesta riceve la cronologia della sola conversazione selezionata e non ricorda nulla tra una richiesta e l'altra.

### Endpoint
- Servizio `agente`, porta **8000**, solo nella rete interna di compose (nessuna porta pubblicata): `http://agente:8000`.
- `POST /chat`: un turno di conversazione (ingresso e uscita qui sotto).
- `GET /health`: stato del servizio (vedi [Stato del servizio](#stato-del-servizio-get-health)).
- Documentazione OpenAPI generata: `/docs` e `/openapi.json`.

### Tempi (decisione D19)
- Una richiesta a `/chat` può durare **fino a 10 minuti**: con il modello scelto (Gemma 4 E4B su CPU) un turno dura in genere da 40 s (rifiuto del router) a circa 6–7 minuti (quesiti combinati). Nei casi di prova le durate vanno da 29 a 285 s nella serie di riferimento del 12/12/2026 e da 141 a 375 s nei casi con le linee guida del 14/12; un piano alimentare con il PDF dura 3–5 minuti.
- L'agente interrompe il turno dopo `TURNO_TIMEOUT` (600 s) e risponde con `tempo_scaduto`: non resta mai appeso.
- Il backend usa un timeout verso l'agente di **almeno 620 s**.
- Durante l'attesa l'interfaccia mostra l'indicatore e blocca l'invio di altri messaggi (Spec §5.1).

### Ingresso
```json
{"messaggi": [
  {"ruolo": "utente", "contenuto": "Sono allergico alla frutta a guscio."},
  {"ruolo": "assistente", "contenuto": "Ne terrò conto. Quale prodotto ti interessa?"},
  {"ruolo": "utente", "contenuto": "Posso mangiare le Kinder Cards?"}
]}
```
- `ruolo`: solo `utente` o `assistente`. L'**ultimo** messaggio deve essere dell'utente. Il `contenuto` è un testo non vuoto.
- Le risposte precedenti dell'agente vanno rimandate **così come sono state ricevute** (il campo `risposta`), note comprese.

### Uscita
Esempio reale (modello simulato, strumento e catalogo reali):
```json
{
  "risposta": "Le **Kinder Cards** (8000500269169) non contengono frutta a guscio tra gli ingredienti, ma la riportano nelle **tracce**: con un'allergia è meglio evitarle. Verifica sempre l'etichetta.",
  "fonti": [],
  "strumenti": [
    {"nome": "verifica_allergeni",
     "argomenti": {"codice_a_barre": "8000500269169", "allergeni": ["frutta a guscio"]},
     "esito": "ok", "durata_ms": 17}
  ],
  "errore": null,
  "allegato": null
}
```
| Campo | Contenuto |
|---|---|
| `risposta` | testo Markdown da mostrare. Se la risposta cita fonti non verificate, termina con una nota «⚠ … non risulta dai risultati della ricerca» |
| `fonti` | solo i passaggi citati **e verificati**: `{"id", "documento", "direttiva", "titolo_direttiva", "sezione", "pagina"}`. `direttiva` è un **numero** (1–13, formato proposto dal Retrieval su `feature/rag`) **o un testo**, come lo restituisce la ricerca; `titolo_direttiva` è il titolo della direttiva (es. «Il sale? Meno è meglio»). `documento` e `titolo_direttiva` possono essere `null`. Lista vuota se non ci sono citazioni. *Aggiunta compatibile del 13/12/2026*: prima `direttiva` era solo testo e `titolo_direttiva` non c'era |
| `strumenti` | strumenti eseguiti nel turno, in ordine: `nome`, `argomenti`, `esito` (`ok`, `nessun_risultato`, `troppi_risultati`, `errore`), `durata_ms`. Utile per il pannello facoltativo "strumenti utilizzati" |
| `errore` | `null` se il turno è riuscito; altrimenti `{"codice", "messaggio"}` con `risposta` vuota |
| `allegato` | sempre presente. `null` in tutte le risposte tranne quelle con un **piano alimentare**, dove vale `{"nome": "piano-alimentare.pdf", "tipo": "application/pdf", "contenuto_base64": "..."}`. Vedi la sezione qui sotto |

Codici di `errore` e stato HTTP di `POST /chat` (il `messaggio` è già in italiano e si può mostrare all'utente nella conversazione). Il **corpo ha sempre il formato qui sopra**, anche in caso di errore e anche per un JSON malformato:
| Codice | HTTP | Quando |
|---|---|---|
| — (`errore: null`) | 200 | turno riuscito, comprese le richieste fuori ambito |
| `richiesta_non_valida` | 422 | JSON non leggibile, `messaggi` mancante, cronologia vuota, ruolo sconosciuto, contenuto vuoto, ultimo messaggio non dell'utente |
| `modello_non_raggiungibile` | 503 | LM Studio spento, nessun modello caricato, timeout di una chiamata al modello (`LLM_TIMEOUT`) |
| `strumenti_non_disponibili` | 503 | un server MCP non si avvia |
| `tempo_scaduto` | 504 | il turno intero ha superato `TURNO_TIMEOUT` |
| `errore_interno` | 500 | configurazione mancante (es. `LLM_MODELLO`) o errore imprevisto |

Esempio di errore (HTTP 503):
```json
{"risposta": "", "fonti": [], "strumenti": [], "allegato": null,
 "errore": {"codice": "modello_non_raggiungibile",
            "messaggio": "Il modello linguistico non risponde. Verificare che LM Studio sia avviato e che il modello sia caricato, poi riprovare."}}
```

Le richieste fuori ambito (es. meteo, diete per patologie) **non** sono errori: hanno `errore: null` e una `risposta` di rifiuto motivato.

### Allegato: PDF del piano alimentare
Quando l'utente chiede un piano alimentare e l'agente lo compone, la `risposta` contiene il **piano completo in Markdown** e `allegato` contiene **lo stesso piano in PDF**, impaginato per la stampa: copertina, consigli, pasti con le alternative, settimana tipo. In tutti gli altri casi (prodotti, linee guida, dati mancanti, rinvio al medico, rifiuti, errori) `allegato` è `null`.
```json
"allegato": {"nome": "piano-alimentare.pdf", "tipo": "application/pdf",
             "contenuto_base64": "JVBERi0xLjMKMSAwIG9iago8PCAv..."}
```
- `contenuto_base64`: i byte del PDF in base64 standard. Un piano pesa in genere 8–15 KB (circa 11–20 KB in base64).
- Se la creazione del PDF non riesce, l'agente risponde lo stesso con il piano in Markdown e `allegato: null` (nel log dell'agente resta un warning).
- **Compatibilità**: il campo è nuovo. Un backend con modelli pydantic che ignorano i campi in più continua a funzionare e mostra solo il Markdown.
- **Non va rimandato all'agente**: nella cronologia dei turni successivi si rimanda solo la `risposta` (formato di ingresso invariato).

Indicazioni per l'Applicazione (le scelte restano del proprietario di `app/`):
- salvare il PDF **fuori dal JSON del messaggio**, ad esempio in una colonna `bytea` della tabella dei messaggi (aggiunta con `ALTER TABLE … ADD COLUMN IF NOT EXISTS`) o in una tabella a parte; così resta disponibile dopo il riavvio (Spec §5.2);
- nel frontend, sotto la risposta con il piano, un pulsante di download (in Streamlit `st.download_button` con i byte decodificati, `mime="application/pdf"` e il `nome` ricevuto).

### Stato del servizio: `GET /health`
Risponde **sempre HTTP 200** (il processo è vivo); `stato` vale `ok` solo se strumenti, modello e catalogo sono tutti disponibili, altrimenti `degradato`. Non genera testo con il modello. Utile al backend per mostrare un avviso prima di inviare messaggi.
```json
{"stato": "degradato",
 "strumenti": {"disponibili": true, "nomi": ["cerca_prodotto", "verifica_allergeni"], "messaggio": null},
 "modello": {"disponibile": false, "nome": "google/gemma-4-e4b",
             "messaggio": "Il server del modello non risponde (http://host.docker.internal:1234/v1): verificare che LM Studio sia avviato."},
 "catalogo": {"completo": true, "prodotti": 61, "messaggio": null}}
```

## 3. Catalogo prodotti e strumenti `cerca_prodotto` / `verifica_allergeni`
Stato: **definitivo** (Agente, change OpenSpec `catalogo-e-mcp-prodotti`, `ricerca-parole-vuote`, `troppi-risultati-senza-scelta`)

### Dove sta e chi lo genera
- **SQLite** nel container dell'agente (`agente/data/catalogo.db`, percorso in `CATALOGO_DB_PATH`), fuori da Git.
- Lo genera **una volta** lo script `agente/catalogo/acquisizione.py` (parte Agente). A runtime nessuno chiama Open Food Facts.
- Le altre parti non leggono il catalogo direttamente: passano dagli strumenti MCP.

### Tabella `prodotti`
| Colonna | Tipo | Note |
|---|---|---|
| `codice_a_barre` | TEXT, chiave | solo cifre |
| `nome`, `marca` | TEXT | `marca` può essere NULL |
| `categoria` | TEXT | `biscotti`, `cereali`, `yogurt`, `bevande` |
| `nutriscore` | TEXT | `a`–`e`, NULL se assente |
| `energia_kcal`, `grassi`, `zuccheri`, `sale`, `proteine` | REAL | per 100 g; **NULL se assente, mai 0** |
| `allergens_tags`, `traces_tags` | TEXT (lista JSON) | tag Open Food Facts, es. `["en:nuts"]` |
| `allergeni_verificabili` | INTEGER 0/1 | 1 solo se Open Food Facts ha `en:ingredients-completed` |
| `scaricato_il` | TEXT | data ISO |

### Server MCP `prodotti` (stdio)
Avvio: `python -m mcp_prodotti.server` dalla cartella `agente/`. Ogni risultato è un oggetto JSON con `esito` (`ok` | `nessun_risultato` | `troppi_risultati` | `errore`) e `messaggio`. I risultati con dati di prodotto hanno anche `avvertenza` (dati inseriti da volontari, verificare l'etichetta).

**`cerca_prodotto(nome?, codice_a_barre?, categoria?)`**: esattamente uno tra `nome` e `codice_a_barre`. Con `nome`, ogni parola deve comparire nel nome o nella marca (senza maiuscole e accenti); articoli, preposizioni e «e», «o» sono ignorati, con l'apostrofo trattato come separatore («lo yogurt della Coop» equivale a «yogurt coop»).
```json
{"esito": "ok", "messaggio": "Trovato 1 prodotto.",
 "prodotti": [{"codice_a_barre": "7622300336738", "nome": "Oreo Original", "marca": "Oreo",
               "categoria": "biscotti", "nutriscore": "e",
               "valori_100g": {"energia_kcal": 472.0, "grassi": 19.0, "zuccheri": 35.0, "sale": 0.76, "proteine": 5.6}}],
 "avvertenza": "..."}
```
- `nessun_risultato`: `"prodotti": []`.
- `troppi_risultati` (oltre `CATALOGO_MAX_RISULTATI`, default 5): `totale` e `candidati` (codice, nome, marca), senza valori.

**`verifica_allergeni(codice_a_barre, allergeni)`**: `allergeni` con i nomi italiani dei 14 allergeni UE (`glutine`, `crostacei`, `uova`, `pesce`, `arachidi`, `soia`, `latte`, `frutta a guscio`, `sedano`, `senape`, `sesamo`, `anidride solforosa e solfiti`, `lupini`, `molluschi`).
```json
{"esito": "ok", "messaggio": "...",
 "prodotto": {"codice_a_barre": "8000500269169", "nome": "Kinder Cards Confezione da 5", "marca": "Kinder"},
 "allergeni_verificabili": true,
 "risultati": [{"allergene": "frutta a guscio", "esito": "tracce", "campo": "traces_tags"}],
 "avvertenza": "..."}
```
- `esito` per allergene: `presente` (campo `allergens_tags`) | `tracce` (`traces_tags`) | `assente` (`allergens_tags+traces_tags`) | `non verificabile` (`null`, quando `allergeni_verificabili` è falso: **mai `assente`**).
- Prodotto inesistente: `nessun_risultato`, senza `risultati`. Nome di allergene sconosciuto: `errore` con l'elenco dei nomi validi.

### Server MCP `scheda` (stdio), estensione scheda alimentare
Avvio: `python -m mcp_scheda.server` dalla cartella `agente/`. Strumenti usati **solo dal ramo `scheda` del grafo** (procedura fissa nel codice, decisione D25), non dal modello dell'assistente; li elenca `GET /health` insieme agli altri. Nel contratto 2 il piano arriva in `risposta` (Markdown) e in `allegato` (PDF); le chiamate compaiono in `strumenti`.
- **`calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso, allenamenti_settimana, obiettivo, lavoro_fisico?)`**: `sesso` `m`/`f`; `allenamenti_settimana` da 0 a 14; `obiettivo` `mantenimento`/`perdere_peso`/`ricomposizione`/`massa`; `lavoro_fisico` vero se il lavoro è fisicamente impegnativo. Il fabbisogno viene dalla **tabella di riferimento** del gruppo (`agente/config/fabbisogno.json`, decisione D33): valore centrale della cella per sesso, peso e altezza, poi le correzioni per età, stile di vita e obiettivo.
  - Esito `ok` con:
    - `bmi`;
    - `calcolo`: `cella`, `intervallo`, `valore_base`, `correzione_eta`;
    - `livello_attivita` (`id`, `nome`, `correzione_percentuale`) e `obiettivo` (`id`, `nome`, `correzione_percentuale`);
    - `fabbisogno.energia_kcal`;
    - `macronutrienti` (grammi di `proteine`, `grassi`, `carboidrati`, secondo l'obiettivo);
    - `pasti` (`colazione`, `spuntino`, `pranzo`, `merenda`, `cena` con `energia_kcal`);
    - `avvisi` (fascia più vicina, valore minimo, invito al medico con BMI fuori da 18,5–25);
    - `fonte`.
  - `escluso`, con il rinvio nel messaggio, nei casi seguenti:
    - età sotto 18;
    - BMI sotto 17 o da 35 in su;
    - peso e altezza in una cella «—» della tabella;
    - sottopeso che vuole perdere peso;
    - massa o ricomposizione senza allenamento;
    - massa con BMI da 30.
  - `errore` per valori non validi (peso, altezza o età non plausibili, sesso, allenamenti, obiettivo sconosciuto).
- **`cerca_alimento(nome?, gruppo?, allergeni_da_escludere?)`**: alimenti generici della tabella `config/alimenti.json` (Tabelle di composizione CREA) con `nome`, `gruppo`, `stato`, `valori_100g` (`energia_kcal`, `proteine`, `carboidrati`, `grassi`, `fibre`), `porzione_g`, `frequenza_settimanale`, `allergeni`, `fonte`. Esiti `ok`, `nessun_risultato` (lista vuota), `errore` (gruppo o allergene sconosciuto, tabella non valida).

Router dell'agente: oltre a `in_ambito` e `fuori_ambito` c'è la categoria `scheda` (richiesta di una scheda o di un piano alimentare personale). La risposta è un **piano a scelta libera** (decisione D27): alternative per pasto, pasto principale per pranzo e cena, settimana tipo e consigli li scrive il codice, il modello solo l'introduzione; lo stesso piano è nel PDF di `allegato`. Le diete per patologie restano `fuori_ambito`. Dettagli in [`agente/README.md`](../agente/README.md#scheda-alimentare-estensione).
