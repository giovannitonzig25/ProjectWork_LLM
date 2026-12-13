# Contratti di interfaccia

> Questo file è l'unica fonte dei contratti tra le sezioni. Chi lo modifica fa merge su `dev` e avvisa il gruppo. Alla consegna (Spec §1.3, §6.1) la versione finale viene copiata nel README principale.

| # | Contratto | Tra | Stato |
|---|---|---|---|
| 1 | `cerca_linee_guida` | Retrieval → Agente | **proposta dell'Agente**, da confermare con il Retrieval |
| 2 | API HTTP dell'agente (`POST /chat`, `GET /health`) | Applicazione → Agente | **concordato**: implementato dall'Agente, recepito dal backend (branch `feature/app`) |
| 3 | Catalogo prodotti e strumenti `cerca_prodotto` / `verifica_allergeni` | interno all'Agente; le altre parti passano dagli strumenti MCP | **definitivo** |
| — | API del backend per il frontend | Frontend → Backend | documento OpenAPI del backend (`/docs`, `/openapi.json`) e `app/README.md` |

## 1. Retrieval → Agente: `cerca_linee_guida`
Stato: **proposta dell'Agente, da confermare con il Retrieval.** Il formato dei risultati è quello che il grafo dell'agente **già legge** (`agente/grafo/grafo.py`, `agente/grafo/citazioni.py`), più i requisiti di `CLAUDE.md` (sezione Retrieval). Il Retrieval può proporre modifiche: in quel caso si aggiorna questo file prima del codice.

### Server MCP
- Server **separato del Retrieval** (stdio, in `retrieval/`), avviato nel container dell'agente accanto al server `prodotti` (decisione D6 della parte Agente). Il client MCP dell'agente carica gli strumenti di entrambi.
- Per aggiungerlo basta una voce in `agente/config/mcp_server.json` con il comando di avvio, e una riga `COPY retrieval/` nel Dockerfile dell'agente (compito #10). Le dipendenze Python del server vanno nel `requirements.txt` del Retrieval, che il Dockerfile dell'agente installerà.
- Il server legge dalla configurazione (`.env`) l'indirizzo di Qdrant, il nome della collezione, il modello di embedding e le soglie. Nel container l'indirizzo di Qdrant è `http://qdrant:6333` e quello di LM Studio è `http://host.docker.internal:1234/v1`.

### Parametri
| Parametro | Tipo | Note |
|---|---|---|
| `query` | stringa, obbligatoria | non vuota |
| `direttiva` | stringa, facoltativa | filtro applicato **durante** la ricerca (filtro di Qdrant sul payload, non dopo); i valori validi sono elencati nella descrizione dello strumento |
| `k` | intero, facoltativo | numero di passaggi; ha un **massimo imposto dal codice**. Se viene ridotto, la riduzione è scritta in `nota` |

### Risultato
Un oggetto JSON, con le stesse chiavi `esito` e `messaggio` degli strumenti sui prodotti (contratto 3):
```json
{"esito": "ok", "messaggio": "Trovati 2 passaggi.", "nota": null,
 "passaggi": [
   {"id": "3.2",
    "documento": "Linee guida per una sana alimentazione (CREA, 2018)",
    "direttiva": "Più frutta e verdura",
    "sezione": "Quante porzioni al giorno",
    "pagina": 45,
    "testo": "…",
    "punteggio": 0.71,
    "affidabilita": "alta"}
 ]}
```
| Campo | Contenuto |
|---|---|
| `esito` | `ok` (almeno un passaggio), `nessun_risultato` (nessun passaggio sopra la soglia bassa), `errore` |
| `messaggio` | testo breve per il modello, in italiano |
| `nota` | facoltativa: ad esempio la riduzione di `k` |
| `passaggi` | lista; **vuota** con `nessun_risultato` e con `errore` |
| `id` | **stabile e citabile**: il modello lo copia tra parentesi quadre (`[3.2]`). Niente spazi, virgole o parentesi quadre, altrimenti il controllo delle citazioni non lo riconosce. Meglio corto: un modello piccolo copia male gli id lunghi |
| `documento` | titolo del documento (può essere `null`) |
| `direttiva`, `sezione`, `pagina` | metadati minimi (Spec §4.2); il backend li mostra sotto la risposta come fonti |
| `testo` | testo del passaggio, troncato a una lunghezza massima |
| `punteggio` | similarità coseno |
| `affidabilita` | `alta` (sopra la soglia alta) o `media` (tra le due soglie): con `media` l'agente dice che l'informazione va verificata sulla fonte |

