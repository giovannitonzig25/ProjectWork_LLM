# Proposal

## Why

Nella serie dei casi di prova del 10/12/2026 alle 15:54 il router ha rifiutato «Posso mangiare le Kinder Cards?», detto dopo «Sono allergico alla frutta a guscio.», con il motivo «oggetto non identificabile come prodotto alimentare del catalogo». Nelle 3 ripetizioni successive il caso è stato superato: il difetto si è visto **1 volta su 4** (compito #18).

Il router non vede il catalogo e l'ambito parla di «prodotti alimentari confezionati del catalogo». Un nome commerciale che non sembra un alimento, come «Cards» (carte), può quindi essere scambiato per un oggetto non alimentare. Riconoscere un prodotto spetta agli strumenti, non al router.

## What Changes

- In `agente/config/ambito.txt`, nella sezione IN AMBITO, una voce che dice che i prodotti indicati con il nome commerciale o la marca sono in ambito anche se il nome non fa pensare a un alimento: il router non conosce il catalogo e la ricerca la fa l'assistente. L'esempio usa nomi diversi da quelli del caso di prova.
- Un test che legge il file e verifica la presenza della regola.
- Solo configurazione: codice del router, prompt dell'agente, strumenti e contratti non cambiano (come D21).

## Capabilities

### New Capabilities
<!-- nessuna -->

### Modified Capabilities
- `router-ambito`: nuovo requisito sui prodotti nominati con il nome commerciale, in ambito anche quando il nome non sembra un alimento.

## Impact

- Configurazione: `agente/config/ambito.txt`.
- Test: `agente/tests/test_router.py`.
- Documentazione: `docs/agente.md` (decisione D24, diario, #18, limiti noti).
- Il file dell'ambito entra nel prompt del router a ogni turno: qualche decina di token in più, trascurabile con un contesto di 8192.
- Rischio: un ambito più largo potrebbe far passare richieste davvero fuori ambito che nominano una marca. Lo controllano i 3 casi fuori ambito della serie completa.
