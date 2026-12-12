# Agente e strumenti — `agente/`

Stato attuale:
- catalogo prodotti locale e server MCP `prodotti` (change OpenSpec `catalogo-e-mcp-prodotti`);
- grafo LangGraph dell'agente con router, strumenti MCP e controllo delle citazioni (change `grafo-agente`);
- servizio HTTP (`POST /chat`, `GET /health`) e container Docker (change `api-agente`);
- estensione **scheda alimentare**, oggi un **piano settimanale**: ramo `scheda` del grafo e server MCP `scheda` (change `scheda-alimentare` e `scheda-settimanale`, decisioni D25 e D26), vedi [Scheda alimentare](#scheda-alimentare-estensione).

Diario e decisioni: [`docs/agente.md`](../docs/agente.md).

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
| `mcp_scheda/calcolo.py` | fabbisogno, macronutrienti e kcal dei pasti (funzioni pure) |
| `mcp_scheda/alimenti.py` | tabella degli alimenti generici: validazione e ricerca |
| `mcp_scheda/strumenti.py`, `mcp_scheda/server.py` | server MCP `scheda`: `calcola_fabbisogno`, `cerca_alimento` |
| `grafo/grafo.py` | grafo LangGraph: router → modello ⇄ strumenti → controllo finale, più il ramo `scheda` |
| `grafo/scheda.py` | ramo `scheda`: profilo, controlli, calendario delle fonti proteiche, composizione dei 7 giorni con chiamate fisse, tabelle Markdown |
| `grafo/turno.py` | `esegui_turno(cronologia)`: un turno nel formato del contratto 2 |
| `grafo/prompt.py` | system prompt dell'agente e del router, testi di rifiuto e di limite |
| `grafo/citazioni.py` | controllo deterministico delle citazioni `[id]` e fonti verificate |
| `grafo/valori.py` | controllo deterministico dei valori numerici della risposta (D23) |
| `grafo/strumenti_mcp.py` | sessioni MCP e caricamento degli strumenti dai server configurati |
| `grafo/configurazione.py` | lettura delle variabili d'ambiente |
| `grafo/prova.py` | prova manuale con LM Studio |
| `api/app.py` | servizio FastAPI: `POST /chat`, `GET /health`, codici HTTP, log delle richieste |
| `api/sessioni.py` | sessioni MCP aperte all'avvio e condivise tra le richieste |
| `api/stato.py` | controlli di `/health` (modello, catalogo, stato complessivo) |
| `api/schemi.py` | schemi del contratto 2 per la documentazione OpenAPI |
| `api/avvio.py` | punto d'ingresso del container: catalogo, poi servizio |
| `Dockerfile`, `Dockerfile.dockerignore` | immagine dell'agente (contesto di build: la radice del repository) |
| `config/ambito.txt` | cosa è in ambito e cosa no (letto dal router) |
| `config/mcp_server.json` | server MCP da avviare (oggi `prodotti` e `scheda`; qui si aggiungerà quello del Retrieval) |
| `config/ripartizione.json` | parametri della scheda: livelli di attività, pasti, soglie, composizione, candidati del catalogo, settimana, frequenze delle fonti proteiche (Tabella 9.1), fonti |
| `config/alimenti.json` | tabella degli alimenti generici con i valori CREA per 100 g |
| `casi_di_prova/casi.json` | casi di prova della Spec §6.2 con le attese verificabili |
| `casi_di_prova/valuta.py`, `casi_di_prova/esegui.py` | esito calcolato dal codice e comando che esegue i casi |
| `casi_di_prova/risultati/` | tabelle Markdown e risposte complete (JSONL) delle esecuzioni |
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
| `LLM_TIMEOUT` | `300` | secondi di attesa massima per una singola chiamata al modello |
| `TURNO_TIMEOUT` | `600` | secondi massimi per un intero turno; superati, errore `tempo_scaduto` |
| `HEALTH_TIMEOUT` | `5` | secondi massimi per il controllo del modello in `/health` |
| `AGENTE_PORTA` | `8000` | porta del servizio nel container |
| `LLM_REASONING` | vuoto | `reasoning_effort` del modello dell'agente; vuoto = non inviato (ragionamento attivo, configurazione scelta per E4B); `none` lo spegne: più veloce ma peggiore con gli strumenti |
| `LLM_REASONING_ROUTER` | come `LLM_REASONING` | `reasoning_effort` del solo router |
| `MAX_PASSI` | `5` | esecuzioni massime del nodo strumenti per turno |
| `MCP_CONFIG`, `AMBITO_PATH` | `config/mcp_server.json`, `config/ambito.txt` | file di configurazione |
| `NOME_STRUMENTO_RICERCA` | `cerca_linee_guida` | strumento i cui passaggi servono a verificare le citazioni |
| `STRUMENTI_SCHEDA` | `calcola_fabbisogno,cerca_alimento` | strumenti usati solo dal ramo `scheda`, mai dati al modello dell'assistente |
| `SCHEDA_MAX_CHIAMATE` | `40` | chiamate massime agli strumenti nel ramo `scheda`; oltre, la scheda è dichiarata incompleta |
| `RIPARTIZIONE_PATH`, `ALIMENTI_PATH` | `config/ripartizione.json`, `config/alimenti.json` | parametri della scheda e tabella degli alimenti |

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
- **Codici extra**: un codice aggiunto a `catalogo/codici_extra.txt` si scarica con il solo `python -m catalogo.acquisizione`, anche se il catalogo è completo: una richiesta per prodotto, nessuna ricerca, il resto del catalogo non cambia. Non serve `--aggiorna`.
- Se la ricerca dell'API risponde sempre 503, i candidati si possono cercare nelle **esportazioni** di Open Food Facts (Spec §4.3): ad esempio un file delta giornaliero da `https://static.openfoodfacts.org/data/delta/` (circa 20–50 MB, file statico senza i limiti dell'API), filtrato per paese, categoria e stato; poi si aggiunge il codice a `codici_extra.txt`.

