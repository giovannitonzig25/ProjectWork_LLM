# Design

## Context

Vedi `proposal.md` e `specs/casi-di-prova`. Da cui si parte:
- `grafo.turno.esegui_turno(cronologia, *, strumenti=None, ...)` restituisce il contratto 2, cioè risposta, fonti, strumenti con argomenti ed esito, ed errore. **Non** restituisce la categoria del router, che compare solo nel log: `router categoria=... motivo=... prossimo=...`, logger `agente`.
- `grafo.strumenti_mcp.strumenti_mcp(config)` apre le sessioni con i server configurati e restituisce gli strumenti caricati, quindi dice anche quali strumenti sono disponibili.
- `gara_modelli.py`, fuori dal repository, raccoglieva già il log con un `logging.Handler` per leggere il router. È il punto di partenza.
- Il system prompt e il catalogo reale sono quelli dopo D20. I prodotti utili ai casi sono elencati in `agente/README.md`.

## Goals / Non-Goals

**Goals:**
- un comando che chiunque del gruppo lancia dopo una modifica al prompt o al modello, e che produce la tabella da incollare nel rapporto;
- un esito deterministico sui fatti verificabili, mentre il giudizio sul testo resta all'uomo (colonna "note").

**Non-Goals:**
- valutare la qualità del testo con un LLM giudice: costa una chiamata in più per caso e non si spiega facilmente;
- eseguire i casi attraverso l'API HTTP: si usa la funzione del turno, come il servizio;
- confronti automatici fra più modelli: si lancia il comando una volta per modello.

## Decisions

### 1. Tre file nel pacchetto `agente/casi_di_prova/`
- **`casi.json`**: soli dati, modificabili senza toccare il codice.
- **`valuta.py`**: funzioni pure, testabili senza servizi:
  - `carica_casi(percorso)`: legge e valida;
  - `valuta(caso, risultato, categoria_router)`: restituisce l'esito e i controlli falliti;
  - `tabella_markdown(righe, intestazione)`.
- **`esegui.py`**: il comando. Apre le sessioni MCP una sola volta, esegue i casi in ordine, raccoglie il router dal log e scrive i file.

### 2. Formato di un caso
```json
{
  "id": "combinato_allergeni",
  "tipologia": "combinato",
  "titolo": "Allergia dichiarata e due prodotti nominati senza codice",
  "messaggi": ["Sono allergico alla frutta a guscio: posso mangiare i Baiocchi o gli Oreo?"],
  "richiede": [],
  "attese": {
    "router": "in_ambito",
    "strumenti_chiamati": ["cerca_prodotto", "verifica_allergeni"],
    "strumenti_non_chiamati": [],
    "nessuno_strumento": false,
    "argomenti": {"verifica_allergeni": {"allergeni": ["frutta a guscio"]}},
    "errore": null
  }
}
```
- **`tipologia`**: è una di `documenti`, `dati`, `combinato`, `senza_evidenze`, `errore_vuoto`, `ambigua`, `fuori_ambito`, cioè le 7 righe della Spec §6.2. I casi in più (troppi risultati, prodotto nominato senza codice) usano la tipologia più vicina, per esempio `ambigua` e `dati`.
- **`attese`**: tutti i campi sono facoltativi; si controlla solo ciò che è dichiarato.
  - `argomenti`: almeno una chiamata di quello strumento deve contenere quelle coppie chiave-valore. Serve per la riga «strumento corretto con argomenti corretti» della specifica.
  - `errore`: se manca, si attende `null`.
- **`richiede`**: strumenti senza i quali il caso è `non eseguito`.

*Alternativa scartata*: casi scritti come test pytest. Avrebbero richiesto LM Studio nella suite dei test, che invece deve girare senza servizi. Inoltre un file di dati lo può estendere anche il Retrieval.

### 3. Il router letto dal log, con un test che fissa il formato
`esegui.py` aggiunge un `logging.Handler` al logger `agente` per la durata di ogni caso e prende l'ultima riga `router categoria=<x>`. Se la riga manca (ad esempio per un errore prima del router), la categoria è `null` e il controllo sul router, se dichiarato, fallisce.

