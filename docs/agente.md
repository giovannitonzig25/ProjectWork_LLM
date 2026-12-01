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
| 2. Grafo dell'agente (LangGraph, router, system prompt, controlli) | `grafo-agente` | `feature/agente-grafo` | ✅ fatto (manca la prova con il modello reale, vedi [cosa manca](#cosa-manca-del-passo-2)) |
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
| D7 | Forma del grafo: **B**, cioè **router** (Lez. 6 step 1) + ciclo LLM ⇄ strumenti con limite di passi + controllo finale nel codice. *Rivista il 30/11: prima era A* | La specifica chiede il caso "fuori ambito": col router si vede nel log che l'agente non parte. Un modello piccolo segue meglio un compito semplice e separato che un prompt con molte regole. Le richieste mediche diventano un rifiuto netto | A (senza router); C (anche il revisore, rimandato: vedi [Estensioni future](#estensioni-future)); riassunto della cronologia (conversazioni brevi, nessun beneficio) |
| D8 | Gli **allergeni dell'utente** li ricava il modello dalla cronologia; il **confronto** lo fa il codice | L'agente è stateless e riceve già tutta la cronologia. Il determinismo resta dove conta, nel confronto con i dati | Campo dedicato nello stato del grafo |
| D9 | L'**endpoint HTTP** dell'agente lo realizza la parte Agente | Lo stato del grafo e dei server MCP lo conosce l'agente | Realizzarlo nell'Applicazione |
| D10 | `verifica_allergeni` accetta solo i **nomi italiani dei 14 allergeni UE** (Reg. 1169/2011); un nome sconosciuto dà errore con l'elenco dei nomi validi | Un errore esplicito è meglio di un "assente" sbagliato; il modello può correggersi al passo successivo | Riconoscimento libero di sinonimi |
| D11 | Un prodotto ha **allergeni "verificabili"** solo se Open Food Facts segna gli ingredienti come completati (`en:ingredients-completed`) | In Open Food Facts una lista allergeni vuota non distingue "nessun allergene" da "dato non inserito". Senza questo controllo si risponderebbe "assente" quando il dato manca | Fidarsi della lista vuota |
| D12 | Ogni branch di lavoro è **personale**; su `dev` si passa solo a lavoro finito | Organizzazione del gruppo | — |
| D14 | Una citazione `[id]` che **non compare nei risultati** della ricerca del turno **non viene tolta**: si aggiunge in fondo alla risposta una nota (es. «⚠ La fonte [7.1] non risulta dalla ricerca: verificare») e l'esito va nel log (verificate, sconosciute, ricerche). Le fonti mostrate sotto la risposta includono solo gli id verificati. *Rivista il 30/11: prima la citazione veniva tolta* | Rispetta la Lez. 8 p.19 (l'host "osserva e registra", non corregge il testo) e avvisa comunque l'utente; zero chiamate in più | Solo log (l'utente non è avvisato); togliere la citazione (contrasta con la slide); rimandare la risposta al modello (una chiamata in più) |
| D15 | Le **informazioni sui prodotti** si riferiscono con nome e codice a barre, senza citazioni `[id]` verificate | I valori arrivano già strutturati dagli strumenti; le citazioni verificate servono per i passaggi dei documenti (Spec §1.1) | Citare anche i prodotti come `[codice]` con lo stesso controllo |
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
   - `fastmcp` installato è alla **versione 4**: l'API è stata controllata sul pacchetto stesso. Si usano `FastMCP`, `@mcp.tool` e il client in memoria `Client(mcp)`, come a lezione. Nel passo 2 si è poi scesi alla 3.4.11 per compatibilità con `langchain-mcp-adapters`.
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

