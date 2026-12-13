# Proposal

## Why

Il 13/12/2026 la parte Retrieval ha pubblicato il change `rag-ingestion-baseline` (branch `feature/rag`). Nel suo risultato di ricerca `direttiva` è un **intero** da 1 a 13 e c'è un campo in più, `titolo_direttiva` (es. «Il sale? Meno è meglio»). L'agente invece dichiara `direttiva` come stringa nello schema pubblicato di `POST /chat` (`api/schemi.py`, `Fonte.direttiva: str | None`), che è il contratto 2 usato dall'Applicazione. `/chat` non va in errore, perché restituisce il risultato senza validarlo; ma con `direttiva` uguale a 7 la risposta non rispetta più lo schema (`RispostaChat.model_validate` fallisce), un backend che valida con quello schema rifiuterebbe le fonti, e `titolo_direttiva` non arriva all'interfaccia.

Il formato della direttiva è ancora una domanda aperta del Retrieval (design D14). Questa modifica rende l'agente compatibile con **entrambe** le scelte, così l'integrazione non dipende dai tempi della decisione.

## What Changes

- **Fonti di `POST /chat`** (contratto 2): `direttiva` accetta un intero o una stringa; nuovo campo facoltativo `titolo_direttiva` (stringa o `null`). È un'aggiunta compatibile: chi legge le fonti come prima continua a funzionare.
- **Controllo delle citazioni** (`grafo/citazioni.py`): le fonti copiano anche `titolo_direttiva` dal passaggio, `null` se manca.
- **Prova da terminale** (`grafo/prova.py`): le fonti mostrano direttiva e titolo, se presenti.
- **Test** con uno strumento di ricerca finto che restituisce esattamente il formato di `feature/rag`, dal grafo fino alla risposta HTTP.
- **Contratto 2** in `docs/contratti.md` e copia nel README. Il contratto 1 lo aggiorna il Retrieval, come previsto nel suo design.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `controllo-citazioni`: le fonti includono `titolo_direttiva` e `direttiva` può essere un numero.

## Impact

- Codice: `agente/api/schemi.py`, `agente/grafo/citazioni.py`, `agente/grafo/prova.py`, test in `agente/tests/`.
- Documenti: `docs/contratti.md` (contratto 2, campo `fonti`), `README.md`, `docs/agente.md`.
- Applicazione: il backend di Brandon deve accettare `direttiva` intera nelle fonti, se la dichiara come stringa. Il messaggio è già pronto.
- Nessuna modifica a server MCP, grafo, prompt o casi di prova.