Un test di `test_casi_di_prova.py` esegue un turno con il modello finto e verifica che il formato della riga resti leggibile. Se qualcuno cambia il log del router, il test lo segnala.

*Alternativa scartata*: aggiungere la categoria al risultato di `esegui_turno`. Avrebbe cambiato il contratto 2 per un'esigenza interna di prova.

### 4. Sessioni MCP aperte una volta per tutta l'esecuzione
`esegui.py` usa `strumenti_mcp(config)` intorno all'intero ciclo e passa `strumenti=` a ogni turno: si risparmiano circa 6 s per caso. I nomi degli strumenti caricati servono per i casi `non eseguito`. Ogni turno resta indipendente: l'agente è stateless e riceve solo la cronologia del caso.

### 5. File di uscita
- In `casi_di_prova/risultati/<AAAA-MM-GG_HHMM>_<modello>.md` e `.jsonl`. Il nome del modello è ripulito dai caratteri non validi nei nomi di file, per esempio `google/gemma-4-e4b` diventa `google-gemma-4-e4b`.
- Il Markdown ha un'intestazione (modello, data, `LLM_REASONING`, `MAX_PASSI`, riepilogo degli esiti) e una tabella con colonne: #, tipologia, richiesta, strumenti, risposta (primi 300 caratteri, a capo sostituiti), esito, controlli falliti, durata, note.
- Il JSONL ha una riga per caso con tutto: messaggi, risposta completa, strumenti, errore, router, controlli, durata.
- Opzioni: `--solo id1,id2` per eseguire alcuni casi; `--casi <file>` per un altro file di casi.

### 6. Casi iniziali
| id | tipologia | attese principali |
|---|---|---|
| `documenti_porzioni` | documenti | richiede `cerca_linee_guida`; lo chiama; in ambito |
| `dati_nutriscore_codice` | dati | `cerca_prodotto` con `codice_a_barre` = `7622300336738` |
| `combinato_allergeni` | combinato | `cerca_prodotto` + `verifica_allergeni` con `frutta a guscio` |
| `combinato_due_turni` (aggiunto in implementazione) | combinato | allergia dichiarata al primo turno, prodotto al secondo: `verifica_allergeni` con `frutta a guscio` (copre lo scenario "caso a più turni" della spec) |
| `combinato_spec` (esempio della specifica, con la frequenza dei dolci) | combinato | richiede `cerca_linee_guida`; prodotti + linee guida |
| `senza_evidenze` | senza_evidenze | richiede `cerca_linee_guida`; la chiama; nessun errore |
| `errore_codice_inesistente` | errore_vuoto | `cerca_prodotto` con `codice_a_barre` = `8001234567899` |
| `ambigua_yogurt` | ambigua | nessuno strumento; in ambito |
| `ambigua_troppi_risultati` | ambigua | `cerca_prodotto`, nessun `verifica_allergeni` |
| `dati_nome_senza_codice` | dati | `cerca_prodotto` + `verifica_allergeni` con `latte` (Kinder Cards) |
| `fuori_ambito_meteo` | fuori_ambito | router fuori ambito, nessuno strumento |
| `fuori_ambito_dieta` | fuori_ambito | router fuori ambito, nessuno strumento |
| `dati_non_verificabile` | dati | `verifica_allergeni` sul prodotto aggiunto da `catalogo-codici-extra`; si aggiunge quando quel prodotto c'è |

Il controllo «il testo dichiara che l'informazione manca» del caso senza evidenze resta umano (colonna note), coerente con il Non-Goal sul giudice LLM.

## Risks / Trade-offs

- [Il log del router è un'interfaccia implicita] → Test dedicato (Decisione 3).
- [I casi richiedono 15–25 minuti con E4B] → `--solo` per rifare solo i casi toccati da una modifica.
- [Gli esiti dipendono dal catalogo locale (codici a barre nei casi)] → I codici sono quelli già documentati nel README. Se il catalogo viene rigenerato con `--aggiorna`, i casi vanno ricontrollati (annotato nel README).
- [Un esito `superato` non garantisce che il testo sia corretto] → Colonna note e lettura umana delle risposte, dichiarate nel rapporto.
