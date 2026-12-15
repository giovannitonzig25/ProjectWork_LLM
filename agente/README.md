# Agente e strumenti — `agente/`

Stato attuale:
- catalogo prodotti locale e server MCP `prodotti` (change OpenSpec `catalogo-e-mcp-prodotti`);
- grafo LangGraph dell'agente con router, strumenti MCP e controllo delle citazioni (change `grafo-agente`);
- servizio HTTP (`POST /chat`, `GET /health`) e container Docker (change `api-agente`);
- estensione **scheda alimentare**, oggi un **piano a scelta libera con PDF allegato**: ramo `scheda` del grafo e server MCP `scheda` (change `scheda-alimentare`, `scheda-settimanale` e `piano-scelta-libera-pdf`, decisioni D25–D27), vedi [Scheda alimentare](#scheda-alimentare-estensione).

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
| `grafo/scheda.py` | ramo `scheda`: profilo, controlli, calendario delle fonti proteiche, composizione del piano a scelta libera con chiamate fisse, Markdown del piano |
| `grafo/piano_pdf.py` | PDF del piano (fpdf2), dallo stesso modello del Markdown |
| `grafo/turno.py` | `esegui_turno(cronologia)`: un turno nel formato del contratto 2 |
| `grafo/prompt.py` | system prompt dell'agente e del router, testi di rifiuto e di limite |
| `grafo/citazioni.py` | controllo deterministico delle citazioni `[id]` e fonti verificate |
| `grafo/valori.py` | controllo deterministico dei valori numerici della risposta (D23) |
| `grafo/strumenti_mcp.py` | sessioni MCP e caricamento degli strumenti dai server configurati |
| `grafo/configurazione.py` | lettura delle variabili d'ambiente |
| `grafo/prova.py` | prova manuale con LM Studio (`--pdf` salva il PDF del piano) |
| `api/app.py` | servizio FastAPI: `POST /chat`, `GET /health`, codici HTTP, log delle richieste |
| `api/sessioni.py` | sessioni MCP aperte all'avvio e condivise tra le richieste |
| `api/stato.py` | controlli di `/health` (modello, catalogo, stato complessivo) |
| `api/schemi.py` | schemi del contratto 2 per la documentazione OpenAPI |
| `api/avvio.py` | punto d'ingresso del container: catalogo, poi servizio |
| `Dockerfile`, `Dockerfile.dockerignore` | immagine dell'agente (contesto di build: la radice del repository) |
| `config/ambito.txt` | cosa è in ambito e cosa no (letto dal router) |
| `config/mcp_server.json` | server MCP da avviare: `prodotti`, `scheda` e `linee_guida` del Retrieval (`cwd` relativo ad `agente/`: `../retrieval`) |
| `config/ripartizione.json` | parametri della scheda: livelli di attività, pasti, soglie, composizione corporea, piano (alternative, opzioni, pasto principale, consigli), candidati del catalogo, settimana, frequenze delle fonti proteiche (Tabella 9.1), fonti |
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
pip install -r ../retrieval/requirements.txt   # server MCP linee_guida, avviato con lo stesso interprete
```

Il server `linee_guida` del Retrieval parte con l'interprete dell'agente (cartella `../retrieval`), quindi le sue dipendenze vanno nello stesso venv, come nel container. Per le ricerche reali servono Qdrant con la collezione e il modello di embedding in LM Studio (`retrieval/README.md`); senza, lo strumento risponde con un errore esplicito.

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
| `LLM_REASONING_ROUTER` | come `LLM_REASONING` (consigliato `none`, D34) | `reasoning_effort` del router e dell'estrazione del profilo del piano |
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
python -m grafo.prova "Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 72 kg, sono alto 171 cm, mi alleno 3 volte a settimana e voglio mantenere il peso." --pdf piano.pdf
```
Ogni argomento è un turno della stessa conversazione. Stampa risposta, fonti e strumenti usati; i log (router, strumenti, citazioni) vanno su stderr, `-q` li nasconde. Con `--pdf <file>` il PDF allegato al piano si salva nel file (se più turni hanno un piano, resta l'ultimo).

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
Dalla **radice del repository**: il contesto di build è la radice, perché l'immagine include anche `retrieval/` (server `linee_guida` in `/app/retrieval`, senza il PDF):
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
python -m casi_di_prova.esegui                                   # tutti i 24 casi (circa 45–50 min con E4B su CPU)
python -m casi_di_prova.esegui --solo ambigua_yogurt,fuori_ambito_meteo
python -m casi_di_prova.esegui --casi altri_casi.json --uscita /tmp/risultati
```
- Va rilanciato dopo ogni modifica al prompt, al modello o agli strumenti (regola dei file "caldi" in `docs/agente.md`). Codice d'uscita 0 se nessun caso è "non superato".
- **Esiti**: `superato` (tutti i controlli dichiarati riescono), `non superato` (con i controlli falliti), `non eseguito` (manca uno strumento in `richiede`, ad esempio `cerca_linee_guida` se il server `linee_guida` non parte; il modello non viene chiamato). Per i casi sulle linee guida servono Qdrant con la collezione e il modello di embedding caricato in LM Studio.
- **Controllo dei valori sempre attivo** (decisione D23, Spec §4.5). Vale per ogni caso senza dichiararlo nelle attese:
  - se la risposta dell'ultimo turno contiene una quantità («35 g», «510 kcal») che non risulta dai dati degli strumenti né dalla conversazione, il caso è "non superato" con il controllo fallito «valori non verificati: …»;
  - l'elenco si legge dalla riga di log `valori verificati=<n> sconosciuti=[…]` scritta dal grafo, e finisce anche nel JSONL (`valori_sconosciuti`).
- L'esito controlla solo fatti verificabili dal codice; la correttezza del testo si giudica leggendo le risposte e si annota nella colonna "note".
- La categoria del router si legge dal log (`router categoria=...`): un test ne fissa il formato.
- Il PDF dei casi con un piano si salva accanto alla tabella, come `<data>_<modello>_<caso>.pdf`; nel JSONL c'è solo `allegato` = {nome, dimensione, file}, mai il contenuto.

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
- `attese` (tutte facoltative): `router` (`in_ambito`, `fuori_ambito` o `scheda`), `testo_contiene` (frasi che la risposta deve contenere così come sono, ad esempio le righe scritte dal codice nel piano come «**Esclusi dal piano:** latte»), `allegato` (`true` se la risposta deve avere il PDF del piano, `false` se non deve averlo), `testo_non_contiene` (frasi vietate, senza distinguere maiuscole, ad esempio un alimento escluso), `strumenti_chiamati`, `strumenti_non_chiamati`, `nessuno_strumento`, `max_chiamate` (numero massimo di chiamate per strumento nel turno, ad esempio `{"cerca_prodotto": 1}`: rileva una scelta autonoma dopo `troppi_risultati`), `argomenti` (almeno una chiamata con quei valori; testi senza distinguere maiuscole), `errore` (codice atteso; se manca si attende nessun errore).
- I codici a barre dei casi sono quelli del catalogo locale: se il catalogo viene rigenerato con `--aggiorna`, ricontrollare i casi.

## Scheda alimentare (estensione)
Richieste come «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 75 kg, sono alto 178 cm, mi alleno 3 volte a settimana e voglio perdere peso» vanno nel ramo `scheda` del grafo (router a tre categorie, D25). La risposta è un **piano alimentare a scelta libera** (D27), sul modello di un piano preparato da una dietista:
- per ogni pasto, **alternative equivalenti** con i grammi;
- un **pasto principale** unico per pranzo e cena, interscambiabili;
- una **settimana tipo** con la fonte proteica di ogni pranzo e cena;
- i **consigli generali** delle Linee guida CREA.

Lo stesso piano arriva anche come **PDF allegato** (campo `allegato` del contratto 2), con la stessa impostazione del piano della dietista. Il ramo è una **procedura fissa nel codice**:
1. il modello estrae da **tutta la cronologia** (output strutturato):
   - età, sesso, peso e altezza;
   - quante volte a settimana si allena (0 se non si allena) e se il lavoro è fisicamente impegnativo;
   - l'obiettivo: mantenimento, perdere peso, ricomposizione o massa (vale l'ultimo dichiarato);
   - allergie o alimenti da evitare, anche se detti prima della richiesta del piano;
   - eventuali patologie;
2. il codice chiede i dati mancanti, compresi allenamenti e obiettivo, con un testo fisso (il turno dopo torna nel ramo senza router), oppure **rinvia al medico**: patologie dichiarate, gravidanza o allattamento, età sotto i 18 anni, BMI estremo, peso e altezza fuori dalla tabella oppure un obiettivo non adatto (vedi sotto);
3. il codice chiama `calcola_fabbisogno`, poi `cerca_alimento`, `cerca_prodotto` e `verifica_allergeni` in ordine fisso e compone il piano;
4. il modello scrive **solo l'introduzione**, in paragrafi semplici, da un riepilogo; titolo, pasti, settimana tipo e consigli **li scrive il codice**. Il controllo finale verifica citazioni e valori sull'intera risposta e aggiunge l'avvertenza;
5. il nodo `allega_pdf` crea il PDF dallo stesso piano (`grafo/piano_pdf.py`). Se il PDF non riesce, il piano resta in chat e `allegato` è `null`.

Solo **adulti sani**: le diete per patologie restano fuori ambito (Spec §4.5). Il dimagrimento rapido e l'aumento di peso rapido non sono offerti.

**Fabbisogno** (D33, `config/fabbisogno.json`, copiata dalla tabella di riferimento del gruppo `docs/tabella_fabbisogno_calorico_completo.md`). Ogni intervallo della tabella vale il suo centro, e il risultato si arrotonda con la metà per eccesso:
1. **cella** per sesso, fascia di peso e fascia di altezza (es. uomo 86–95 kg × 171–180 cm: 2400–2600 → 2500 kcal), più la **correzione per età** (15–24 anni +125, 51–64 −175, oltre 64 −350);
2. **stile di vita**: il livello lo decide il codice da allenamenti a settimana e lavoro fisico.

   | Allenamenti a settimana | senza lavoro fisico | con lavoro fisico |
   |---|---|---|
   | 0 | sedentario (−17,5%) | moderatamente attivo (0%) |
   | 1–2 | leggermente attivo (−7,5%) | moderatamente attivo (0%) |
   | 3–4 | moderatamente attivo (0%) | molto attivo (+17,5%) |
   | 5–6 | molto attivo (+17,5%) | estremamente attivo (+27,5%) |
   | 7 o più | estremamente attivo (+27,5%) | estremamente attivo (+27,5%) |
3. **obiettivo**:

   | Obiettivo | Correzione | Proteine | Grassi |
   |---|---|---|---|
   | mantenimento | 0% | 22,5% dell'energia | 27,5% |
   | perdere peso | −12,5% | 2,0 g/kg | 20% |
   | ricomposizione | −2,5% | 2,0 g/kg | 25% |
   | massa | +12,5% | 1,8 g/kg | 25% |

   I carboidrati si calcolano per differenza, con l'avviso se escono da 45–60% (LARN). Le proteine non scendono mai sotto 0,9 g/kg.

Esempio: uomo di 30 anni, 95 kg, 176 cm, 4 allenamenti a settimana, quindi «moderatamente attivo». Mantenimento: 2500 kcal; perdere peso: 2188; ricomposizione: 2438. La massa è esclusa per BMI 30,7.

**Rinvii e avvisi**:
- rinvio al medico con BMI sotto 17 o da 35 in su e con le celle «—» della tabella;
- rinvio per un obiettivo non adatto: sottopeso che vuole perdere peso; massa o ricomposizione senza allenamento; massa con BMI da 30;
- con BMI fuori da 18,5–25 il piano contiene l'invito a sentire un medico; con la massa e BMI 25–30, il consiglio di perdere peso prima;
- per peso o altezza sotto la prima fascia si usa la fascia più vicina, e per le righe «oltre» il valore minimo: un avviso lo dice;
- la **massa grassa non si usa** (estensione futura).

I **pasti** restano al 20/5/40/5/30%. Pranzo e cena sono interscambiabili, quindi il pasto principale ha la loro media, il 35%.

**Pasti** (`piano` in `ripartizione.json`):
- **colazione**: 6 alternative (es. fette biscottate + marmellata + frutta, yogurt + fiocchi d'avena + frutta), ognuna con 2–3 componenti e una quota delle kcal. Restano solo le alternative compatibili con le esclusioni, entro il 15% delle kcal del pasto; sotto le 3 alternative un avviso lo dice;
- **spuntino e merenda**: opzioni a scelta (frutta, frutta secca, yogurt greco, crackers, uno yogurt del catalogo), ciascuna con i grammi della quota;
- **pranzo e cena**:
  - verdura libera;
  - un **carboidrato a scelta**: grammi equivalenti arrotondati a 5 g, al massimo 3,5 porzioni CREA, e chi supera il massimo resta fuori;
  - una **fonte proteica** a porzione standard CREA (uova: 2 per pasto), con le volte a settimana;
  - olio extravergine al 12% delle kcal del pasto;
- ogni riga ha **una sola quantità, prima del nome**, così il controllo dei valori (D23) la verifica.

**Settimana tipo** (`fonti_proteiche`): le volte a settimana di legumi, formaggi, uova, pesce, carne bianca, carne rossa e pesce conservato vengono dalla **Tabella 9.1 delle Linee guida CREA 2018** (pp. 130–132). La tabella ha tre colonne: 1500, 2000 e 2500 kcal/die (totali 12, 15 e 18 porzioni).
- Il codice usa la colonna più vicina al fabbisogno e distribuisce le porzioni sui 14 pranzi e cene: un pasto ne ha 0, 1 o 2, mai due dello stesso tipo.
- Le coppie della Tabella restano porzioni intere.
- Un pasto senza porzioni è indicato come «Cereali e verdure».
- Un tipo senza alimenti ammessi (es. pesce con l'allergia al pesce) passa le sue volte agli altri, senza superare il loro valore più alto nella Tabella; un avviso segnala quelle che non trovano posto.

**Consigli generali**:
- tre regole d'uso del piano: pesare a crudo e al netto degli scarti, scambiare pranzo e cena, dimezzare le dosi con due carboidrati o due proteine nello stesso pasto;
- otto consigli delle Linee guida CREA 2018 con la pagina, scritti come testo («Linee guida CREA 2018, p. 39») e non come `[id]`, perché non vengono da `cerca_linee_guida`.

**Allergie e alimenti da evitare**:
- I 14 allergeni UE si escludono con `allergeni_da_escludere` di `cerca_alimento`; per il catalogo serve l'esito `assente` in `verifica_allergeni`.
- Gli altri alimenti (es. fagioli, fragole) si escludono **per nome** dalla tabella: un alimento è escluso se una parola del nome comincia con la radice del termine (`fagioli` → «fagiol»). La regola può escludere più del necessario (`mele` esclude anche `melanzane`): è la direzione prudente.
- Il catalogo non ha gli ingredienti, quindi con un alimento da evitare **non si propongono prodotti del catalogo** e un avviso lo spiega.
- La riga **«Esclusi dal piano: …»** mostra cosa è stato ricavato dalla conversazione, così l'utente può correggere.

**Tabella degli alimenti** (`config/alimenti.json`): 55 alimenti generici con i valori per 100 g di parte edibile e la porzione standard. Sono letti dalle **Tabelle di composizione degli alimenti CREA** (34 voci il 10/12/2026, 21 il 12/12/2026): ogni voce ha codice, nome della voce e URL della pagina CREA in `fonte`.
- Gruppi: cereali, tuberi, legumi, carne, pesce, uova, latticini, verdura, frutta, frutta secca, dolci, condimenti.
- Per aggiungere un alimento basta una voce con `nome`, `gruppo`, `stato`, `valori_100g` (`energia_kcal`, `proteine`, `carboidrati`, `grassi`, `fibre`), `porzione_g`, `frequenza_settimanale`, `allergeni` (nomi UE) e `fonte`.
- Il server valida la tabella a ogni chiamata. Una voce incompleta, o con kcal lontane da 4·proteine + 4·carboidrati + 9·grassi, la rende **non disponibile**: il piano risponde «non disponibile», il resto dell'agente funziona.

**PDF** (`grafo/piano_pdf.py`, libreria `fpdf2` con i font di base):
- copertina con forme verdi, titolo, data e fabbisogno;
- una pagina con l'introduzione del modello, un riquadro con fabbisogno, esclusi e avvisi, e i consigli, con quelli chiave **evidenziati in giallo**;
- i pasti, con «Alternativa n. X» sottolineata e gli elenchi «a scelta tra»;
- la settimana tipo in tabella, le eventuali note dei controlli finali e l'avvertenza.

Il piè di pagina ha il nome dell'assistente e il numero di pagina: nessun logo né dato dello studio della dietista. I font di base sono Latin-1: i caratteri fuori (’ “ ” – … ⚠) si sostituiscono. Un piano pesa circa 9 KB e a parità di data il PDF è identico.

**Provarlo**: `python -m grafo.prova "Mi prepari un piano alimentare? …" --pdf piano.pdf` salva il PDF; in `/docs` del servizio HTTP il PDF è in `allegato.contenuto_base64`.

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
