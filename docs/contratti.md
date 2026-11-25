# Contratti di interfaccia

> **Bozza, da concordare col gruppo.** Questo file è l'unica fonte dei contratti tra le sezioni. Chi lo modifica fa merge su `dev` e avvisa il gruppo.

## 1. Retrieval → Agente: `cerca_linee_guida`
Stato: **da concordare**

- Input: `query` (testo), `k` (numero di passaggi), filtro facoltativo `direttiva`.
- Output, uno per passaggio: `id` stabile, `testo`, `direttiva`, `sezione`, `pagina`, `punteggio`.
- Soglie di punteggio: punto di partenza 0.6 / 0.3 (Lez. 8), da tarare.
- Da decidere: quale server MCP lo espone (quello del retrieval o quello dell'agente).

## 2. Applicazione → Agente: API HTTP
Stato: **da concordare**

- Input: cronologia della conversazione (l'agente è stateless).
- Output:
  - `risposta`: Markdown
  - `fonti`: lista di documento, sezione, pagina
  - `strumenti`: lista di nome, argomenti, esito, durata
  - `errore`: eventuale

## 3. Schema del catalogo prodotti
Stato: **da concordare**

- Campi minimi: codice a barre, nome, marca, categoria, Nutri-Score, valori per 100 g (energia, grassi, zuccheri, sale, proteine).
- Allergeni: si conservano i campi di Open Food Facts `allergens_tags` e `traces_tags`.
- Da decidere: SQLite nel container dell'agente o tabella in PostgreSQL; chi scrive lo script di acquisizione.
