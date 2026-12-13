# Proposal

## Why

L'agente (branch `feature/agente`) è pronto a usare la ricerca nelle linee guida, ma oggi la ricerca si chiama solo da Python o da terminale. Finché non esiste uno strumento MCP, i 3 casi di prova che usano le linee guida restano «non eseguiti»: quesito sui documenti, quesito senza evidenze e la parte linee guida del combinato. Sono tipologie obbligatorie (Spec §6.2), quindi lo strumento serve entro il 14/12 perché l'agente possa integrarlo il 15/12. La consegna è il 16/12.

L'allineamento con la parte Agente del 13/12 ha fissato tre vincoli:
- il server MCP non deve importare PyMuPDF;
- il testo dei passaggi va accorciato, perché il modello dell'agente (Gemma 4 E4B) ha un contesto di 8192 token e il piano alimentare fa fino a 4 ricerche con k=2;
- la sezione 1 di `docs/contratti.md` va allineata a quella che l'agente legge già.

## What Changes

- **Nuovo server MCP** `retrieval/rag/server_mcp.py`:
  - usa FastMCP 3.4.11 con trasporto stdio e si avvia con `python -m rag.server_mcp` dalla cartella `retrieval/`;
  - espone un solo strumento, `cerca_linee_guida(query, direttiva=None, k=None)`, che chiama la funzione `cerca()` esistente senza duplicarne la logica;
  - la descrizione dello strumento elenca le 13 direttive con numero e titolo, il significato dei parametri e i limiti della ricerca;
  - gli errori restano nel risultato (`esito: "errore"`), anche quelli imprevisti e quelli di configurazione, senza traceback;
  - i log vanno solo su stderr.
- **Troncatura del testo**, solo nel risultato MCP:
  - la nuova variabile `RICERCA_TESTO_MAX` vale 800 per default e il taglio avviene al confine di una parola;
  - `nota` dice quali passaggi sono stati accorciati e quali hanno `qualita_estrazione` degradata;
  - chunk, embedding, payload e `cerca()` non cambiano.
- **Separazione delle dipendenze**:
  - i dati fissi del documento (titoli delle 13 direttive, identificativo, titolo e versione del documento) passano in un nuovo modulo `rag/documento.py`, che non importa nulla;
  - `ricerca.py` e `indice.py` non importano più, nemmeno indirettamente, il parsing e quindi PyMuPDF;
  - `struttura.py` e `chunking.py` importano quei dati dal nuovo modulo, senza cambiare comportamento.
- **Dipendenze**: aggiunta di `fastmcp==3.4.11` a `retrieval/requirements.txt`, la stessa versione fissata nel container dell'agente.
- **Contratto 1**: la sezione 1 di `docs/contratti.md` riparte dalla versione di `origin/feature/agente` e riporta il formato effettivo del risultato MCP:
  - `direttiva` intera e `titolo_direttiva`;
  - id del tipo `d7-s2-c1` e pagine;
  - troncatura e codici di errore.

  Le altre sezioni non si toccano.
- **Documentazione**: avvio del server, ingestion dall'host, endpoint visti dall'host e dal container (`retrieval/README.md`, `.env.example` nella sezione Retrieval, `docs/retrieval.md`).

Fuori dal change: soglie di punteggio e campo `affidabilita` (change dedicato), query rewriting, decomposition, RRF, reranking. Non si toccano il parser, il chunking, il modello di embedding, il dataset di valutazione e il codice dell'agente. Lo strumento MCP non espone il filtro `contiene_tabella`.

## Capabilities

### New Capabilities
- `strumento-mcp-linee-guida`: lo strumento MCP `cerca_linee_guida` usato dall'agente. Copre avvio e trasporto, schema e descrizione, formato del risultato e troncatura, errori nel risultato, log su stderr, indipendenza dalle dipendenze dell'ingestion.

### Modified Capabilities
Nessuna. Il contratto di `cerca()` (spec `ricerca-linee-guida`) resta invariato: lo strumento MCP lo riusa e accorcia solo il testo del proprio risultato.

## Impact

- **Codice nuovo**: `retrieval/rag/server_mcp.py`, `retrieval/rag/documento.py`, `retrieval/tests/test_server_mcp.py`.
- **Codice modificato, solo negli import e nella configurazione**: `rag/ricerca.py`, `rag/indice.py`, `rag/struttura.py`, `rag/chunking.py`, `rag/configurazione.py` (`RICERCA_TESTO_MAX`).
- **Dipendenze**: `fastmcp==3.4.11` (da Python 3.14, nel container dell'agente, i nostri requirements e i loro si installano insieme senza conflitti; prova del 13/12).
- **File condivisi**, solo nelle sezioni del Retrieval: `docs/contratti.md` (sezione 1), `.env.example`, `CLAUDE.md` (Stato del Retrieval).
- **Agente**: nessuna modifica da parte nostra. Su `feature/agente`, la voce in `agente/config/mcp_server.json`, il Dockerfile e le variabili del compose le aggiungono Alberto e Brandon.
- **Collezione Qdrant**: invariata. Non serve una nuova ingestion.
