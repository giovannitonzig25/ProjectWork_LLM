# Parte Agente e strumenti: diario di lavoro

Questo documento raccoglie cosa è stato fatto nella cartella `agente/`, in che ordine e perché. Serve a chi vuole capire il lavoro senza leggere tutto il codice, e come base per la presentazione.

Riferimenti:
- **Contratti** con le altre parti: [`docs/contratti.md`](contratti.md). Qui non vengono ripetuti.
- **Comandi e configurazione** della cartella: [`agente/README.md`](../agente/README.md).
- **Piani dettagliati** di ogni passo (requisiti, design, task): `openspec/changes/<nome>/`, oppure `openspec/changes/archive/` quando il passo è chiuso.

---

## Stato in breve

| Passo | Change OpenSpec | Branch | Stato |
|---|---|---|---|
| 1. Catalogo prodotti e server MCP `prodotti` | `catalogo-e-mcp-prodotti` | `feature/agente-catalogo` | ✅ fatto (19/21 task, vedi [cosa manca](#cosa-manca-del-passo-1)) |
| 2. Grafo dell'agente (LangGraph, system prompt, controlli) | `grafo-agente` | — | da iniziare |
| 3. Agente come servizio HTTP e Dockerfile | `api-agente` | — | da iniziare |

---

## Decisioni prese

Ogni decisione riporta la motivazione e le alternative scartate.

| # | Decisione | Perché | Alternative scartate |
|---|---|---|---|
| D1 | Si usa **OpenSpec** per brainstorming, specifiche e piani | Deciso dal gruppo: ogni modifica ha proposta, requisiti con scenari testabili, design e task tracciati | Design doc libere in `docs/superpowers/specs/` |
| D2 | Il lavoro procede in **3 passi separati**: catalogo + MCP, poi grafo, poi API | "Uno step per volta" (Lez. 6). Il primo passo non richiede il modello LLM, quindi si è potuto iniziare subito | Fare tutto insieme |
| D3 | **Il modello LLM non è ancora scelto** | Nome e URL si leggono da `.env`; i test usano un LLM finto. Si sceglierà provando i due candidati sui casi di prova | — |
| D4 | Catalogo in **SQLite** nel container dell'agente | L'agente non dipende dal PostgreSQL dell'Applicazione e i test non richiedono servizi | Tabella in PostgreSQL |
| D5 | Lo script di acquisizione del catalogo lo scrive **la parte Agente** | Lo schema del catalogo (contratto 3) è dell'Agente | — |
| D6 | **Due server MCP separati**: `prodotti` (Agente) e quello di `cerca_linee_guida` (Retrieval), entrambi nel container dell'agente | Ognuno ha la proprietà della propria cartella; un guasto di Qdrant non blocca gli strumenti sui prodotti; test separati | Un unico server con tutti gli strumenti |
| D7 | Forma del grafo: **A**, cioè il ciclo LLM ⇄ strumenti con limite di passi più il controllo delle citazioni nel codice | È il pattern della Lez. 4–5, semplice da spiegare. Router e revisore restano estensioni | B (router), C (router + revisore) |
| D8 | Gli **allergeni dell'utente** li ricava il modello dalla cronologia; il **confronto** lo fa il codice | L'agente è stateless e riceve già tutta la cronologia. Il determinismo resta dove conta, nel confronto con i dati | Campo dedicato nello stato del grafo |
| D9 | L'**endpoint HTTP** dell'agente lo realizza la parte Agente | Lo stato del grafo e dei server MCP lo conosce l'agente | Realizzarlo nell'Applicazione |
| D10 | `verifica_allergeni` accetta solo i **nomi italiani dei 14 allergeni UE** (Reg. 1169/2011); un nome sconosciuto dà errore con l'elenco dei nomi validi | Un errore esplicito è meglio di un "assente" sbagliato; il modello può correggersi al passo successivo | Riconoscimento libero di sinonimi |
| D11 | Un prodotto ha **allergeni "verificabili"** solo se Open Food Facts segna gli ingredienti come completati (`en:ingredients-completed`) | In Open Food Facts una lista allergeni vuota non distingue "nessun allergene" da "dato non inserito". Senza questo controllo si risponderebbe "assente" quando il dato manca | Fidarsi della lista vuota |
| D12 | Ogni branch di lavoro è **personale**; su `dev` si passa solo a lavoro finito | Organizzazione del gruppo | — |
| D13 | Branch a due livelli: `feature/agente` è il branch della parte e contiene solo feature finite; ogni feature ha il suo `feature/agente-<cosa>`, creato da `feature/agente` e riunito lì quando i test passano. Si passa a `dev` da `feature/agente` | La parte ha sempre una versione funzionante; una feature andata male non tocca il resto; un branch per ogni change OpenSpec | Un unico branch per tutta la parte |

---

## Diario dei passaggi

### 30/11/2026: preparazione
- Ripristinato il repository Git locale: nella cartella `.git` mancava `objects/`. Riscaricato da GitHub senza perdere file.
- Installato e configurato **OpenSpec** (artefatti in italiano) e aggiornato `CLAUDE.md` con il nuovo flusso di lavoro.
- Discusse e fissate le decisioni D2–D9.

### 30/11/2026: passo 1, catalogo e server MCP `prodotti`
Change OpenSpec: `catalogo-e-mcp-prodotti`. Branch: `feature/agente-catalogo`.

1. **Piano.** Proposta, 2 specifiche (`catalogo-prodotti`: 6 requisiti; `strumenti-prodotti`: 12 requisiti con scenari), design con 11 decisioni tecniche, 21 task.
2. **Verifica delle librerie prima del codice.**
   - `fastmcp` installato è alla **versione 4**: l'API è stata controllata sul pacchetto stesso. Si usano `FastMCP`, `@mcp.tool` e il client in memoria `Client(mcp)`, come a lezione.
   - **Open Food Facts**: documentazione ufficiale più 3 richieste di prova. Risultati:
     - i limiti sono confermati;
     - il prodotto inesistente risponde HTTP 200 con `status: 0` (non 404);
     - la ricerca è spesso in **HTTP 503**.
3. **Catalogo SQLite** (`agente/catalogo/db.py`): una tabella `prodotti`. I valori mancanti restano NULL, mai 0.
4. **Logica degli strumenti** (`agente/mcp_prodotti/`):
   - `cerca_prodotto`: per codice a barre o per parole del nome o della marca, senza distinguere maiuscole e accenti. Filtro facoltativo per categoria. Oltre 5 risultati chiede di precisare.
   - `verifica_allergeni`: per ogni allergene restituisce `presente`, `tracce`, `assente` o `non verificabile`, con il campo da cui deriva l'esito. È **deterministico**: nessuna chiamata al modello.
   - Ogni risultato con dati di prodotto contiene l'avvertenza di verificare l'etichetta.
5. **Server MCP** (`agente/mcp_prodotti/server.py`):
   - trasporto stdio;
   - una riga di log per chiamata (strumento, argomenti, esito, durata) su **stderr**, perché lo stdout è riservato al protocollo;
   - gli errori imprevisti diventano un messaggio generico, con il dettaglio solo nel log.
   - Provato anche come processo reale.
6. **Script di acquisizione** (`agente/catalogo/acquisizione.py`):
   - User-Agent obbligatorio;
   - richieste distanziate (almeno 7 s tra le ricerche e 5 s tra i prodotti);
   - attesa crescente e nuovi tentativi su 429/503;
   - non fa richieste se il catalogo è già completo.
7. **Primo lancio reale.** Dopo la prima categoria la ricerca ha risposto 503 più volte e lo script si è fermato correttamente. Aggiunta quindi la **ripresa**: al rilancio salta le categorie già complete. Al secondo lancio il catalogo è stato completato: **60 prodotti, 15 per categoria**.
8. **Test.** 60 test automatici, senza rete e senza servizi: catalogo di prova costruito a mano, Open Food Facts simulato, orologio finto, client MCP in memoria.
9. **Documentazione.** Contratto 3 in `docs/contratti.md` (con esempi presi da output reali), `agente/README.md`, `.env.example`, `CLAUDE.md`.

10. **Branch.** Adottato lo schema D13: creato `feature/agente` da `dev` e unito `feature/agente-catalogo`.

#### Cosa manca del passo 1
- **Un prodotto con dati allergeni non verificabili** nel catalogo reale: i 60 scaricati hanno tutti gli ingredienti completati. Va aggiunto in `agente/catalogo/codici_extra.txt` e caricato con `python -m catalogo.acquisizione --aggiorna`. La logica del caso è comunque coperta dai test.
- **Merge su `dev`**, a fine lavoro sulla parte.

---

## Prodotti utili ai casi di prova
L'elenco aggiornato è in [`agente/README.md`](../agente/README.md#prodotti-del-catalogo-utili-ai-casi-di-prova). Per esempio, per la domanda della specifica sulla frutta a guscio:
- **Baiocchi** (`8076809517706`): la frutta a guscio è tra gli ingredienti;
- **Kinder Cards** (`8000500269169`): la frutta a guscio compare solo nelle tracce;
- **Oreo** (`7622300336738`): la frutta a guscio non c'è.

## Limiti noti (per il rapporto di valutazione)
- I dati di Open Food Facts sono inseriti da volontari: alcuni tag allergeni sono "sporchi" (es. `fr:Avoine`) e alcuni prodotti hanno il nome in un'altra lingua.
- Una lista di tracce vuota può voler dire "tracce non inserite". L'esito `assente` è relativo ai dati disponibili, e per questo ogni risultato raccomanda di verificare l'etichetta.
- La ricerca di Open Food Facts è poco affidabile (503 frequenti), ma serve solo una volta, alla creazione del catalogo.
