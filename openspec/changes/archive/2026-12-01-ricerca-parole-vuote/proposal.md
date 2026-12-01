# Proposal

## Why

`cerca_prodotto` per nome restituisce un prodotto solo se **ogni** parola cercata compare nel nome o nella marca. Il modello però passa allo strumento il nome come lo scrive l'utente, con articoli e preposizioni. Nella prova del 01/12/2026, «...lo Yogurt fior fiore **della** Coop?» è diventato `nome="Yogurt fior fiore della Coop"` e la ricerca ha risposto `nessun_risultato`, perché la parola «della» non compare nel prodotto «Yogurt fior fiore», marca «Coop fiorfiore».

Capita con molte formulazioni naturali: «i biscotti di Mulino Bianco», «lo yogurt al miele», «il succo dell'Esselunga». L'agente dice allora che il prodotto non c'è, anche se è nel catalogo.

## What Changes

- Nella ricerca per nome, `cerca_prodotto` **ignora le parole vuote italiane**, cioè articoli, preposizioni semplici e articolate e le congiunzioni «e», «o», e tratta l'apostrofo come separatore: «dell'Esselunga» diventa «esselunga». Il confronto resta deterministico, nel codice.
- Se la ricerca contiene **solo** parole vuote, si usano le parole originali, così il comportamento non cambia nei casi limite.
- Il caso di prova `dati_non_verificabile` torna alla formulazione naturale «...lo Yogurt fior fiore della Coop?».

## Capabilities

### New Capabilities
Nessuna.

### Modified Capabilities
- `strumenti-prodotti`: il requisito "Ricerca per nome" ignora articoli, preposizioni e congiunzioni nelle parole cercate.

## Impact

- **Codice**: `agente/mcp_prodotti/strumenti.py`, nella preparazione delle parole della ricerca per nome. Test in `agente/tests/test_strumenti.py`.
- **Contratti**: il formato non cambia (contratto 3). La descrizione del parametro `nome` resta valida.
- **Casi di prova**: `casi.json`, con il caso riformulato. Si rieseguono i casi che usano la ricerca per nome.
