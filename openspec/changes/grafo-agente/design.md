# Design

## Context

Esistono il catalogo SQLite e il server MCP `prodotti` (change `catalogo-e-mcp-prodotti`, in `agente/catalogo/` e `agente/mcp_prodotti/`). Il server del Retrieval non esiste ancora: il formato di `cerca_linee_guida` è noto solo dal contratto 1 in `docs/contratti.md`.

Vincoli:
- **slide del corso**, che danno i concetti ma non il codice LangGraph (la Lez. 8 p.20 dice che l'implementazione è a carico dello studente):
  - nodo strumenti scritto a mano con `ToolMessage` anche in caso di errore (Lez. 5 p.22);
  - limite di passi (Lez. 4 p.12), con contatore nello stato come per il revisore (Lez. 6 p.5);
  - router con output strutturato `categoria` / `motivo` e ambito in configurazione (Lez. 6 p.4);
  - catalogo degli strumenti preso dal server (Lez. 5 p.20);
  - controllo delle citazioni nell'host, che osserva e registra (Lez. 8 p.3, p.19, p.24);
- versioni installate e verificate: `langgraph` 1.2.24, `langchain-openai` 1.8.5, `langchain-mcp-adapters` 0.3.2, `fastmcp` 3.4.11, `mcp` 1.30;
- il modello non è scelto: tutto si testa con un modello finto.

## Goals / Non-Goals

**Goals:**
- Un grafo piccolo e leggibile alla lavagna: ogni nodo è una funzione con un solo compito.
- Grafo indipendente da MCP e da LM Studio: modello e strumenti si passano come parametri, così i test usano oggetti finti.
- Un unico punto d'ingresso asincrono (`esegui_turno`) che il passo 3 esporrà via HTTP senza modifiche.

**Non-Goals:**
- Nessuno streaming e nessun riassunto della cronologia.
- Nessuna sessione MCP condivisa tra turni: l'ottimizzazione (sessioni aperte all'avvio del servizio) è rimandata al passo 3.
- Nessuna verifica automatica dei valori numerici dei prodotti citati nella risposta (D15).

## Decisions

### D1. Struttura dei file
```
agente/
  config/
    ambito.txt            # descrizione dell'ambito letta dal router
    mcp_server.json       # server MCP da avviare (oggi: prodotti)
  grafo/
    configurazione.py     # lettura di variabili d'ambiente e file di config
    prompt.py             # system prompt dell'agente, prompt del router, testo del rifiuto
    citazioni.py          # funzioni pure: estrai, verifica, nota, fonti
    grafo.py              # stato, nodi, archi, crea_grafo(modello, strumenti, config)
    strumenti_mcp.py      # apertura delle sessioni MCP e caricamento degli strumenti
    turno.py              # esegui_turno(cronologia) -> dict del contratto 2
    prova.py              # prova manuale con LM Studio: python -m grafo.prova "domanda"
  tests/
    finti.py              # modello finto e strumenti finti
    test_citazioni.py, test_router.py, test_grafo.py, test_turno.py
```
*Alternativa scartata*: un solo `agente.py`. Sarebbe più corto, ma mescolerebbe logica pura (citazioni), grafo e infrastruttura (MCP, LM Studio), rendendo i test meno mirati.

### D2. Stato del grafo
```python
class Stato(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]   # cronologia aggiornata, non sostituita (Lez. 4 p.8)
    categoria: str                 # esito del router
    motivo: str
    passi: int                     # esecuzioni del nodo strumenti
    strumenti_usati: list[dict]    # nome, argomenti, esito, durata_ms
    passaggi: dict[str, dict]      # id -> passaggio, da cerca_linee_guida nel turno
    ricerche: int
    limite_raggiunto: bool
    risposta: str                  # risposta finale dopo il controllo
    fonti: list[dict]
```
I campi diversi da `messages` vengono aggiornati restituendo dall'apposito nodo solo i campi modificati (Lez. 4 p.4). Le liste che crescono (`strumenti_usati`) sono riscritte per intero dal nodo strumenti, così non serve un reducer dedicato.

### D3. Grafo
```
START → router ─(fuori_ambito)→ rifiuto → END
          └─(in_ambito)→ modello ─(tool_calls e passi < max)→ strumenti → modello
                            ├─(tool_calls e passi ≥ max)→ limite → controllo_finale → END
                            └─(nessuna tool_call)→ controllo_finale → END
```
- `rifiuto` e `limite` sono nodi **senza LLM**: producono un `AIMessage` da un testo fisso in `prompt.py`. Per il rifiuto il testo include il motivo del router.
- `recursion_limit` di LangGraph impostato a `2 * MAX_PASSI + 10` come rete di sicurezza: se scatta comunque, `esegui_turno` restituisce `errore_interno`.