## Avviare il server MCP
```bash
python -m mcp_prodotti.server
python -m mcp_scheda.server
```
Ogni server parla MCP su stdin/stdout; i log (una riga per chiamata con strumento, argomenti, esito e durata) vanno su stderr. Normalmente lo avvia il client MCP dell'agente, non si lancia a mano.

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

## Avviare il servizio HTTP
```bash
# PowerShell: $env:LLM_MODELLO = "google/gemma-4-e4b"
export LLM_MODELLO="google/gemma-4-e4b"
uvicorn api.app:app --port 8001
```
- All'avvio apre le sessioni con i server MCP (circa 6 s) e le riusa per tutte le richieste. Se un server non parte, il servizio parte comunque e riprova alla richiesta successiva.
- `GET http://localhost:8001/health`: stato di strumenti, modello e catalogo (sempre HTTP 200, `stato` = `ok` o `degradato`).
- `POST http://localhost:8001/chat` con la cronologia del contratto 2; un turno dura minuti con E4B su CPU.
- Documentazione interattiva: `http://localhost:8001/docs`.
- Formati, codici HTTP e tempi: contratto 2 in [`docs/contratti.md`](../docs/contratti.md).

```bash
curl -X POST http://localhost:8001/chat -H "Content-Type: application/json"   -d '{"messaggi": [{"ruolo": "utente", "contenuto": "Che Nutri-Score ha il prodotto 7622300336738?"}]}'
```

