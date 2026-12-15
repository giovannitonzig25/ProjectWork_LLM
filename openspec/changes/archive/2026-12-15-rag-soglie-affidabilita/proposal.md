# Proposal

## Why

La specifica chiede che l'agente si astenga quando mancano le evidenze (Spec §1.1, §6.2: «quesito senza evidenze nei documenti»). La parte Retrieval deve applicare soglie sullo score: sotto la soglia bassa un passaggio si esclude, tra le due soglie ha affidabilità media, e se non resta nulla la lista vuota è dichiarata (esercizio 4 della Lez. 8, `CLAUDE.md`). Oggi la ricerca restituisce sempre k passaggi. Il campo `affidabilita` è già annunciato nel contratto 1, e il prompt dell'agente sa già trattare i passaggi `media`.

I dati misurati dicono che le soglie di partenza (0,6 / 0,3) non escluderebbero nulla. Con il testo arricchito, i punteggi migliori delle domande senza risposta sono 0,698 (tiramisù), 0,701 (carne coltivata) e 0,719 (prezzo dell'olio). Le prime fonti pertinenti delle domande con risposta stanno tra 0,742 e 0,816. Il margine è piccolo (0,023, `docs/retrieval.md` §8.3 e §9.5), quindi le soglie vanno **calibrate sui dati** con un criterio scritto prima, e i loro limiti vanno dichiarati. Il reranker non si è mai astenuto (§10.4): oggi nessuna configurazione produce una lista vuota.

## What Changes

- **Due soglie dalla configurazione**, `RICERCA_SOGLIA_BASSA` e `RICERCA_SOGLIA_ALTA`, sulla similarità coseno (`punteggio`). Sono validate: numeri tra 0 e 1, con la bassa non maggiore della alta. Con entrambe a 0 si ottiene il comportamento di prima.
- **Esclusione sotto la soglia bassa** in tutte le modalità. Si applica ai candidati della ricerca vettoriale, dopo l'eventuale fusione RRF e prima del reranking, così il reranker non vede passaggi esclusi e non viene chiamato se non resta nulla.
- **Lista vuota dichiarata**: se nessun passaggio supera la soglia bassa, l'esito è `nessun_risultato` con un messaggio che lo dice e nomina la soglia. Non è un errore e non ha `codice`.
- **Campo `affidabilita`** in ogni passaggio restituito: `alta` se `punteggio` ≥ soglia alta, altrimenti `media`. La `nota` elenca gli id con affidabilità `media` e dice di verificarli sulla fonte. Il nome e i valori sono quelli già annunciati nel contratto 1.
- **Calibrazione riproducibile**:
  - un file di domande separato per le soglie: altre domande senza risposta, con l'assenza verificata sul testo dei chunk prima di ogni ricerca; la domanda sul digiuno (con risposta); due domande con il filtro per direttiva, come lo usa l'agente. `domande.json` e `domande_composte.json` non cambiano;
  - la valutazione accetta un filtro per direttiva facoltativo per domanda e registra soglie e affidabilità;
  - un comando senza servizi legge i JSONL di una valutazione **senza soglie** e calcola, per ogni coppia di soglie candidata, liste vuote corrette ed errate, fonti attese perse e fonti in fascia `alta` o `media`. Il criterio di scelta è fissato nel design prima di guardare i numeri nuovi.
- **Default calibrati**: i default delle due variabili sono i valori scelti con la calibrazione. La previsione sui dati attuali è circa 0,70 per la bassa e 0,72–0,74 per la alta.
- **Descrizione dello strumento MCP**: spiega `affidabilita` e la lista vuota per soglia. Lo schema dei parametri non cambia.
- **Documentazione**: `docs/retrieval.md` §11 (criterio, tabella di calibrazione, scelta, limiti), contratto 1 in `docs/contratti.md`, `.env.example`, `retrieval/README.md`, `README.md` (copia del contratto 1) e lo stato del Retrieval in `CLAUDE.md`.

Fuori dal change:
- codice dell'agente: il prompt gestisce già `media`, e i campi aggiunti sono ignorati da `passaggi_citabili`;
- soglie sul punteggio RRF o sul giudizio del reranker;
- soglie diverse per modalità o per direttiva;
- nuova ingestion, modello di embedding e chunking.

## Capabilities

### New Capabilities
- `soglie-affidabilita-linee-guida`: soglie sulla similarità coseno, esclusione dei passaggi, lista vuota per soglia, campo `affidabilita` con la nota, calibrazione riproducibile delle soglie con il suo file di domande.

### Modified Capabilities
- `ricerca-linee-guida`:
  - il contratto di uscita aggiunge `affidabilita` a ogni passaggio;
  - il requisito «Nessun giudizio sul punteggio» è sostituito dalle soglie: il punteggio continua a non provare la risposta, ma sotto la soglia bassa il passaggio si esclude;
  - la valutazione registra le soglie, l'affidabilità e un filtro per direttiva facoltativo; la non regressione della modalità `base` si verifica con le soglie disattivate.
- `strumento-mcp-linee-guida`: nuovo requisito su `affidabilita`, lista vuota per soglia e ordine della nota nello strumento; la descrizione li spiega e lo schema dei parametri non cambia.

## Impact

- **Codice modificato**, senza riscrivere la pipeline:
  - `retrieval/rag/configurazione.py`: due variabili nuove con validazione;
  - `retrieval/rag/ricerca.py`: esclusione, `affidabilita`, messaggio della lista vuota, nota, traccia e log (passaggi esclusi);
  - `retrieval/rag/avanzata.py`: `componi_nota` aggiunge la parte sull'affidabilità;
  - `retrieval/rag/server_mcp.py`: descrizione dello strumento;
  - `retrieval/rag/valutazione.py`: filtro per direttiva per domanda, soglie nell'intestazione, affidabilità nel JSONL.
- **Codice nuovo**:
  - `retrieval/rag/calibrazione.py`, il comando di calibrazione senza servizi;
  - `retrieval/valutazione/domande_soglie.json`;
  - test offline per tutto quanto sopra.
- **Contratto 1**: solo cambiamenti additivi. Il campo `affidabilita` era già annunciato. Ci sono una nuova causa di `nessun_risultato` (soglia) e una parte nuova nella `nota`. Prima del merge si avvisa Alberto.
- **Dipendenze**: nessuna nuova.
- **Ordine dei change**: le spec delta partono dal testo di `rag-advanced-retrieval`, quindi questo change si archivia **dopo** di lui.
- **Collezione Qdrant**: invariata, nessuna nuova ingestion.