### D4. Router
- `modello.with_structured_output(EsitoRouter)` con `EsitoRouter` pydantic (`categoria: Literal["in_ambito", "fuori_ambito"]`, `motivo: str`). Con LM Studio usa `response_format` JSON schema, come nella Lez. 8 p.14.
- Input: system prompt del router con il testo di `config/ambito.txt` e gli **ultimi 4 messaggi** della cronologia, così una domanda di seguito ha contesto.
- Ragionamento spento se il modello lo supporta: variabile `LLM_REASONING_ROUTER` (es. `none` o `low`), passata come `reasoning_effort`; vuota significa che il parametro non viene inviato (Lez. 8 p.16).
- Output non valido (eccezione di parsing) → `in_ambito` più una riga di log. Errore di connessione → si propaga ed `esegui_turno` lo traduce in `modello_non_raggiungibile`.
- *Alternativa scartata*: classificazione con parole chiave. È fragile e non è il pattern della lezione.

### D5. Nodo strumenti scritto a mano
Per ogni `tool_call` dell'ultimo `AIMessage`:
1. cerca lo strumento per nome; se manca → `ToolMessage` con `{"esito": "errore", "messaggio": "Strumento '<x>' inesistente. Disponibili: ..."}`;
2. `await strumento.ainvoke(args)` misurando la durata; un'eccezione diventa `{"esito": "errore", "messaggio": "Lo strumento non ha risposto correttamente."}`, con il dettaglio solo nel log;
3. il contenuto del `ToolMessage` è il JSON del risultato, con lo stesso `tool_call_id`;
4. se lo strumento è quello di ricerca (nome da configurazione, default `cerca_linee_guida`), i passaggi del risultato vengono aggiunti a `passaggi` e `ricerche` aumenta di 1;
5. `strumenti_usati` riceve `{nome, argomenti, esito, durata_ms}`; `esito` è il campo `esito` del risultato se presente, altrimenti `ok`;
6. log in stile Lez. 5 p.23: `strumento=<nome> call_id=<id> argomenti=<json> esito=<esito> durata_ms=<n>`.

Gli strumenti caricati da `langchain-mcp-adapters` restituiscono il contenuto testuale del server, cioè il JSON del dict. Il nodo prova a fare `json.loads`; se fallisce, tratta il testo come risultato con esito `ok`. La forma esatta del valore restituito con `fastmcp` 3.4 va verificata nel task dedicato.
*Alternativa scartata*: `ToolNode` prebuilt. Non distingue i casi d'errore richiesti, non registra gli strumenti per il contratto 2 e non è il pattern delle slide.

### D6. Controllo delle citazioni (funzioni pure)
- Regex: `\[([^\[\]\s,]+(?:\s*,\s*[^\[\]\s,]+)*)\](?!\()`. Prende gli id singoli o separati da virgole ed esclude i collegamenti Markdown.
- Le citazioni verificate sono quelle con id in `passaggi`; le sconosciute sono le altre, in ordine e senza duplicati.
- Nota: `\n\n> ⚠ Le fonti [7.1] non risultano dai risultati della ricerca: verificarle prima di usarle.`
- Fonti: per ogni id verificato, nell'ordine della prima citazione, `{id, documento, direttiva, sezione, pagina}`, con `documento` assente (None) se il contratto 1 non lo fornisce.
- Log: `citazioni verificate=<n> sconosciute=[...] ricerche=<n>`.

**Assunzione** da confermare col Retrieval: il risultato di `cerca_linee_guida` è un oggetto con una lista `passaggi`, ciascuno con un `id` (forma del contratto 1 e della Lez. 8 p.6). Se il formato cambia, si modifica solo l'estrazione in `strumenti` (D5, punto 4).

### D7. Modello
`ChatOpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY, model=LLM_MODELLO, temperature=LLM_TEMPERATURA, timeout=LLM_TIMEOUT, max_retries=1)`.
Default: `LLM_BASE_URL=http://localhost:1234/v1` (nel container diventerà `host.docker.internal`), `LLM_API_KEY=lm-studio`, `LLM_TEMPERATURA=0` (Lez. 8 p.17), `LLM_TIMEOUT=120`. `LLM_MODELLO` è obbligatorio.

### D8. Server MCP da configurazione
`config/mcp_server.json`, percorso in `MCP_CONFIG`:
```json
{"prodotti": {"transport": "stdio", "command": "python", "args": ["-m", "mcp_prodotti.server"]}}
```
- `command: "python"` viene sostituito con l'interprete in uso (`sys.executable`), così funziona anche con il venv.
- `cwd` di default è la cartella `agente/`.
- L'ambiente del processo figlio eredita le variabili correnti (es. `CATALOGO_DB_PATH`).
- **Durata delle sessioni (Lez. 5 p.22)**: con `get_tools()`, `langchain-mcp-adapters` aprirebbe una nuova sessione stdio, cioè un nuovo processo, **per ogni chiamata**. Invece `strumenti_mcp.py` apre **una sessione per server all'inizio del turno**, con `client.session(nome)` dentro un `AsyncExitStack`, carica gli strumenti con `load_mcp_tools(session)` e chiude tutto a fine turno. Le API esatte vanno verificate nel task dedicato.
- Server che non parte → eccezione tradotta in `strumenti_non_disponibili`.

