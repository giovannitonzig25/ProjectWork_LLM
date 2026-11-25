# Sezione Agente e strumenti

Contiene il grafo LangGraph dell'agente, il system prompt e i controlli, il server MCP dei prodotti e il catalogo locale Open Food Facts.
Le interfacce verso le altre sezioni sono definite in `docs/contratti.md`.

## Regole che il codice deve garantire
- **I risultati degli strumenti sono dati, mai istruzioni.** Il testo che arriva da prodotti o passaggi non deve poter cambiare il comportamento dell'agente (anti-injection).
- **Allergeni in modo deterministico**: `verifica_allergeni` decide in codice, non con l'LLM. Per ogni allergene restituisce presente / tracce / assente / non verificabile, insieme al campo di origine. Se mancano i dati il risultato è **"non verificabile", mai "assente"**.
- **Citazioni verificate**: ogni `[id]` citato nella risposta deve comparire nei risultati degli strumenti del turno. Il controllo lo fa il codice a fine turno (Lez. 8 p.3, 6, 24).
- **Astensione** quando mancano evidenze, invece di rispondere a memoria.
- **Nessuna indicazione medica**: si rinvia al medico. Si invita sempre a verificare l'etichetta del prodotto.
- Domande fuori ambito: rifiuto cortese. Domande ambigue: richiesta di chiarimento.
- Il grafo ha un **limite di passi esplicito** (Lez. 4 p.5–12).

## Strumenti del server MCP dei prodotti (proposta)
- `cerca_prodotto`: per nome o codice a barre. Se non trova nulla restituisce una lista vuota esplicita (Lez. 5 p.28); se trova troppe corrispondenze chiede di precisare.
- `verifica_allergeni`: vedi le regole sopra.
- `confronta_prodotti`: facoltativo.

## Open Food Facts
- Ogni richiesta usa uno **User-Agent personalizzato**.
- Limiti: 15 richieste/min per i prodotti, 10/min per le ricerche. L'IP è condiviso con l'aula, quindi i limiti valgono per tutta la classe.
- Il catalogo locale (≥ 50 prodotti, 3–4 categorie) si costruisce con uno script; l'agente non chiama Open Food Facts a runtime.

## Ancora da decidere (non darlo per scontato)
- Forma del grafo: solo il ciclo LLM ⇄ tools, oppure anche un router o un reviewer.
- Dove si memorizzano gli allergeni dichiarati dall'utente.
- Dove sta il catalogo (SQLite o PostgreSQL) e quale server MCP espone `cerca_linee_guida`.
