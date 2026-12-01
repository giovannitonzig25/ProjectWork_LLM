# Agente e strumenti — `agente/`

Stato attuale:
- catalogo prodotti locale e server MCP `prodotti` (change OpenSpec `catalogo-e-mcp-prodotti`);
- grafo LangGraph dell'agente con router, strumenti MCP e controllo delle citazioni (change `grafo-agente`).

L'endpoint HTTP arriverà nel change `api-agente`. Diario e decisioni: [`docs/agente.md`](../docs/agente.md).

Formati: `docs/contratti.md`, contratto 2 (ingresso e uscita di un turno) e contratto 3 (catalogo e strumenti).

## Struttura
| Percorso | Contenuto |
|---|---|
| `catalogo/db.py` | schema SQLite e query sul catalogo |
| `catalogo/acquisizione.py` | script una tantum che scarica il catalogo da Open Food Facts |
| `catalogo/codici_extra.txt` | codici a barre aggiunti a mano per i casi di prova |
| `mcp_prodotti/allergeni.py` | 14 allergeni UE → tag Open Food Facts, verifica deterministica |
| `mcp_prodotti/strumenti.py` | logica di `cerca_prodotto` e `verifica_allergeni` |
| `mcp_prodotti/server.py` | server MCP `prodotti` (fastmcp, stdio) con log delle chiamate |
| `grafo/grafo.py` | grafo LangGraph: router → modello ⇄ strumenti → controllo finale |
| `grafo/turno.py` | `esegui_turno(cronologia)`: un turno nel formato del contratto 2 |
| `grafo/prompt.py` | system prompt dell'agente e del router, testi di rifiuto e di limite |
| `grafo/citazioni.py` | controllo deterministico delle citazioni `[id]` e fonti verificate |
| `grafo/strumenti_mcp.py` | sessioni MCP e caricamento degli strumenti dai server configurati |
| `grafo/configurazione.py` | lettura delle variabili d'ambiente |
| `grafo/prova.py` | prova manuale con LM Studio |
| `config/ambito.txt` | cosa è in ambito e cosa no (letto dal router) |
| `config/mcp_server.json` | server MCP da avviare (oggi `prodotti`; qui si aggiungerà quello del Retrieval) |
| `tests/` | test senza rete e senza servizi |
| `data/catalogo.db` | il catalogo generato (fuori da Git) |

## Prerequisiti
- Python 3.12 o successivo (sviluppato con 3.14).
- Tutti i comandi si lanciano **dalla cartella `agente/`**.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Configurazione
Variabili d'ambiente, descritte in `.env.example` nella root:

| Variabile | Default | Uso |
|---|---|---|
| `CATALOGO_DB_PATH` | `data/catalogo.db` | file del catalogo |
| `OFF_USER_AGENT` | nessuno, **obbligatoria** per lo script | User-Agent per Open Food Facts, nella forma `NomeApp/Versione (contatto)` |
| `OFF_MARGINE_SECONDI` | `1` | margine aggiunto agli intervalli minimi (6 s ricerche, 4 s prodotti) |
| `OFF_MAX_TENTATIVI` | `3` | tentativi per richiesta su HTTP 429/503 |
| `CATALOGO_PRODOTTI_PER_CATEGORIA` | `15` | prodotti da scaricare per categoria |
| `CATALOGO_MAX_RISULTATI` | `5` | oltre questa soglia `cerca_prodotto` chiede di precisare |
| `LLM_MODELLO` | nessuno, **obbligatoria** per l'agente | nome del modello caricato in LM Studio |
| `LLM_BASE_URL` | `http://localhost:1234/v1` | server del modello (nel container: `http://host.docker.internal:1234/v1`) |
| `LLM_API_KEY` | `lm-studio` | richiesta dal client, LM Studio non la verifica |
| `LLM_TEMPERATURA` | `0` | temperatura del modello |
| `LLM_TIMEOUT` | `120` | secondi di attesa massima per una risposta |
| `LLM_REASONING` | vuoto | `reasoning_effort` del modello dell'agente; vuoto = non inviato (ragionamento attivo, configurazione scelta per E4B); `none` lo spegne: più veloce ma peggiore con gli strumenti |
| `LLM_REASONING_ROUTER` | come `LLM_REASONING` | `reasoning_effort` del solo router |
| `MAX_PASSI` | `5` | esecuzioni massime del nodo strumenti per turno |
| `MCP_CONFIG`, `AMBITO_PATH` | `config/mcp_server.json`, `config/ambito.txt` | file di configurazione |
| `NOME_STRUMENTO_RICERCA` | `cerca_linee_guida` | strumento i cui passaggi servono a verificare le citazioni |

