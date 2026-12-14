# Proposal

## Why

In vista della consegna del 16/12 l'agente ha aggiunto due cose al contratto 2, entrambe compatibili: il campo `allegato`, con il PDF del piano alimentare (12/12), e il campo `titolo_direttiva` nelle fonti (13/12). Oggi il backend scarta l'allegato e la pagina non mostra il titolo della direttiva. Inoltre il Retrieval ha completato lo strumento `cerca_linee_guida`, che gira dentro il container dell'agente: il compose deve dirgli dove trovare Qdrant e il modello di embedding, e il README deve spiegare come popolare Qdrant la prima volta.

## What Changes

- **Allegato del piano alimentare**:
  - il backend legge `allegato` dalla risposta dell'agente e lo salva con il messaggio, in una nuova colonna `allegato jsonb` della tabella `messaggi`. Sui database già esistenti la colonna si aggiunge all'avvio con `ALTER TABLE … ADD COLUMN IF NOT EXISTS`;
  - lo schema `Messaggio` dell'API ha il nuovo campo `allegato` (`null` oppure `{nome, tipo, contenuto_base64}`);
  - sotto la risposta che ha un allegato, la pagina mostra un pulsante per scaricare il PDF.
  - L'allegato **non** torna all'agente: la cronologia inviata contiene solo ruolo e contenuto, come oggi.
- **Fonti**: accanto al numero della direttiva compare il suo titolo, ad esempio «direttiva 7 · Il sale? Meno è meglio».
- **Compose**: il servizio `agente` riceve `QDRANT_URL` ed `EMBEDDING_BASE_URL` e parte dopo `qdrant`.
- **README dell'Applicazione**: tra i prerequisiti dell'avvio compaiono il modello di embedding in LM Studio e il popolamento di Qdrant (ingestion dall'host, una sola volta).

## Capabilities

### New Capabilities
(nessuna)

### Modified Capabilities
- `invio-messaggi`: anche l'allegato si salva con la risposta e si restituisce.
- `conversazioni`: lo schema si aggiorna sui database esistenti senza perdere dati.
- `interfaccia-chat`: titolo della direttiva nelle fonti, pulsante per scaricare l'allegato.
- `avvio-sistema`: l'agente raggiunge Qdrant e il modello di embedding.

## Impact

- **Codice**: `app/backend/` (`agente.py`, `db.py`, `schemi.py`, test e finti), `app/frontend/app.py` e test.
- **Compose e documentazione**: `docker-compose.yml` (servizio `agente`), `app/README.md`.
- **Contratti**: si usa il contratto 2 così come aggiornato dall'agente (12/12 e 13/12). Nessuna modifica ai contratti.
- **Dati**: una colonna nuova, che vale `null` per i messaggi già salvati. Nessuna migrazione da eseguire a mano.
- **Altre parti**: nessuna modifica al codice di Agente o Retrieval. Il Dockerfile dell'agente (copia di `retrieval/`), la configurazione dei server MCP e le variabili di ricerca nel `.env.example` li porta Alberto con l'integrazione su `dev`.
- **Fuori perimetro**: collegamento cliccabile alla fonte (Spec §5.1, «se c'è»: il contratto 1 non ha un indirizzo da mostrare), rinomina delle conversazioni e streaming (Spec §5.3).
