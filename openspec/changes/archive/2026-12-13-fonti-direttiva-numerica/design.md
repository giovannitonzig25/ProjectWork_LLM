# Design

## Context

- Il risultato di `cerca_linee_guida` arriva al grafo come JSON. `grafo.passaggi_citabili` indicizza i passaggi per `id` senza controllarne i campi; `citazioni.fonti` copia `documento`, `direttiva`, `sezione` e `pagina` dei passaggi citati e verificati.
- `POST /chat` restituisce il risultato con `JSONResponse`, senza validarlo; il modello Pydantic `RispostaChat` (con `Fonte`) serve allo schema OpenAPI, cioè al contratto 2 che usa l'Applicazione. Lì `direttiva` è `str | None`: Pydantic 2 non converte un intero in stringa, quindi con il valore 7 la risposta non rispetta lo schema (`ValidationError`).
- Formato del Retrieval (`feature/rag`, design D14): `{"id": "d7-s1-c1", "documento": "…", "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "COME COMPORTARSI", "pagina": 101, …}`.

## Goals / Non-Goals

**Goals:** `/chat` funziona con le fonti del Retrieval sia con `direttiva` intera sia con una stringa; il titolo della direttiva arriva all'interfaccia.

**Non-Goals:** integrare il server MCP del Retrieval (non esiste ancora); cambiare il contratto 1; altri campi del passaggio (`pagina_fine`, `punteggio`, `contiene_tabella`…), che non servono alle fonti.

## Decisions

### D1. `direttiva: int | str | None`
- Accetta il formato del Retrieval e quello attuale del contratto 1, senza conversioni: l'interfaccia riceve il valore come arriva dallo strumento.
- *Alternativa scartata*: convertire sempre in stringa nel codice dell'agente. Funzionerebbe, ma nasconderebbe il tipo deciso dal Retrieval e renderebbe il contratto 2 diverso dal contratto 1.

### D2. `titolo_direttiva` facoltativo nelle fonti
- Sempre presente nelle fonti, `null` se il passaggio non lo ha, come già `documento`.
- *Alternativa scartata*: comporre nell'agente una stringa unica «7 · Il sale? Meno è meglio». Mescola presentazione e dati; l'interfaccia decide come mostrarli.

### D3. Test con il formato reale del Retrieval
- Uno strumento finto `cerca_linee_guida` restituisce un risultato copiato dal design di `feature/rag`. Il test passa dal grafo alla risposta HTTP e valida il corpo con `RispostaChat`, cioè con lo schema pubblicato.

## Risks / Trade-offs

- [Il Retrieval sceglie un formato ancora diverso] → La modifica è piccola e i test con il formato reale lo segnalerebbero subito.
- [Il backend dell'Applicazione dichiara `direttiva` come stringa] → Il messaggio per Brandon chiede `int | str | None` e il campo `titolo_direttiva`.