## Container Docker
Dalla **radice del repository** (il contesto di build è la radice, così in futuro l'immagine potrà includere `retrieval/`):
```bash
docker build -f agente/Dockerfile -t projectwork-agente .
docker run --rm -p 8001:8000 --env-file .env -v catalogo_agente:/dati projectwork-agente
```
(`-p` serve solo per provare da fuori; in compose la porta non si pubblica.)

**Primo avvio** (decisione D18): il container lancia `python -m catalogo.acquisizione` prima del servizio.
- Se il volume `/dati` contiene già un catalogo completo, nessuna richiesta parte verso Open Food Facts.
- Altrimenti lo scarica: servono `OFF_USER_AGENT` nel `.env`, la rete e **alcuni minuti** (limiti di Open Food Facts). Nel frattempo il servizio non risponde ancora.
- L'IP dell'aula è condiviso: meglio non fare il primo avvio su più macchine insieme. In alternativa si copia un `catalogo.db` già pronto nel volume:
  `docker run --rm -v catalogo_agente:/dati -v "$PWD/agente/data:/sorgente" python:3.14-slim cp /sorgente/catalogo.db /dati/`
  (PowerShell: `${PWD}` al posto di `$PWD`; Git Bash: anteporre `MSYS_NO_PATHCONV=1` e usare `$(pwd -W)`, altrimenti i percorsi `/dati` vengono riscritti.)
- Se l'acquisizione fallisce il servizio parte comunque: il log lo spiega e `/health` riporta `catalogo` incompleto. Al riavvio successivo lo script riprende dalle categorie mancanti.

**Blocco proposto per `docker-compose.yml`** (il file è dell'Applicazione):
```yaml
services:
  agente:
    build:
      context: .
      dockerfile: agente/Dockerfile
    env_file: .env
    environment:
      LLM_BASE_URL: http://host.docker.internal:1234/v1
    extra_hosts:
      - "host.docker.internal:host-gateway"   # necessario su Linux; innocuo su Docker Desktop
    volumes:
      - catalogo_agente:/dati
    # nessuna porta pubblicata: il backend lo raggiunge come http://agente:8000

volumes:
  catalogo_agente:
```
Richiede Docker Compose v2 (BuildKit, per `Dockerfile.dockerignore`). Il backend usa un timeout di almeno 620 s verso `/chat` (contratto 2).

## Casi di prova
Il comando esegue i casi di `casi_di_prova/casi.json` con l'agente reale (LM Studio e server MCP configurati) e scrive in `casi_di_prova/risultati/` la tabella Markdown per il rapporto di valutazione (richiesta, strumenti invocati, risposta, esito, durata, colonna "note" vuota) e un file JSONL con le risposte complete.
```bash
# PowerShell: $env:LLM_MODELLO = "google/gemma-4-e4b"
export LLM_MODELLO="google/gemma-4-e4b"
python -m casi_di_prova.esegui                                   # tutti i casi (15-25 min con E4B)
python -m casi_di_prova.esegui --solo ambigua_yogurt,fuori_ambito_meteo
python -m casi_di_prova.esegui --casi altri_casi.json --uscita /tmp/risultati
```
- Va rilanciato dopo ogni modifica al prompt, al modello o agli strumenti (regola dei file "caldi" in `docs/agente.md`). Codice d'uscita 0 se nessun caso è "non superato".
- **Esiti**: `superato` (tutti i controlli dichiarati riescono), `non superato` (con i controlli falliti), `non eseguito` (manca uno strumento in `richiede`, ad esempio `cerca_linee_guida` finché non c'è il server del Retrieval; il modello non viene chiamato).
- **Controllo dei valori sempre attivo** (decisione D23, Spec §4.5). Vale per ogni caso senza dichiararlo nelle attese:
  - se la risposta dell'ultimo turno contiene una quantità («35 g», «510 kcal») che non risulta dai dati degli strumenti né dalla conversazione, il caso è "non superato" con il controllo fallito «valori non verificati: …»;
  - l'elenco si legge dalla riga di log `valori verificati=<n> sconosciuti=[…]` scritta dal grafo, e finisce anche nel JSONL (`valori_sconosciuti`).
- L'esito controlla solo fatti verificabili dal codice; la correttezza del testo si giudica leggendo le risposte e si annota nella colonna "note".
- La categoria del router si legge dal log (`router categoria=...`): un test ne fissa il formato.

**Aggiungere un caso** a `casi.json`:
```json
{
  "id": "dati_nome_senza_codice",
  "tipologia": "dati",
  "titolo": "Prodotto nominato senza codice: Kinder Cards e latte",
  "messaggi": ["Le Kinder Cards contengono latte?"],
  "richiede": [],
  "attese": {
    "router": "in_ambito",
    "strumenti_chiamati": ["cerca_prodotto", "verifica_allergeni"],
    "argomenti": {"verifica_allergeni": {"codice_a_barre": "8000500269169", "allergeni": ["latte"]}},
    "errore": null
  }
}
```
- `tipologia`: `documenti`, `dati`, `combinato`, `senza_evidenze`, `errore_vuoto`, `ambigua`, `fuori_ambito` (le 7 righe della Spec §6.2).
- `messaggi`: uno o più messaggi dell'utente; con più messaggi il caso è una conversazione e l'esito si valuta sull'ultimo turno.
- `attese` (tutte facoltative): `router` (`in_ambito`, `fuori_ambito` o `scheda`), `testo_contiene` (frasi che la risposta deve contenere così come sono, ad esempio le righe scritte dal codice nel piano settimanale come «**Esclusi dal piano:** latte»), `testo_non_contiene` (frasi vietate, senza distinguere maiuscole, ad esempio un alimento escluso), `strumenti_chiamati`, `strumenti_non_chiamati`, `nessuno_strumento`, `max_chiamate` (numero massimo di chiamate per strumento nel turno, ad esempio `{"cerca_prodotto": 1}`: rileva una scelta autonoma dopo `troppi_risultati`), `argomenti` (almeno una chiamata con quei valori; testi senza distinguere maiuscole), `errore` (codice atteso; se manca si attende nessun errore).
- I codici a barre dei casi sono quelli del catalogo locale: se il catalogo viene rigenerato con `--aggiorna`, ricontrollare i casi.

## Scheda alimentare (estensione)
Richieste come «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 75 kg, sono alto 178 cm, attività moderata» vanno nel ramo `scheda` del grafo (router a tre categorie, D25). La risposta è un **piano settimanale da seguire nel tempo** (D26): 7 giorni, ognuno con colazione, spuntino, pranzo, merenda e cena. Il ramo è una **procedura fissa nel codice**:
1. il modello estrae da **tutta la cronologia** età, sesso, peso, altezza, attività, allergie o alimenti da evitare (anche se detti prima della richiesta del piano) ed eventuali patologie (output strutturato);
2. il codice chiede i dati mancanti (testo fisso; il turno dopo torna nel ramo senza router) o **rinvia al medico** (patologie dichiarate, gravidanza o allattamento, età sotto i 18 anni, BMI fuori da 18,5–30);
3. il codice chiama `calcola_fabbisogno`, poi `cerca_alimento`, `cerca_prodotto` e `verifica_allergeni` in ordine fisso, distribuisce le fonti proteiche nella settimana e calcola porzioni e kcal dei 35 pasti;
4. il modello scrive **solo l'introduzione e i consigli** da un riepilogo; **le tabelle le scrive il codice** (esclusi, avvisi, fonti proteiche, un giorno per tabella). Il controllo finale verifica citazioni e valori sull'intera risposta e aggiunge l'avvertenza.

Solo **adulti sani** e **mantenimento del peso**: le diete per patologie restano fuori ambito (Spec §4.5).

**Calcoli** (`config/ripartizione.json`, con le fonti nel campo `fonti`): dispendio a riposo con Mifflin-St Jeor (1990), livelli di attività LARN 2014 (1,45 / 1,60 / 1,75), proteine al 15% dell'energia e mai sotto 0,9 g/kg (minimo LARN), grassi al 30% dell'energia, carboidrati per differenza con controllo 45–60%, cinque pasti (20/5/40/5/30%), uguali tutti i giorni.

**Fonti proteiche nella settimana** (`fonti_proteiche`): volte a settimana di legumi, formaggi, uova, pesce, carne bianca, carne rossa e pesce conservato dalla **Tabella 9.1 delle Linee guida CREA 2018** (pp. 130–132), che ha tre colonne: 1500, 2000 e 2500 kcal/die (totali 12, 15 e 18 porzioni). Il codice usa la colonna più vicina al fabbisogno e distribuisce le porzioni sui 14 pranzi e cene: un pasto ne ha 0, 1 o 2, mai due dello stesso tipo. Un tipo senza alimenti ammessi (es. pesce con l'allergia al pesce) passa le sue volte agli altri senza superare il loro valore più alto nella Tabella; quelle che non trovano posto sono segnalate in un avviso. I tipi si riconoscono dal gruppo e dal nome (es. carne bianca = `carne` con «pollo» o «tacchino»).

**Rotazione**: per ogni componente di un pasto e per ogni tipo proteico il codice passa all'alimento successivo ogni volta, preferendo uno non ancora usato nella giornata. Il piano è deterministico: a parità di dati è identico.

**Allergie e alimenti da evitare**: i 14 allergeni UE si escludono come prima (`cerca_alimento` con `allergeni_da_escludere`; per il catalogo serve l'esito `assente` in `verifica_allergeni`). Gli altri alimenti (es. fagioli, fragole) si escludono **per nome** dalla tabella: un alimento è escluso se una parola del nome comincia con la radice del termine (`fagioli` → «fagiol»). La regola può escludere più del necessario (`mele` esclude anche `melanzane`): è la direzione prudente. Il catalogo non ha gli ingredienti, quindi con un alimento da evitare **non si propongono prodotti del catalogo** (al loro posto latte, fette biscottate o pane, frutta) e un avviso lo spiega. In cima alle tabelle la riga **«Esclusi dal piano: …»** mostra cosa è stato ricavato dalla conversazione, così l'utente può correggere.

**Tabella degli alimenti** (`config/alimenti.json`): 34 alimenti generici (carne, pesce, uova, latticini, pasta, riso, pane, legumi, verdura, frutta, olio) con valori per 100 g di parte edibile e porzione standard letti il 10/12/2026 dalle **Tabelle di composizione degli alimenti CREA**; ogni voce ha codice, nome della voce e URL della pagina CREA in `fonte`. `frequenza_settimanale` è facoltativa e oggi è `null`: le frequenze del piano sono in `ripartizione.json`. Per aggiungere un alimento basta una voce con `nome`, `gruppo`, `stato`, `valori_100g` (`energia_kcal`, `proteine`, `carboidrati`, `grassi`, `fibre`), `porzione_g`, `frequenza_settimanale`, `allergeni` (nomi UE) e `fonte`. Il server la valida a ogni chiamata: una voce incompleta o con kcal lontane da 4·proteine + 4·carboidrati + 9·grassi rende la tabella **non disponibile** (il piano risponde «non disponibile», il resto dell'agente funziona). Con poche voci per gruppo (1 tipo di uovo, 3 legumi) in 7 giorni le ripetizioni si notano.

**Pranzo e cena**: pranzo con pasta o riso, fonti proteiche del calendario, pane, verdura, frutta e olio; cena con due cereali diversi (pane e riso), fonti proteiche, verdura, frutta e olio. Se la fonte proteica è magra e arriva al massimo, le kcal passano ai cereali.

**Porzioni**: ogni componente di un pasto ha una quota delle kcal del pasto e una porzione massima (`max_porzioni` volte la porzione standard CREA, oppure `max_g`); le kcal di un alimento arrivato al massimo passano agli altri del pasto. Con fabbisogni alti e alimenti poco calorici (es. pesce magro) un pasto può restare sotto la quota: le tabelle riportano le kcal effettive di ogni pasto e il totale di ogni giorno (con i dati reali, 90–100% del fabbisogno). Non c'è una porzione minima: con fabbisogni bassi le quantità scendono sotto la porzione standard (verso le 1500 kcal: legumi 20–45 g secchi contro 50 g, riso della cena 15–25 g crudo). Un minimo di una porzione standard per le fonti proteiche, provato il 12/12/2026, riduceva pasta e pane a 5–10 g; la Tabella 9.1 gestisce i fabbisogni bassi con meno porzioni a settimana, non con porzioni più grandi.

**Prodotti del catalogo** per colazione e merenda: codici candidati in `candidati_catalogo`; si usano, a rotazione, quelli compatibili con gli allergeni dichiarati (esito `assente` per tutti, mai `non verificabile`).

## Test
```bash
python -m pytest
```
Usano un catalogo di prova costruito nei test, `httpx.MockTransport` al posto di Open Food Facts, il client fastmcp in memoria, un **modello finto** con risposte programmate (`tests/finti.py`) e `TestClient` di FastAPI per il servizio: nessuna rete, nessun LM Studio, nessun Docker. Alcuni test avviano il server `prodotti` reale via stdio, quindi la suite richiede circa 40 s.

## Prodotti del catalogo utili ai casi di prova
Catalogo scaricato il 30/11/2026. I dati di Open Food Facts cambiano: dopo un `--aggiorna` ricontrollare.

| Caso | Prodotto | Codice |
|---|---|---|
| Frutta a guscio negli ingredienti | Baiocchi Nocciola & Cacao (Mulino Bianco) | `8076809517706` |
| Frutta a guscio solo nelle tracce | Kinder Cards Confezione da 5 | `8000500269169` |
| Nessuna frutta a guscio (dati verificabili) | Oreo Original | `7622300336738` |
| Richiesta ambigua (troppe corrispondenze) | ricerca "coca cola": 7 prodotti | — |
| Nomi simili | "Yogurt" Fage / "Yogurt greco Total 0%" Fage | `5201054017135`, `5201054017616` |
| Dati allergeni non verificabili (ingredienti non completati, lista allergeni vuota: l'esito è «non verificabile», mai «assente») | Yogurt fior fiore (Coop), aggiunto il 01/12/2026 da `codici_extra.txt` | `8001120743220` |

## Limiti noti
- Alcuni prodotti hanno tag allergeni "sporchi" in Open Food Facts (es. `fr:Avoine`, `en:none`): sono ignorati, perché la verifica guarda solo i tag `en:` dei 14 allergeni UE.
- Il filtro per paese non esclude prodotti con nome straniero (es. "Céréales…", "Fromage blanc…"): sono prodotti venduti anche in Italia.
- Un `traces_tags` vuoto può voler dire "tracce non inserite": l'esito `assente` è relativo ai dati disponibili, e per questo ogni risultato raccomanda di verificare l'etichetta.
