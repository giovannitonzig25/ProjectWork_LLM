# Design

## Context

- Motivazione e perimetro: vedi `proposal.md`.
- Contratto 2 (`docs/contratti.md` di `feature/agente`): l'uscita dell'agente ha sempre `allegato`, che vale `null` oppure `{"nome": "piano-alimentare.pdf", "tipo": "application/pdf", "contenuto_base64": "..."}`. Il PDF pesa circa 11–20 KB in base64. Le fonti sono `{id, documento, direttiva, titolo_direttiva, sezione, pagina}`; `direttiva` è un numero (1–13) o un testo, `titolo_direttiva` può essere `null`.
- Il backend (change `backend-chat`) crea lo schema all'avvio con `CREATE TABLE IF NOT EXISTS`, che **non aggiunge colonne** a una tabella già presente nel volume `chat_postgres`.

## Goals / Non-Goals

**Goals:**
- Il PDF arriva all'utente e resta scaricabile anche riaprendo la conversazione.
- Chi ha già un volume con delle conversazioni non deve cancellarlo.
- Un agente che ancora non manda `allegato` continua a funzionare.

**Non-Goals:**
- Anteprima del PDF nella pagina.
- Allegati di altri tipi, o allegati nelle domande dell'utente.

## Decisions

### D1. Allegato in una colonna `jsonb` della tabella `messaggi`
L'allegato si salva così come arriva, in `allegato jsonb` (nullable), accanto a `fonti` e `strumenti`. Sui database esistenti lo schema di avvio aggiunge, dopo le `CREATE TABLE`, la riga `ALTER TABLE messaggi ADD COLUMN IF NOT EXISTS allegato jsonb;`, che non fa nulla se la colonna c'è già.
*Alternative scartate*: tabella `allegati` separata (una join in più per un solo PDF per risposta); colonna `bytea` con il PDF decodificato (bisognerebbe ricodificarlo per il JSON dell'API).

### D2. Lettura tollerante nel backend
`_leggi` copia `allegato` se è un oggetto con `nome`, `tipo` e `contenuto_base64` testuali; altrimenti (campo assente, `null` o malformato) salva `null`. Un allegato malformato non trasforma la risposta in un errore: il piano è già tutto nel testo in Markdown, e il contratto dice che il PDF è un di più (se la sua creazione fallisce, l'agente manda `null`).

### D3. Schema `Allegato` nell'API
`Messaggio.allegato: Allegato | None`, con `Allegato(nome, tipo, contenuto_base64)` modello Pydantic, così il formato compare in `/docs`. Il backend non decodifica il base64: lo fa il frontend.

### D4. Pulsante di download sotto la risposta
Sotto fonti e strumenti, `st.download_button` con il nome e il tipo dell'allegato e i byte ottenuti con `base64.b64decode`. Il pulsante usa `on_click="ignore"`, così il download non fa rieseguire la pagina, ed è disattivato durante l'attesa come tutti gli altri comandi. Se il base64 non si decodifica, al posto del pulsante compare un avviso breve.

### D5. Titolo della direttiva nelle fonti
`riga_fonte` scrive `direttiva 7 · Il sale? Meno è meglio` se c'è il titolo, solo `direttiva 7` se manca. Il numero può arrivare come intero o come testo: si stampa così com'è.

### D6. Compose: Qdrant ed embedding per il container dell'agente
Nel servizio `agente`: `QDRANT_URL: http://qdrant:6333` ed `EMBEDDING_BASE_URL: http://host.docker.internal:1234/v1` in `environment` (prevalgono sul `.env`, che contiene gli indirizzi per l'esecuzione dall'host), più `depends_on: [qdrant]`. Gli altri valori della ricerca arrivano dal `.env`.

### D7. Ingestion dall'host
L'ingestion si esegue una volta, dall'host, verso la porta 6333 già pubblicata (decisione del Retrieval, `retrieval/README.md`). Il README dell'Applicazione la elenca tra i prerequisiti dell'avvio e rimanda a `retrieval/README.md` per i dettagli, senza copiarli.

## Risks / Trade-offs

- **Conversazioni più pesanti da leggere** → `GET /conversazioni/{id}` restituisce anche i PDF (circa 20 KB l'uno). Con pochi piani per conversazione resta trascurabile.
- **Compose senza `retrieval/` sul branch `feature/app`** → le righe aggiunte non servono finché il Dockerfile dell'agente non copia `retrieval/`; la prova del sistema completo si fa sul branch di integrazione.