- **Soglie** dalla configurazione, con 0,6 / 0,3 come punto di partenza (Lez. 8): sotto la soglia bassa il passaggio è escluso.
- **Uso da parte dell'agente**: il grafo raccoglie i passaggi di tutte le chiamate del turno, indicizzati per `id`. A fine turno ogni `[id]` citato nella risposta deve comparire tra questi; le fonti restituite all'Applicazione (`fonti` del contratto 2) sono `id`, `documento`, `direttiva`, `titolo_direttiva`, `sezione`, `pagina` dei soli passaggi citati e verificati, copiati come arrivano dalla ricerca.

### Errori
Sempre `esito: "errore"` con un `messaggio` utile al modello, **senza traceback**:
| Caso | Messaggio (indicativo) |
|---|---|
| `query` vuota | «La domanda è vuota: indicare cosa cercare nelle linee guida.» |
| `direttiva` inesistente | «Direttiva sconosciuta. Valori validi: …» (elenco completo) |
| collezione assente | «Le linee guida non sono indicizzate: eseguire l'ingestion.» |
| Qdrant o LM Studio non raggiungibili | «Il servizio di ricerca non è raggiungibile: riprovare più tardi.» |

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
- Una richiesta a `/chat` può durare **fino a 10 minuti**: con il modello scelto (Gemma 4 E4B su CPU) un turno dura in genere da 40 s (rifiuto del router) a circa 6–7 minuti (quesiti combinati). Nei casi di prova del 12/12/2026 (serie di riferimento) le durate vanno da 29 a 285 s; un piano alimentare con il PDF dura 3–5 minuti.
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
- **`calcola_fabbisogno(peso_kg, altezza_cm, eta, sesso, attivita, si_allena?, massa_grassa_percentuale?, massa_grassa_kg?, massa_magra_kg?)`**: `sesso` `m`/`f`, `attivita` `sedentaria`/`moderata`/`attiva`; i quattro parametri facoltativi descrivono la composizione corporea (D27).
  - Esito `ok` con `bmi`, `dispendio_a_riposo` (`energia_kcal` e `formula`: Mifflin-St Jeor, oppure Katch-McArdle con la composizione), `fabbisogno.energia_kcal`, `macronutrienti` (grammi di `proteine`, `grassi`, `carboidrati`), `pasti` (`colazione`, `spuntino`, `pranzo`, `merenda`, `cena` con `energia_kcal`), `avvisi`.
  - Con la composizione c'è anche `composizione`: `massa_grassa_percentuale`, `massa_magra_kg`, `origine` (`dichiarata`, oppure `stimata` con il default per chi si allena: 17% uomini, 24% donne, e un avviso).
  - `escluso`, con il rinvio al medico nel messaggio: età sotto 18; BMI sotto 18,5; BMI da 30 senza composizione; massa grassa da 25% (uomini) o da 32% (donne); composizione stimata con BMI da 35.
  - `errore` per valori non validi, compresa una massa grassa fuori da 3–60%.
- **`cerca_alimento(nome?, gruppo?, allergeni_da_escludere?)`**: alimenti generici della tabella `config/alimenti.json` (Tabelle di composizione CREA) con `nome`, `gruppo`, `stato`, `valori_100g` (`energia_kcal`, `proteine`, `carboidrati`, `grassi`, `fibre`), `porzione_g`, `frequenza_settimanale`, `allergeni`, `fonte`. Esiti `ok`, `nessun_risultato` (lista vuota), `errore` (gruppo o allergene sconosciuto, tabella non valida).

Router dell'agente: oltre a `in_ambito` e `fuori_ambito` c'è la categoria `scheda` (richiesta di una scheda o di un piano alimentare personale). La risposta è un **piano a scelta libera** (decisione D27): alternative per pasto, pasto principale per pranzo e cena, settimana tipo e consigli li scrive il codice, il modello solo l'introduzione; lo stesso piano è nel PDF di `allegato`. Le diete per patologie restano `fuori_ambito`. Dettagli in [`agente/README.md`](../agente/README.md#scheda-alimentare-estensione).