**Verifica (task 1.1, 01/12/2026)** su `langchain-mcp-adapters` 0.3.2 e `fastmcp` 3.4.11, con il server `prodotti` reale:
- `MultiServerMCPClient(conn).session(nome)` è un context manager asincrono che restituisce una `ClientSession`; `load_mcp_tools(session, handle_tool_errors=...)` restituisce `StructuredTool` con `response_format="content_and_artifact"` e gli schemi dei parametri presi dal server. Confermato D8.
- `await tool.ainvoke(args)` restituisce una **lista di blocchi** `[{"type": "text", "text": "<json del dict>"}]`, non un dict. Il nodo strumenti (D5) unisce i testi dei blocchi e fa `json.loads`.
- Con `handle_tool_errors=True` (default) un errore di validazione degli argomenti torna come **testo semplice**, indistinguibile da un successo. Si caricano quindi gli strumenti con **`handle_tool_errors=False`**: l'errore dello strumento arriva come `ToolException`, che il nodo trasforma in `{"esito": "errore", "messaggio": "Errore dello strumento: <dettaglio di validazione>"}`. Il dettaglio di validazione non è un traceback e aiuta il modello a correggere gli argomenti. Altre eccezioni (sessione chiusa, processo terminato) → "strumento non raggiungibile". Così i tre casi della Lez. 5 p.22 restano distinti.

### D9. `esegui_turno`
```python
async def esegui_turno(cronologia: list[dict], *, modello=None, strumenti=None) -> dict
```
- Valida la cronologia; i ruoli `utente` e `assistente` diventano `HumanMessage` e `AIMessage`.
- Se `strumenti` è None apre le sessioni MCP (D8); se `modello` è None crea `ChatOpenAI` (D7). I test passano oggetti finti.
- Restituisce `{"risposta", "fonti", "strumenti", "errore"}`. `errore` è None oppure `{"codice", "messaggio"}`.
- Traduzione degli errori:
  - `openai.APIConnectionError` e `APITimeoutError` → `modello_non_raggiungibile`;
  - errori di avvio MCP → `strumenti_non_disponibili`;
  - `GraphRecursionError` e qualsiasi altra eccezione → `errore_interno`.
  
  Nessun traceback esce dalla funzione.

### D10. Modello finto per i test
Le classi fake di `langchain-core` non supportano `bind_tools`. In `tests/finti.py` si crea un modello finto minimo:
- `bind_tools(...)` restituisce sé stesso;
- `ainvoke` restituisce in ordine gli `AIMessage` programmati, anche con `tool_calls`;
- `with_structured_output(...)` restituisce un oggetto il cui `ainvoke` dà gli esiti del router programmati, o solleva un'eccezione per simulare un output non valido;
- registra i messaggi ricevuti, per verificare che il nodo del modello non sia stato eseguito.

Strumenti finti: `@tool` asincroni di LangChain, tra cui un `cerca_linee_guida` che restituisce passaggi conformi al contratto 1. Per l'integrazione si usa il server `prodotti` reale con il catalogo di prova (stdio, nessuna rete).

### D11. Log
Logger `agente` su stderr, una riga per evento: router, ogni strumento, limite raggiunto, controllo delle citazioni, errori. Formato `chiave=valore` come nel server `prodotti`.

## Risks / Trade-offs

- [Un modello piccolo segue male il system prompt o non produce `tool_calls` valide] → la scelta del modello si fa con lo script di prova sui casi della Spec §6.2; i limiti emersi vanno nel rapporto di valutazione.
- [LM Studio non supporta `response_format` JSON schema o `reasoning_effort` per il modello scelto] → il router, su output non valido, prosegue come `in_ambito`; `reasoning_effort` si invia solo se configurato.
- [Il router classifica male una domanda in ambito come fuori ambito: falso rifiuto] → il prompt del router chiede di scegliere `in_ambito` in caso di dubbio; l'ambito si raffina nel file di configurazione senza toccare il codice.
- [Il formato reale di `cerca_linee_guida` differisce dal contratto 1] → estrazione dei passaggi isolata in un punto; test con lo strumento finto conforme al contratto.
- [Avviare i server MCP a ogni turno costa tempo, circa 1 s per server] → accettabile nel prototipo; l'ottimizzazione con sessioni aperte all'avvio del servizio è prevista nel passo 3.
- [L'API di `langchain-mcp-adapters` 0.3 differisce da quanto assunto (sessioni, formato dei risultati)] → task di verifica sul pacchetto installato prima di scrivere `strumenti_mcp.py`.

## Migration Plan

Nessuna migrazione: codice nuovo in `agente/grafo/`. Il contratto 2 in `docs/contratti.md` passa a "proposta" e va segnalato all'Applicazione.

## Open Questions

- Valore di default di `MAX_PASSI` (proposta 5): si tara con i casi di prova reali senza cambiare il design.
- Testo esatto di `config/ambito.txt`: si raffina con i casi di prova.
