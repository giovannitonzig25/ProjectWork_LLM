# Proposal

## Why

Nella prova reale del 01/12/2026, alla domanda «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi?» Gemma 4 E4B ha chiesto all'utente il codice a barre invece di ricavarlo con `cerca_prodotto` e passarlo a `verifica_allergeni`. È il caso combinato della specifica (Spec §4.1, §6.2), e il comportamento è instabile: nella gara lo stesso modello aveva concatenato gli strumenti su una domanda simile.

Le cause sono nel testo che il modello riceve:
- il system prompt dice quali strumenti usare, ma non spiega come si ottiene il codice a barre da un nome;
- la regola «chiedi un chiarimento se non è chiaro di quale prodotto si parla» viene applicata anche quando il prodotto è nominato, ma senza codice;
- la descrizione di `verifica_allergeni` richiede il codice e non indica dove trovarlo.

## What Changes

- **System prompt dell'agente** (`grafo/prompt.py`):
  - **procedura esplicita** per i prodotti nominati senza codice: prima `cerca_prodotto` con il nome, poi gli altri strumenti con il codice trovato. Il codice MUST NOT essere chiesto all'utente né inventato. Se la ricerca trova pochi prodotti (esito `ok`, fino a 5), il modello usa gli strumenti su ciascuno; chiede di scegliere solo con `troppi_risultati`;
  - **definizione stretta di "richiesta ambigua"**: solo quando nessun prodotto è identificabile (es. «questo yogurt va bene?») oppure quando la ricerca trova troppi candidati. Un nome di prodotto senza codice non è ambiguo.
- **Descrizione dello strumento `verifica_allergeni`** (`mcp_prodotti/server.py`): una frase indica di ricavare il codice con `cerca_prodotto` quando l'utente nomina il prodotto senza codice. Il comportamento dello strumento e il contratto 3 non cambiano.
- **Verifica con il modello reale**:
  - prima della modifica si riproduce il difetto con 3 domande che nominano prodotti senza codice;
  - dopo la modifica si ripetono le stesse 3 domande e i 7 casi della gara (regola dei file "caldi" in `docs/agente.md`);
  - i risultati vanno nel diario.

## Capabilities

### New Capabilities
Nessuna.

### Modified Capabilities
- `ciclo-agente`: si aggiungono due requisiti, uno che restringe la definizione di richiesta ambigua (il requisito esistente "Regole del system prompt su sicurezza e dialogo" resta invariato) e uno sulla procedura per i prodotti nominati senza codice.
- `strumenti-prodotti`: il requisito "Server MCP dei prodotti" stabilisce che la descrizione di `verifica_allergeni` indichi come ottenere il codice a barre.

## Impact

- **Codice**: `agente/grafo/prompt.py` (testo del system prompt dell'agente) e `agente/mcp_prodotti/server.py` (solo la descrizione di `verifica_allergeni`). Test: `agente/tests/test_prompt.py`, `agente/tests/test_server_mcp.py`.
- **Costi**: il prompt si allunga di poche righe. Su CPU ogni token in più rallenta un po' la lettura del prompt, quindi il testo resta breve.
- **Contratti**: nessuna modifica. I formati degli strumenti (contratto 3) e del turno (contratto 2) restano uguali.
- **Altre parti**: nessuna. `prompt.py` è un file "caldo" della parte Agente: questa modifica è stata concordata con il responsabile e richiede di rifare i casi di prova.
- **Fuori perimetro**: `verifica_allergeni` che accetta un nome (alternativa C, che cambierebbe il contratto 3); esempi completi nel prompt (alternativa D); il system prompt del router.
