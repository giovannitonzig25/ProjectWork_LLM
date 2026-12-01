# Proposal

## Why

Il catalogo e il server MCP `prodotti` funzionano, ma manca l'agente che li usa: il ciclo che alterna chiamate al modello ed esecuzione degli strumenti, con condizione di arresto e numero massimo di iterazioni (Spec §1.1), e i controlli richiesti (astensione, citazioni verificate, fuori ambito). È il secondo passo della parte Agente. La scelta del modello LLM resta aperta: il grafo si costruisce e si testa con un modello finto.

## What Changes

- Nuovo **grafo LangGraph in forma B** (decisione D7 in `docs/agente.md`):
  - nodo **router**: classifica la richiesta come in ambito o fuori ambito con output strutturato (`categoria`, `motivo`); l'ambito è descritto in un file di configurazione (Lez. 6 step 1);
  - nodo **rifiuto**: risposta cortese e motivata per le richieste fuori ambito, senza eseguire l'agente;
  - nodo **modello**: LLM con system prompt e strumenti collegati;
  - nodo **strumenti** scritto a mano: esegue le chiamate sui server MCP e produce un `ToolMessage` per ogni richiesta, anche in caso di errore (Lez. 5 p.22);
  - **limite di passi** come contatore nello stato, con messaggio chiaro al limite (Lez. 4 p.12);
  - nodo **controllo finale**, solo codice: verifica le citazioni `[id]` rispetto ai passaggi ricevuti nel turno, aggiunge una nota per quelle sconosciute senza modificare il testo (D14), costruisce le fonti dai soli id verificati e scrive l'esito nel log (Lez. 8 p.3, p.19, p.24).
- **System prompt** dell'agente con le regole di `CLAUDE.md` e della Spec §4.5.
- **Client MCP multi-server**: carica gli strumenti dai server elencati in un file di configurazione. Oggi c'è `prodotti`; quello del Retrieval (`cerca_linee_guida`) si aggiunge senza cambiare il codice.
- **Modello** via `ChatOpenAI` verso LM Studio, con URL, nome del modello e parametri letti da variabili d'ambiente.
- Funzione d'ingresso **`esegui_turno(cronologia)`**, che restituisce il formato del **contratto 2** (`risposta`, `fonti`, `strumenti`, `errore`). Il passo 3 (API HTTP) la esporrà.
- **Errori espliciti**: modello non raggiungibile, server MCP non avviabili, strumento sconosciuto o fallito, limite raggiunto. Mai un traceback verso l'utente.
- **Test senza servizi**: modello finto con risposte programmate, strumenti finti (compreso un `cerca_linee_guida` conforme al contratto 1) e il server `prodotti` reale via stdio.
- **Script di prova reale** da usare con LM Studio quando sarà scelto il modello.
- Aggiornamento del **contratto 2** in `docs/contratti.md` con il formato concreto.

Fuori da questo change: endpoint HTTP, endpoint di stato e Dockerfile (passo 3); revisore (estensione futura, descritta in `docs/agente.md`); riassunto della cronologia; scelta del modello; server MCP del Retrieval.

## Capabilities

### New Capabilities
- `router-ambito`: classificazione delle richieste in ambito o fuori ambito e rifiuto motivato senza eseguire l'agente.
- `ciclo-agente`: ciclo modello ⇄ strumenti MCP con system prompt, limite di passi, gestione degli errori e funzione d'ingresso del turno nel formato del contratto 2.
- `controllo-citazioni`: verifica deterministica delle citazioni a fine turno, nota per le citazioni sconosciute, elenco delle fonti verificate e log dell'esito.

### Modified Capabilities
<!-- Nessuna: le capability catalogo-prodotti e strumenti-prodotti non cambiano. -->

## Impact

- Nuovo codice in `agente/grafo/` e nuovi file di configurazione in `agente/config/` (ambito, elenco dei server MCP).
- Nuove dipendenze, tutte nello stack del corso: `langgraph`, `langchain-openai`, `langchain-mcp-adapters`. Per compatibilità con quest'ultima, **fastmcp passa da 4.2.6 a 3.4.11** (già fatto e verificato: il server `prodotti` è invariato e i suoi 60 test passano).
- `.env.example`: nuove variabili per il modello, il limite di passi e i percorsi di configurazione.
- `docs/contratti.md`: contratto 2 da "da concordare" a proposta concreta. Interessa l'Applicazione.
- `docs/agente.md` aggiornato a ogni gruppo di task.
- Nessun impatto sul codice delle altre parti.
