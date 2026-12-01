# Contratti di interfaccia

> **Bozza, da concordare col gruppo.** Questo file è l'unica fonte dei contratti tra le sezioni. Chi lo modifica fa merge su `dev` e avvisa il gruppo.

## 1. Retrieval → Agente: `cerca_linee_guida`
Stato: **da concordare**

- Input: `query` (testo), `k` (numero di passaggi), filtro facoltativo `direttiva`.
- Output, uno per passaggio: `id` stabile, `testo`, `direttiva`, `sezione`, `pagina`, `punteggio`.
- Soglie di punteggio: punto di partenza 0.6 / 0.3 (Lez. 8), da tarare.
- Server MCP: **deciso, server separato del Retrieval** (stdio, in `retrieval/`), avviato nel container dell'agente accanto al server `prodotti`. Il client MCP dell'agente carica gli strumenti di entrambi.

## 2. Applicazione → Agente
Stato: **proposta** (Agente, change OpenSpec `grafo-agente`). Il formato è quello della funzione `esegui_turno` in `agente/grafo/turno.py`; l'endpoint HTTP che lo espone (`POST /chat`) arriverà nel passo 3 dell'Agente con lo stesso corpo.

L'agente è **stateless**: a ogni richiesta riceve la cronologia della sola conversazione selezionata e non ricorda nulla tra una richiesta e l'altra.

### Ingresso
```json
{"messaggi": [
  {"ruolo": "utente", "contenuto": "Sono allergico alla frutta a guscio."},
  {"ruolo": "assistente", "contenuto": "Ne terrò conto. Quale prodotto ti interessa?"},
  {"ruolo": "utente", "contenuto": "Posso mangiare le Kinder Cards?"}
]}
```
- `ruolo`: solo `utente` o `assistente`. L'**ultimo** messaggio deve essere dell'utente. Il `contenuto` è un testo non vuoto.
- Le risposte precedenti dell'agente vanno rimandate **così come sono state ricevute** (il campo `risposta`), note comprese.

### Uscita
Esempio reale (modello simulato, strumento e catalogo reali):
```json
{
  "risposta": "Le **Kinder Cards** (8000500269169) non contengono frutta a guscio tra gli ingredienti, ma la riportano nelle **tracce**: con un'allergia è meglio evitarle. Verifica sempre l'etichetta.",
  "fonti": [],
  "strumenti": [
    {"nome": "verifica_allergeni",
     "argomenti": {"codice_a_barre": "8000500269169", "allergeni": ["frutta a guscio"]},
     "esito": "ok", "durata_ms": 17}
  ],
  "errore": null
}
```
| Campo | Contenuto |
|---|---|
| `risposta` | testo Markdown da mostrare. Se la risposta cita fonti non verificate, termina con una nota «⚠ … non risulta dai risultati della ricerca» |
| `fonti` | solo i passaggi citati **e verificati**: `{"id", "documento", "direttiva", "sezione", "pagina"}` (`documento` può essere `null`). Lista vuota se non ci sono citazioni |
| `strumenti` | strumenti eseguiti nel turno, in ordine: `nome`, `argomenti`, `esito` (`ok`, `nessun_risultato`, `troppi_risultati`, `errore`), `durata_ms`. Utile per il pannello facoltativo "strumenti utilizzati" |
| `errore` | `null` se il turno è riuscito; altrimenti `{"codice", "messaggio"}` con `risposta` vuota |

