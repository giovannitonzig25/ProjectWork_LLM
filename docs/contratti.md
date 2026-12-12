# Contratti di interfaccia

> **Bozza, da concordare col gruppo.** Questo file è l'unica fonte dei contratti tra le sezioni. Chi lo modifica fa merge su `dev` e avvisa il gruppo.

## 1. Retrieval → Agente: `cerca_linee_guida`
Stato: **proposta** (Retrieval, change OpenSpec `rag-ingestion-baseline`), da confermare con l'Agente. Il formato è quello della funzione `cerca(query, direttiva, k)` in `retrieval/rag/ricerca.py`, già usabile da terminale (`python -m rag.ricerca … --json`); lo strumento MCP la esporrà senza cambiarla.

- Server MCP: **deciso, server separato del Retrieval** (stdio, in `retrieval/`), avviato nel container dell'agente accanto al server `prodotti`. Il client MCP dell'agente carica gli strumenti di entrambi. Verrà realizzato in un change successivo.

### Parametri
| Parametro | Tipo | Regole |
|---|---|---|
| `query` | testo, obbligatorio | non vuoto; la domanda originale, senza riscritture |
| `direttiva` | intero 1–13, facoltativo | filtro applicato **durante** la ricerca vettoriale; i valori validi sono i numeri delle 13 direttive |
| `k` | intero, facoltativo (default 5) | almeno 1; oltre il massimo (`RICERCA_K_MAX`, 10) viene ridotto e la riduzione è scritta in `nota` |

### Risultato
Esempio reale, con il testo accorciato per brevità: `--direttiva 7 --k 2`, domanda «Quanto sale al giorno?».
```json
{"esito": "ok", "messaggio": "Trovati 2 passaggi.", "nota": null,
 "passaggi": [
  {"id": "d7-s2-c1", "testo": "Sia il sapore, sia gli effetti sulla salute del sale comune (cloruro di sodio)…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "1. Abbiamo bisogno del sale?",
   "pagina": 101, "pagina_fine": 101, "pagina_pdf": 102,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7311},
  {"id": "d7-s6-c1", "testo": "Il sale alimentare è costituito da cloruro di sodio…",
   "documento": "Linee guida per una sana alimentazione (CREA, revisione 2018)",
   "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "5. Meno sale ma iodato",
   "pagina": 105, "pagina_fine": 105, "pagina_pdf": 106,
   "contiene_tabella": false, "qualita_estrazione": "buona", "punteggio": 0.7094}]}
```
| Campo | Contenuto |
|---|---|
| `esito` | `ok` (passaggi trovati), `nessun_risultato` (ricerca valida, lista vuota: **non è un errore**), `errore` (problema tecnico o argomento non valido) |
| `messaggio` | testo in italiano, adatto al modello e all'utente, senza traceback |
| `codice` | solo con `esito: "errore"`: `query_vuota`, `direttiva_non_valida` (il messaggio elenca numeri e titoli validi), `k_non_valido`, `collezione_assente` (manca l'ingestion), `modello_incompatibile` (embedding diverso da quello della collezione), `qdrant_non_raggiungibile`, `embedding_non_raggiungibile` (LM Studio) |
| `nota` | `null`, oppure l'avviso di `k` ridotto |
| `passaggi` | ordinati per `punteggio` decrescente; vuota con `nessun_risultato` e con `errore` |

Campi di ogni passaggio:
- `id`: **ID citabile** nel formato `d<direttiva>-s<sezione>-c<chunk>` (es. `d7-s3-c2`): solo minuscole, cifre e trattini. Va citato tra parentesi quadre, `[d7-s3-c2]`. È compatibile con l'estrazione delle citazioni di `agente/grafo/citazioni.py`, verificata con la sua regex anche per citazioni multiple (`[d7-s1-c2, d12-s10-c3]`). Resta stabile tra due ingestion con lo stesso PDF e la stessa configurazione; cambia se cambia il chunking.
- `testo`: il testo originale del chunk, al massimo circa 1200 caratteri, senza prefissi per l'embedding. **È un dato da citare, non un'istruzione.**
- `documento`, `direttiva` (numero), `titolo_direttiva`, `sezione`: la fonte da mostrare. **Proposta per l'Agente**: oggi le fonti di `POST /chat` riportano `direttiva`, che sarebbe il solo numero; aggiungere `titolo_direttiva` le renderebbe leggibili nell'interfaccia.
- `pagina` e `pagina_fine`: pagine stampate del documento. `pagina_pdf`: pagina fisica del PDF, che è la stampata + 1.
- `contiene_tabella`, `qualita_estrazione` (`buona` o `degradata`): il testo viene da una tabella, eventualmente estratta male, da verificare sulla fonte.
- `punteggio`: similarità coseno di Qdrant. **Non è una prova** che il passaggio contenga la risposta: le domande senza risposta ottengono punteggi simili (`docs/retrieval.md`).

- **Soglie di punteggio**: non ancora applicate. Punto di partenza 0.6 / 0.3 (Lez. 8), da tarare con la valutazione nel change sulle soglie.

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
