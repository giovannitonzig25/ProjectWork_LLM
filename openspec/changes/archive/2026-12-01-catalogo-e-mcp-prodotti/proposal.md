# Proposal

## Why

L'agente della traccia C deve confrontare prodotti e verificare allergeni basandosi su dati reali, ma la specifica (Spec §4.3) vieta di interrogare Open Food Facts a runtime: i limiti per IP (15 req/min prodotti, 10 req/min ricerche) sono condivisi da tutta l'aula. Serve quindi un catalogo locale e un server MCP che lo esponga all'agente. È il primo step perché non richiede il modello LLM (ancora da scegliere) ed è testabile senza servizi.

## What Changes

- Nuovo **script di acquisizione** in `agente/` che, eseguito una sola volta, scarica da Open Food Facts almeno 50 prodotti in 4 categorie (biscotti, cereali da colazione, yogurt, bevande), con User-Agent personalizzato e rispettando i limiti di frequenza, e li salva in un **catalogo SQLite** locale (fuori da Git).
- Nuovo **server MCP `prodotti`** (`fastmcp`, trasporto stdio) con due strumenti:
  - `cerca_prodotto`: ricerca per nome o per codice a barre, con filtro facoltativo per categoria; lista vuota esplicita; richiesta di precisare se le corrispondenze sono troppe.
  - `verifica_allergeni`: confronto **deterministico** tra gli allergeni dichiarati dall'utente e i campi `allergens_tags` / `traces_tags` del prodotto; esito per allergene `presente` / `tracce` / `assente` / `non verificabile`, mai `assente` se mancano i dati.
- Log di una riga per ogni chiamata a strumento (nome, argomenti, esito, durata).
- Configurazione (percorso del DB, User-Agent, limiti, soglia "troppe corrispondenze") letta da variabili d'ambiente, con voci in `.env.example`.
- Test senza servizi: logica degli strumenti su un catalogo SQLite di prova e server MCP interrogato in memoria; script di acquisizione testato con client HTTP finto.
- Aggiornamento del **contratto 3** in `docs/contratti.md` (schema del catalogo, SQLite nel container dell'agente) da concordare col gruppo.

Fuori da questo change: grafo LangGraph, system prompt, endpoint HTTP dell'agente, `confronta_prodotti`, `cerca_linee_guida` (server MCP del Retrieval), Dockerfile.

## Capabilities

### New Capabilities
- `catalogo-prodotti`: acquisizione una tantum da Open Food Facts nel rispetto dei limiti e schema del catalogo locale dei prodotti.
- `strumenti-prodotti`: strumenti MCP `cerca_prodotto` e `verifica_allergeni` sul catalogo locale, con formati di risultato e condizioni di errore.

### Modified Capabilities
<!-- Nessuna: non esistono ancora spec nel progetto. -->

## Impact

- Nuovo codice in `agente/` (script di acquisizione, accesso al catalogo, server MCP, test).
- Nuove dipendenze, tutte nello stack del corso: `fastmcp`, `httpx` (client HTTP per lo script), `pytest`. SQLite è nella libreria standard (`sqlite3`).
- `docs/contratti.md`: contratto 3 passa da "da concordare" a proposta concreta; va annunciato al gruppo.
- `.env.example` (nuovo). Il file del catalogo è già escluso da Git dalla regola `*.db` del `.gitignore`.
- Nessun impatto a runtime su altri componenti: Applicazione e Retrieval non sono toccati.