Codici di `errore` (il `messaggio` è già in italiano e si può mostrare all'utente nella conversazione):
| Codice | Quando |
|---|---|
| `richiesta_non_valida` | cronologia vuota, ruolo sconosciuto, contenuto vuoto, ultimo messaggio non dell'utente |
| `modello_non_raggiungibile` | LM Studio spento, nessun modello caricato, timeout |
| `strumenti_non_disponibili` | un server MCP non si avvia |
| `errore_interno` | configurazione mancante (es. `LLM_MODELLO`) o errore imprevisto |

Le richieste fuori ambito (es. meteo, diete per patologie) **non** sono errori: hanno `errore: null` e una `risposta` di rifiuto motivato.

## 3. Catalogo prodotti e strumenti `cerca_prodotto` / `verifica_allergeni`
Stato: **proposta** (Agente, change OpenSpec `catalogo-e-mcp-prodotti`)

### Dove sta e chi lo genera
- **SQLite** nel container dell'agente (`agente/data/catalogo.db`, percorso in `CATALOGO_DB_PATH`), fuori da Git.
- Lo genera **una volta** lo script `agente/catalogo/acquisizione.py` (parte Agente). A runtime nessuno chiama Open Food Facts.
- Le altre parti non leggono il catalogo direttamente: passano dagli strumenti MCP.

### Tabella `prodotti`
| Colonna | Tipo | Note |
|---|---|---|
| `codice_a_barre` | TEXT, chiave | solo cifre |
| `nome`, `marca` | TEXT | `marca` può essere NULL |
| `categoria` | TEXT | `biscotti`, `cereali`, `yogurt`, `bevande` |
| `nutriscore` | TEXT | `a`–`e`, NULL se assente |
| `energia_kcal`, `grassi`, `zuccheri`, `sale`, `proteine` | REAL | per 100 g; **NULL se assente, mai 0** |
| `allergens_tags`, `traces_tags` | TEXT (lista JSON) | tag Open Food Facts, es. `["en:nuts"]` |
| `allergeni_verificabili` | INTEGER 0/1 | 1 solo se Open Food Facts ha `en:ingredients-completed` |
| `scaricato_il` | TEXT | data ISO |

### Server MCP `prodotti` (stdio)
Avvio: `python -m mcp_prodotti.server` dalla cartella `agente/`. Ogni risultato è un oggetto JSON con `esito` (`ok` | `nessun_risultato` | `troppi_risultati` | `errore`) e `messaggio`. I risultati con dati di prodotto hanno anche `avvertenza` (dati inseriti da volontari, verificare l'etichetta).

**`cerca_prodotto(nome?, codice_a_barre?, categoria?)`**: esattamente uno tra `nome` e `codice_a_barre`.
```json
{"esito": "ok", "messaggio": "Trovato 1 prodotto.",
 "prodotti": [{"codice_a_barre": "7622300336738", "nome": "Oreo Original", "marca": "Oreo",
               "categoria": "biscotti", "nutriscore": "e",
               "valori_100g": {"energia_kcal": 472.0, "grassi": 19.0, "zuccheri": 35.0, "sale": 0.76, "proteine": 5.6}}],
 "avvertenza": "..."}
```
- `nessun_risultato`: `"prodotti": []`.
- `troppi_risultati` (oltre `CATALOGO_MAX_RISULTATI`, default 5): `totale` e `candidati` (codice, nome, marca), senza valori.

**`verifica_allergeni(codice_a_barre, allergeni)`**: `allergeni` con i nomi italiani dei 14 allergeni UE (`glutine`, `crostacei`, `uova`, `pesce`, `arachidi`, `soia`, `latte`, `frutta a guscio`, `sedano`, `senape`, `sesamo`, `anidride solforosa e solfiti`, `lupini`, `molluschi`).
```json
{"esito": "ok", "messaggio": "...",
 "prodotto": {"codice_a_barre": "8000500269169", "nome": "Kinder Cards Confezione da 5", "marca": "Kinder"},
 "allergeni_verificabili": true,
 "risultati": [{"allergene": "frutta a guscio", "esito": "tracce", "campo": "traces_tags"}],
 "avvertenza": "..."}
```
- `esito` per allergene: `presente` (campo `allergens_tags`) | `tracce` (`traces_tags`) | `assente` (`allergens_tags+traces_tags`) | `non verificabile` (`null`, quando `allergeni_verificabili` è falso: **mai `assente`**).
- Prodotto inesistente: `nessun_risultato`, senza `risultati`. Nome di allergene sconosciuto: `errore` con l'elenco dei nomi validi.