## Generare il catalogo (una sola volta)
```bash
# PowerShell: $env:OFF_USER_AGENT = "ProjectWorkLLM-TracciaC/0.1 (progetto didattico ITS)"
export OFF_USER_AGENT="ProjectWorkLLM-TracciaC/0.1 (progetto didattico ITS)"
python -m catalogo.acquisizione
```
- Scarica 15 prodotti per categoria (biscotti, cereali, yogurt, bevande) con una ricerca per categoria, poi i codici di `codici_extra.txt`.
- **Il limite di Open Food Facts vale per IP ed è condiviso da tutta l'aula**: lanciatelo una volta e, se serve, passatevi il file `data/catalogo.db`.
- Se il catalogo è già completo lo script esce **senza richieste**. Se si interrompe (es. HTTP 503, frequente sulla ricerca), i prodotti salvati restano: rilanciandolo riprende dalle categorie mancanti.
- `--aggiorna` riscarica tutto senza creare duplicati.

## Avviare il server MCP
```bash
python -m mcp_prodotti.server
```
Il server parla MCP su stdin/stdout; i log (una riga per chiamata con strumento, argomenti, esito e durata) vanno su stderr. Normalmente lo avvia il client MCP dell'agente, non si lancia a mano.

## Provare l'agente con LM Studio
Modello scelto: **Gemma 4 E4B** (gara del 01/12/2026, vedi `docs/agente.md`). Avviare LM Studio e il suo server (porta 1234), poi caricare il modello con contesto ridotto:
```bash
lms load google/gemma-4-e4b --context-length 8192
# PowerShell: $env:LLM_MODELLO = "google/gemma-4-e4b"
export LLM_MODELLO="google/gemma-4-e4b"
python -m grafo.prova "Che Nutri-Score ha l'Oreo Original?"
python -m grafo.prova "Sono allergico alla frutta a guscio." "Posso mangiare le Kinder Cards?"
```
Ogni argomento è un turno della stessa conversazione. Stampa risposta, fonti e strumenti usati; i log (router, strumenti, citazioni) vanno su stderr, `-q` li nasconde.

Senza modello lo script non si blocca: stampa `ERRORE [modello_non_raggiungibile]` con un messaggio comprensibile (LM Studio spento, oppure acceso senza modello caricato).

## Test
```bash
python -m pytest
```
Usano un catalogo di prova costruito nei test, `httpx.MockTransport` al posto di Open Food Facts, il client fastmcp in memoria e un **modello finto** con risposte programmate (`tests/finti.py`): nessuna rete, nessun LM Studio. Alcuni test avviano il server `prodotti` reale via stdio, quindi la suite richiede circa 40 s.

## Prodotti del catalogo utili ai casi di prova
Catalogo scaricato il 30/11/2026. I dati di Open Food Facts cambiano: dopo un `--aggiorna` ricontrollare.

| Caso | Prodotto | Codice |
|---|---|---|
| Frutta a guscio negli ingredienti | Baiocchi Nocciola & Cacao (Mulino Bianco) | `8076809517706` |
| Frutta a guscio solo nelle tracce | Kinder Cards Confezione da 5 | `8000500269169` |
| Nessuna frutta a guscio (dati verificabili) | Oreo Original | `7622300336738` |
| Richiesta ambigua (troppe corrispondenze) | ricerca "coca cola": 7 prodotti | — |
| Nomi simili | "Yogurt" Fage / "Yogurt greco Total 0%" Fage | `5201054017135`, `5201054017616` |
| Dati allergeni non verificabili | **ancora da aggiungere** in `codici_extra.txt` | — |

## Limiti noti
- Alcuni prodotti hanno tag allergeni "sporchi" in Open Food Facts (es. `fr:Avoine`, `en:none`): sono ignorati, perché la verifica guarda solo i tag `en:` dei 14 allergeni UE.
- Il filtro per paese non esclude prodotti con nome straniero (es. "Céréales…", "Fromage blanc…"): sono prodotti venduti anche in Italia.
- Un `traces_tags` vuoto può voler dire "tracce non inserite": l'esito `assente` è relativo ai dati disponibili, e per questo ogni risultato raccomanda di verificare l'etichetta.
