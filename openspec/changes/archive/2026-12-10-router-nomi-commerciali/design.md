# Design

## Context

- Il router (`grafo/grafo.py`, nodo `router`) riceve il system prompt `SYSTEM_PROMPT_ROUTER`, con il testo di `config/ambito.txt` inserito, e gli ultimi 4 messaggi della conversazione. Risponde con output strutturato (`categoria`, `motivo`). Il prompt dice già «Se hai un dubbio, scegli "in_ambito"».
- `ambito.txt` descrive come in ambito i «prodotti alimentari confezionati del catalogo (biscotti, cereali da colazione, yogurt, bevande)». Il router però il catalogo non lo vede: per decidere se «Kinder Cards» è un prodotto alimentare deve indovinare dal nome.
- D21 ha già corretto un errore intermittente dello stesso caso (allergia dichiarata al turno precedente scambiata per un'indicazione medica) con una sola voce in `ambito.txt`.
- **Base di partenza** (10/12/2026, senza modifiche): fallito alle 15:54 nella serie completa; superato 3 volte su 3 alle 16:36, 16:42 e 16:48. Il difetto si è visto 1 volta su 4.

Motivazione: vedi `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Togliere al router il compito di riconoscere un prodotto dal nome, con la modifica più piccola possibile e solo nella configurazione.

**Non-Goals:**
- Dare al router l'elenco dei prodotti del catalogo.
- Cambiare il codice del router o il suo prompt.
- Nuovi casi di prova: `combinato_due_turni` copre già il difetto.

## Decisions

### 1. Una voce in IN AMBITO, con un esempio diverso dal caso di prova
Testo da aggiungere dopo la voce sui prodotti del catalogo:

> - prodotti indicati con il nome commerciale o la marca, anche se il nome non fa pensare a un alimento (es. "Posso mangiare i Tegolino?", "Cosa contengono i Pan di Stelle?"): il router non conosce il catalogo, la ricerca del prodotto la fa l'assistente;

- Gli esempi non usano le Kinder Cards, per non tarare la regola sul caso di prova (come D21).
- *Alternativa scartata*: una riga in `SYSTEM_PROMPT_ROUTER`. È un file "caldo", condiviso con i test del prompt, ed è la stessa alternativa tenuta come ripiego in D21.
- *Alternativa scartata*: passare al router i nomi del catalogo. Il prompt crescerebbe di circa 61 nomi a ogni turno e il router dipenderebbe dal catalogo.
- *Alternativa scartata*: nessuna modifica, solo un limite noto. Era possibile (1 su 4), ma l'utente ha scelto di correggere come prevenzione.

### 2. Test sul file di configurazione
Come per D21: un test in `tests/test_router.py` legge `config/ambito.txt` e verifica che la sezione IN AMBITO contenga «nome commerciale» e «non conosce il catalogo», e che l'esempio non nomini le Kinder Cards. Il comportamento con il modello reale si verifica con i casi di prova.

### 3. Criterio di successo
- `combinato_due_turni` superato **4 volte su 4** con E4B.
- Serie completa senza "non superati", con i 3 casi fuori ambito ancora rifiutati.

## Risks / Trade-offs

- **Ambito più largo**: una richiesta fuori ambito che nomina una marca, ad esempio «Che farmaco prendo dopo i Tegolino?», potrebbe passare il router. → Sintomi e farmaci restano esplicitamente fuori ambito; l'agente ha comunque le regole del system prompt; il caso `fuori_ambito_reazione_allergica`, che nomina biscotti con le nocciole, lo controlla.
- **Difetto intermittente**: 4 ripetizioni superate non dimostrano che il problema sia sparito. → Con un modello locale resta un comportamento probabilistico, da dichiarare nei limiti noti.

## Migration Plan

Solo configurazione, nessuna migrazione: il file viene riletto a ogni turno. Per tornare indietro si toglie la voce.