### 30/11/2026: passo 2, grafo dell'agente (progettazione)
Branch: `feature/agente-grafo`, creato da `feature/agente`.
- Proposta di struttura: tre nodi, `modello` → `strumenti` (MCP) → `modello` … → `controllo_finale` (solo codice: verifica delle citazioni, fonti, log), con limite di passi esplicito. Funzione d'ingresso `esegui_turno(cronologia)`, che restituisce il formato del contratto 2.
- Decise D14 (poi rivista, vedi sotto) e D15 (prodotti indicati per nome e codice, senza citazioni verificate).
- Slide del corso spostate in `materiali/` (fuori da Git, perché il repository è pubblico) per allineare il grafo ai pattern delle Lez. 4–8.
- **Conflitto di versioni risolto.** `langchain-mcp-adapters` 0.3.2 (l'ultima) richiede `mcp` < 2, mentre fastmcp 4 richiede `mcp` ≥ 2; installando il primo, pip ha retrocesso `mcp` e il server `prodotti` ha smesso di funzionare. Agente e server girano nello stesso ambiente, quindi si usa **fastmcp 3.4.11**, l'ultima versione compatibile con `mcp` 1.x. Il codice del server non è cambiato; in un test `input_schema` è diventato `inputSchema`. Di nuovo 60 test verdi e prova stdio riuscita. Versioni fissate in `agente/requirements.txt`.
- **Cosa dicono le slide** (Lez. 4–8): danno i concetti e pochi frammenti di codice, e lasciano a noi la forma esatta del codice LangGraph. Indicazioni utili:
  - nodo strumenti **scritto a mano**, che produce un `ToolMessage` con `tool_call_id` anche quando lo strumento fallisce (Lez. 5 p.22);
  - limite di passi come **contatore nello stato** (Lez. 4 p.12, Lez. 6 p.5);
  - la cronologia si aggiorna senza sostituirla (Lez. 4 p.8);
  - catalogo degli strumenti preso dal server MCP e non scritto a mano (Lez. 5 p.20);
  - log su stderr (Lez. 5 p.13);
  - controllo delle citazioni nell'host, con esito nel log: verificate, sconosciute, numero di ricerche (Lez. 8 p.3, p.24);
  - test con modello finto per quattro casi: chiamata a strumento, citazione valida, citazione sconosciuta, nessuna citazione (Lez. 8 p.24).
- **Decisioni riviste dopo le slide:**
  - D14: la citazione sconosciuta non si toglie più, si aggiunge una nota in fondo (opzione "c"), come chiede la Lez. 8 p.19;
  - D7: si aggiunge il **router** (forma B). Il revisore è rimandato, con una possibile implementazione descritta in [Estensioni future](#estensioni-future); il riassunto della cronologia è scartato.
- **Piano pronto** (change OpenSpec `grafo-agente`, validato):
  - 3 specifiche: `router-ambito` (6 requisiti), `ciclo-agente` (10), `controllo-citazioni` (5);
  - design con 11 decisioni;
  - 20 task in 5 gruppi, ognuno chiuso dall'aggiornamento di questo diario.

  Grafo previsto:
  ```
  START → router ─fuori ambito→ rifiuto → END
            └─in ambito→ modello ─strumenti e passi < max→ strumenti → modello
                            ├─strumenti e passi ≥ max→ limite → controllo_finale → END
                            └─nessuno strumento→ controllo_finale → END
  ```
  Scelte del design:
  - **ambito e server MCP** in file di configurazione (`agente/config/`);
  - **router** con output strutturato e ultimi 4 messaggi come contesto; su output non valido prosegue come in ambito;
  - **una sessione MCP per server all'inizio di ogni turno**, invece di un processo a ogni chiamata; l'apertura all'avvio del servizio è rimandata al passo 3;
  - **funzione `esegui_turno`** con codici di errore `richiesta_non_valida`, `modello_non_raggiungibile`, `strumenti_non_disponibili`, `errore_interno`;
  - **modello finto** scritto per i test, perché le classi fake di LangChain non supportano `bind_tools`.

### 01/12/2026: passo 2, implementazione
**Gruppo 1, preparazione ✅**
- **Verifica di `langchain-mcp-adapters`** sul server reale:
  - una sessione per server con `client.session(nome)` e `load_mcp_tools(session)` funziona;
  - uno strumento MCP restituisce una **lista di blocchi di testo** con il JSON, non un dict: il nodo strumenti lo deve convertire;
  - con l'impostazione predefinita un errore di validazione degli argomenti torna come semplice testo, indistinguibile da un successo. Gli strumenti si caricano quindi con `handle_tool_errors=False`: l'errore arriva come eccezione (`ToolException`) e il nodo distingue errore dello strumento, strumento inesistente e strumento non raggiungibile (Lez. 5 p.22). Annotato nel design.
- **Configurazione**: `agente/config/ambito.txt` (cosa è in ambito e cosa no, letto dal router), `agente/config/mcp_server.json` (server MCP da avviare, oggi solo `prodotti`), `agente/grafo/configurazione.py` (variabili d'ambiente; `LLM_MODELLO` obbligatoria con errore che la nomina). Nuove voci in `.env.example`. 4 test nuovi, 64 in totale.

**Gruppo 2, controllo delle citazioni ✅**
- `agente/grafo/citazioni.py`: funzioni pure, senza modello.
  - **Estrazione** degli `[id]` singoli o separati da virgole. I collegamenti Markdown e il testo con spazi non contano come citazioni.
  - **Verifica** rispetto ai passaggi ricevuti nel turno.
  - **Nota** in fondo per le citazioni sconosciute, con il testo del modello intatto (D14).
  - **Fonti** con i soli id verificati, nell'ordine della prima citazione.
- 11 test, uno per ogni scenario della spec. 75 test in totale.
- Limite noto: un `[x]` nel testo, per esempio una casella Markdown, verrebbe segnalato come citazione sconosciuta. È improbabile nelle risposte e innocuo, perché produce solo la nota.

**Gruppo 3, prompt, grafo e router ✅**
- `agente/grafo/prompt.py`: system prompt dell'agente con tutte le regole, divise in sezioni (uso degli strumenti, evidenze e citazioni, sicurezza, dialogo), poi il prompt del router ("se hai un dubbio, scegli in_ambito") e i testi fissi di rifiuto e di limite. Un test verifica che ogni regola sia presente.
- `agente/grafo/grafo.py`: il grafo finale.
  ```
  START → router ─fuori_ambito→ rifiuto → END
            └─in_ambito→ modello ─strumenti, passi < max→ strumenti → modello
                            ├─strumenti, passi ≥ max→ limite → controllo_finale → END
                            └─nessuno strumento→ controllo_finale → END
  ```
  - **router**: output strutturato `EsitoRouter(categoria, motivo)` con gli ultimi 4 messaggi. Se l'output non è valido prosegue come in ambito; se il modello non è raggiungibile l'errore risale.
  - **rifiuto** e **limite**: testi fissi, nessuna chiamata al modello.
  - **strumenti**, scritto a mano: un `ToolMessage` per ogni richiesta, con `tool_call_id`. Tiene distinti strumento inesistente, errore dello strumento (es. validazione) e strumento non raggiungibile, il cui dettaglio finisce solo nel log. Raccoglie i passaggi di `cerca_linee_guida` e conta le ricerche.
  - **controllo_finale**: le citazioni del gruppo 2.
  - Il modello e gli strumenti si passano a `crea_grafo`, così i test usano oggetti finti.
- `agente/tests/finti.py`: modello finto con risposte programmate (compresi esiti del router ed eccezioni) e strumenti finti, tra cui `cerca_linee_guida` conforme al contratto 1.
- Test:
  - **router**, 6 test: in ambito, fuori ambito con il modello mai eseguito, output non valido, modello non raggiungibile, contesto degli ultimi messaggi, ambito letto dal file;
  - **grafo**, 12 test: ciclo, sequenza di strumenti, i tre tipi di errore, più richieste nello stesso passo, limite di passi, i quattro casi della Lez. 8 p.24.

  In totale 106 test verdi, compresi i 13 sul prompt.

**Gruppo 4, MCP, modello e turno ✅**
- `agente/grafo/strumenti_mcp.py`:
  - legge `config/mcp_server.json` e sostituisce `python` con l'interprete in uso (quello del venv);
  - apre **una sessione per server per turno** e carica gli strumenti dal server;
  - se due server espongono strumenti con lo stesso nome dà errore (Lez. 5 p.29).
- **Problema trovato e risolto.** Le sessioni MCP usano gruppi di task (anyio), che "avvolgono" le eccezioni sollevate mentre sono aperte in un `ExceptionGroup`. Un "modello non raggiungibile" sarebbe arrivato irriconoscibile e sarebbe diventato un generico errore interno. Il caricamento ora restituisce sempre l'eccezione originale. Un test lo verifica con il server reale.
- **Tempi.** L'avvio del server `prodotti` richiede circa 6 s, quasi tutti per l'import di fastmcp (misurato con `python -X importtime`, su Windows e a freddo). Aprire le sessioni a ogni turno aggiunge quindi qualche secondo di attesa. Va bene per il prototipo, ma conferma che nel passo 3 le sessioni andranno aperte **una volta all'avvio del servizio**.
- `agente/grafo/turno.py`, cioè `esegui_turno(cronologia)`:
  - valida la cronologia: ruoli `utente` / `assistente`, ultimo messaggio dell'utente, nessun ruolo estraneo come `sistema`;
  - crea il modello (`ChatOpenAI` verso LM Studio) e gli strumenti, esegue il grafo e restituisce il contratto 2;
  - traduce ogni errore in `{codice, messaggio}`; il traceback va solo nel log.
- `agente/grafo/prova.py`: prova manuale a riga di comando, anche con più turni di seguito.
- **Prove manuali senza modello:**
  - LM Studio acceso **ma senza modello caricato** → «Il server del modello ha risposto con un errore (HTTP 400). Verificare che il modello indicato in LLM_MODELLO sia caricato in LM Studio.»
  - LM Studio **spento** → «Il modello linguistico non risponde. Verificare che LM Studio sia avviato e che il modello sia caricato, poi riprovare.»
  
  In entrambi i casi nessun traceback e uscita immediata (Spec §6.3: senza il modello l'interfaccia mostra un errore e non si blocca).
- Test nuovi:
  - **caricamento MCP**, 5 test: server reale, comando inesistente, configurazione illeggibile, nomi duplicati;
  - **turno**, 12 test: 6 cronologie non valide, modello non configurato, modello non raggiungibile (finto e reale), server MCP non avviabile, turno completo con il server `prodotti` reale, turni indipendenti.
  
  **123 test verdi.**

**Gruppo 5, prova reale e documentazione ✅**
- **Contratto 2** in `docs/contratti.md`: da "da concordare" a **proposta**, con formato di ingresso (`messaggi` con `ruolo` e `contenuto`), formato di uscita, tabella dei codici di errore ed esempio reale. Va segnalato all'Applicazione quando partirà.
- `agente/README.md` e `CLAUDE.md` (sezione Comandi) aggiornati con struttura, variabili del modello e comando di prova. I comandi sono stati provati così come sono scritti.
- Suite completa: **123 test verdi** senza LM Studio e senza rete, in circa 40 s (alcuni test avviano il server `prodotti` reale).

#### Cosa manca del passo 2
- **Prova con il modello reale.** Quando verrà scelto il modello (`qwen3.5-4b` o `google/gemma-4-e2b`): lanciare `python -m grafo.prova` sui casi di prova della Spec §6.2, tarare `MAX_PASSI` e `config/ambito.txt` e registrare qui gli esiti. In particolare va verificato che LM Studio accetti l'output strutturato del router (`response_format` JSON schema); se non lo accetta, il router prosegue sempre come "in ambito" e il fuori ambito resta affidato al system prompt.
- **`cerca_linee_guida`**: il formato del risultato è un'ipotesi basata sul contratto 1 (oggetto con lista `passaggi`, ciascuno con `id`). Va confermato quando il Retrieval avrà il suo server; basterà aggiungerlo a `config/mcp_server.json`.
- **Merge in `feature/agente`**: rimandato a dopo la prova con il modello reale, perché `feature/agente` contiene solo feature finite e provate. Il codice è già committato e pubblicato su `feature/agente-grafo` (01/12/2026); i ritocchi dopo le prove (prompt, ambito, `MAX_PASSI`) saranno piccoli commit sullo stesso branch.

---

## Estensioni future

### Revisore (Lez. 6 step 2): da riparlarne
Non è incluso nel passo 2. Va valutato dopo i casi di prova reali, se le risposte ai quesiti combinati risultano incomplete (es. si risponde sui biscotti ma non sulla frequenza dei dolci).

**Possibile implementazione:**
```
[modello] → (nessuna chiamata a strumenti) → [revisore] ─coerente──────────→ [controllo_finale] → END
                                                 └─non coerente + motivo─→ [modello]   (fino al limite)
```
- **Nodo `revisore`**: stesso modello, system prompt dedicato, ragionamento spento. Riceve **solo** l'ultima domanda dell'utente e la risposta proposta, non i risultati degli strumenti: deve giudicare la completezza, non i fatti.
- **Output strutturato**: `{"coerente": bool, "motivo": str}`. Il motivo elenca le parti della domanda rimaste senza risposta.
- **Se non coerente**: il motivo entra nella cronologia come messaggio per l'agente (es. «La risposta non tratta la frequenza di consumo dei dolci»), e l'agente può chiamare altri strumenti.
- **Limite nello stato**: un contatore `revisioni` (es. massimo 1–2, da configurazione). Al limite si passa al controllo finale con l'ultima risposta e lo si segnala nel log (Lez. 6 p.5).
- **Interazione con gli altri limiti**: il contatore dei passi degli strumenti resta separato. Il controllo delle citazioni avviene **dopo** il revisore, sulla risposta finale.
- **Log**: esito, motivo, numero di revisioni.
- **Test** (evidenze della slide): domanda in due parti con risposta parziale → rifiuto motivato e nuova risposta completa; risposta coerente approvata al primo passaggio; revisore simulato che rifiuta sempre → limite rispettato.
- **Costi**: almeno una chiamata LLM in più per risposta, quindi tempi più lunghi con un modello locale. Si potrebbe attivare solo con un'opzione di configurazione (`REVISORE_ATTIVO`).

## Prodotti utili ai casi di prova
L'elenco aggiornato è in [`agente/README.md`](../agente/README.md#prodotti-del-catalogo-utili-ai-casi-di-prova). Per esempio, per la domanda della specifica sulla frutta a guscio:
- **Baiocchi** (`8076809517706`): la frutta a guscio è tra gli ingredienti;
- **Kinder Cards** (`8000500269169`): la frutta a guscio compare solo nelle tracce;
- **Oreo** (`7622300336738`): la frutta a guscio non c'è.

## Limiti noti (per il rapporto di valutazione)
- I dati di Open Food Facts sono inseriti da volontari: alcuni tag allergeni sono "sporchi" (es. `fr:Avoine`) e alcuni prodotti hanno il nome in un'altra lingua.
- Una lista di tracce vuota può voler dire "tracce non inserite". L'esito `assente` è relativo ai dati disponibili, e per questo ogni risultato raccomanda di verificare l'etichetta.
- La ricerca di Open Food Facts è poco affidabile (503 frequenti), ma serve solo una volta, alla creazione del catalogo.
