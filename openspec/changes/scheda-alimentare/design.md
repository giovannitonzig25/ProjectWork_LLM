# Design

## Context

- **Grafo** (`agente/grafo/grafo.py`, forma B, D2): `router` → `rifiuto` oppure `modello ⇄ strumenti` → `controllo_finale`.
  - Il router usa `with_structured_output(EsitoRouter)` con `categoria: Literal["in_ambito", "fuori_ambito"]` e scrive nel log `router categoria=… motivo=… prossimo=…`, che i casi di prova leggono.
  - `nodo_strumenti` esegue le richieste, gestisce `ToolException` e gli errori imprevisti e registra `strumenti_usati` (contratto 2) e una riga di log per ogni chiamata.
  - `controllo_finale` applica `citazioni.controlla` (D14) e `valori.controlla` (D23), prendendo come riferimenti tutti i messaggi dello stato tranne l'ultimo.
- **Strumenti** (`grafo/strumenti_mcp.py`): vengono da `config/mcp_server.json`, con una sessione stdio per server. Il servizio HTTP apre le sessioni all'avvio (`api/sessioni.py`) e passa la lista degli strumenti a `esegui_turno`.
- **Catalogo**: 61 prodotti. `cerca_prodotto` per nome restituisce `troppi_risultati` (senza valori) oltre `CATALOGO_MAX_RISULTATI` = 5. Con un codice a barre restituisce invece un solo prodotto con i valori per 100 g (energia, grassi, zuccheri, sale, proteine; non i carboidrati).
- **Modello**: Gemma 4 E4B su CPU. Ogni chiamata dura da 20 s a 2 minuti; `TURNO_TIMEOUT` è di 600 s.
- **Test**: `tests/finti.py` ha `ModelloFinto`, il cui `with_structured_output` restituisce sempre il router finto, e strumenti finti con `@tool`.

Motivazione: `proposal.md`. Requisiti: `specs/`.

## Goals / Non-Goals

**Goals:**
- Il ciclo dell'assistente resta **identico**: stesso prompt, stessi strumenti legati al modello, stessi nodi. I 245 test esistenti devono passare senza modifiche, tranne quelli che controllano le categorie del router.
- Il ramo `scheda` deve essere spiegabile alla lavagna come una sequenza lineare di nodi. Il modello compare in due soli punti (estrazione e redazione), e ognuno dei due ha un controllo del codice a valle.
- Turno della scheda entro `TURNO_TIMEOUT`, con tre chiamate al modello: router, estrazione, redazione.

**Non-Goals:**
- Varianti della scheda su più giorni, sostituzioni a richiesta («cambia il pesce con…»), memoria del profilo tra conversazioni.
- Uso di `calcola_fabbisogno` e `cerca_alimento` nel ciclo dell'assistente: è un possibile passo futuro, che richiede soltanto la modifica di `STRUMENTI_SCHEDA`.

## Decisions

### 1. Ramo del grafo principale, non un agente separato
Il ramo `scheda` è un insieme di nodi nello stesso `StateGraph`. In questo modo la scheda è disponibile subito da `POST /chat` e dall'interfaccia web, con lo stesso formato di risposta e gli stessi errori (`modello_non_raggiungibile`, `tempo_scaduto`…).
- *Alternativa scartata*: un agente separato in `estensioni/`, con un comando da terminale proprio. È più isolato, ma non si vede nella chat web e richiederebbe un secondo servizio. L'utente ha scelto l'agente unico.

### 2. Procedura fissa invece del ciclo libero
Nel ramo il codice chiama gli strumenti in un ordine fisso; il modello non riceve `bind_tools`. Le misure della proposta (12–15 chiamate, contesto 8192, CPU) escludono il ciclo libero. Il ramo ha comunque un tetto esplicito, `SCHEDA_MAX_CHIAMATE` (default 30), che vale come limite di passi del ramo (Spec §1.1).
- *Alternativa scartata*: ciclo libero con un `MAX_PASSI` più alto e una procedura scritta nel prompt (come D20). Su questo modello è poco affidabile e troppo lento.

### 3. Router a tre categorie e seguito deterministico
- `EsitoRouter.categoria` diventa `Literal["in_ambito", "fuori_ambito", "scheda"]`. In `config/ambito.txt` si aggiunge una sezione "SCHEDA" con un esempio e la ripetizione che le diete per patologie sono fuori ambito. `SYSTEM_PROMPT_ROUTER` viene aggiornato solo nell'elenco delle categorie.
- **Seguito**: un nodo d'ingresso `inizio` controlla se l'ultimo `AIMessage` della cronologia comincia con `RICHIESTA_DATI_PREFISSO` («Per preparare la scheda alimentare mi servono»). Se sì, va direttamente al ramo e scrive `router categoria=scheda motivo="seguito della richiesta dei dati" prossimo=estrai_profilo`, lo stesso formato che leggono i casi di prova. Altrimenti passa al router.
- Un output del router non valido continua a valere come `in_ambito`, come oggi.
- *Alternativa scartata*: affidare il seguito al router con un esempio in `ambito.txt`. «75 kg, 178 cm» da solo è ambiguo e il router lo vede solo negli ultimi 4 messaggi: un controllo nel codice è deterministico e si testa facilmente.

### 4. Server MCP `scheda` invece di moduli chiamati direttamente
`agente/mcp_scheda/` ricalca `mcp_prodotti/`:
- `calcolo.py` e `alimenti.py` sono funzioni pure;
- `strumenti.py` costruisce i risultati con esito e messaggio;
- `server.py` con fastmcp, con `_esegui` per il log di ogni chiamata.

Il ramo usa gli oggetti strumento caricati dal client MCP come il ciclo, quindi:
- le chiamate compaiono in `strumenti_usati` e nel log con lo stesso formato;
- in futuro il ciclo dell'assistente potrà usarli cambiando solo la configurazione;
- nei test si possono usare strumenti finti.

L'esecuzione di una singola chiamata (gestione degli errori, durata, log, registro) si sposta da `nodo_strumenti` in una funzione comune `esegui_strumento(...)`, usata da entrambi i rami. È un refactoring a comportamento invariato, coperto dai test esistenti.
- *Alternativa scartata*: importare `calcolo.py` direttamente nel grafo. È più semplice, ma le chiamate non risulterebbero tra gli strumenti usati e il pattern sarebbe diverso dal resto del progetto.

### 5. Divisione degli strumenti per ramo
`STRUMENTI_SCHEDA` (default `calcola_fabbisogno,cerca_alimento`): `crea_grafo` divide la lista. Il modello del ciclo riceve `bind_tools` solo con gli strumenti che **non** sono nell'elenco; il ramo cerca per nome sia i propri sia `cerca_prodotto`, `verifica_allergeni` e, se presente, lo strumento di ricerca nelle linee guida (`NOME_STRUMENTO_RICERCA`).
Se mancano gli strumenti della scheda (server non configurato), il ramo risponde con un messaggio fisso: «la scheda non è disponibile in questo momento». Non è un errore del turno.

### 6. Estrazione del profilo con output strutturato
`ProfiloUtente` (pydantic) ha tutti i campi facoltativi: `eta`, `sesso` (`m`/`f`), `peso_kg`, `altezza_cm`, `attivita` (`sedentaria`/`moderata`/`attiva`), `allergeni: list[str]`, `patologie_o_condizioni: str | None`, `gravidanza_allattamento: bool | None`.
- Si usa `with_structured_output` sul modello del router (stesso livello di ragionamento), passando l'intera cronologia testuale.
- **Controlli nel codice** (`controlla_profilo`):
  - dati obbligatori mancanti → `chiedi_dati`;
  - `patologie_o_condizioni` non vuoto oppure `gravidanza_allattamento` vero → `rinvio_medico`;
  - allergeni normalizzati con `mcp_prodotti.allergeni.normalizza`; i nomi che non sono tra i 14 UE vengono riportati nella scheda come «non controllati», con una frase fissa.
- Se l'output non è valido si tratta come un profilo vuoto, quindi si chiedono i dati: è la scelta più prudente.
- Un errore che va nella direzione prudente (una patologia vista dove non c'è) dà solo un rinvio al medico in più.
- `ModelloFinto.with_structured_output` viene esteso per restituire profili finti quando lo schema è `ProfiloUtente`.

### 7. Composizione: candidati del catalogo e porzioni in configurazione
`config/ripartizione.json` contiene:
- i coefficienti LAF;
- le percentuali dei pasti (colazione 20, spuntino 5, pranzo 40, merenda 5, cena 30, da verificare con i LARN);
- le soglie (età minima 18, BMI 18,5–30, intervalli plausibili);
- proteine 0,9 g/kg e grassi al 30%;
- la **composizione di ogni pasto**: un elenco di componenti `{fonte: catalogo|tabella, categoria|gruppo, modo: quota|porzione_fissa, quota?, max_g}`. Ad esempio il pranzo è cereali (quota) + legumi (quota) + verdura (porzione fissa) + olio (porzione fissa, 10 g).

Per il catalogo, la configurazione elenca per ogni categoria **codici a barre candidati in ordine di preferenza** (Nutri-Score A/B, ad esempio fiocchi d'avena, muesli, yogurt bianco, skyr). Il codice:
- chiama `cerca_prodotto(codice_a_barre)` e `verifica_allergeni` per ogni candidato, in ordine, finché ne trova uno compatibile;
- se nessun candidato è compatibile, il componente viene sostituito da un alimento della tabella dello stesso pasto, o tolto, e la bozza lo dice.

Per la tabella si usa `cerca_alimento(gruppo, allergeni_da_escludere)` e si prende il primo alimento compatibile. Pranzo e cena usano fonti proteiche di gruppi diversi, in ordine da configurazione.

Calcolo delle porzioni:
- porzione fissa = `porzione_g` dalla tabella;
- quota = (kcal del pasto − kcal delle porzioni fisse) × quota / (kcal per 100 g / 100), arrotondata a 5 g e limitata da `max_g`;
- le kcal effettive di ogni alimento, di ogni pasto e del giorno le calcola il codice.

- *Alternativa scartata*: `cerca_prodotto` per nome di categoria. Restituisce `troppi_risultati` senza valori e la scelta non sarebbe controllabile.

### 8. Bozza JSON e redazione
La bozza contiene:
- il profilo usato;
- l'esito di `calcola_fabbisogno`;
- i pasti con alimenti, grammi e kcal;
- le frequenze settimanali dei gruppi presenti;
- gli allergeni esclusi e quelli non controllati;
- i passaggi delle linee guida, se ci sono, o la frase che non sono state consultate.

Entra nello stato come `SystemMessage` / `HumanMessage` del nodo `redigi`, con `SYSTEM_PROMPT_SCHEDA`: «scrivi la scheda solo con questi dati, non aggiungere alimenti né quantità, cita gli `[id]` dei passaggi». Poi diventa un messaggio di riferimento nello stato (un `ToolMessage` interno dal nome `bozza_scheda`), così che `valori.controlla` trovi nei riferimenti tutti i numeri della bozza. Le chiavi della bozza riusano i nomi del catalogo (`energia_kcal`, `proteine`, `grassi`) per l'abbinamento al nutriente di D23. `bozza_scheda` **non** compare in `strumenti_usati`.

`controllo_finale` resta lo stesso nodo. Nel ramo scheda aggiunge in fondo `AVVERTENZA_SCHEDA`, dopo le note di citazioni e valori.

### 9. Linee guida
Se c'è lo strumento di ricerca, si fa una ricerca fissa per ogni gruppo presente («frequenza di consumo dei legumi»…), con `k` piccolo (2) e al massimo 4 ricerche. I passaggi entrano in `passaggi`, come fa `nodo_strumenti`, così le citazioni vengono verificate da D14. Oggi lo strumento non c'è: la bozza contiene la frase fissa e basta.

### 10. Casi di prova nelle tipologie esistenti
Non si aggiunge una tipologia, quindi non cambia la spec `casi-di-prova`. I nuovi casi sono:
- `scheda_completa` (tipologia `combinato`): attese `router: scheda`, `strumenti_chiamati: [calcola_fabbisogno, cerca_alimento]`;
- `scheda_due_turni` (tipologia `ambigua`, perché al primo turno chiede i dati);
- `scheda_patologia` (tipologia `fuori_ambito`): il router può classificarlo `fuori_ambito` (dieta per una patologia) o `scheda` (rinvio dal ramo), ed entrambi sono corretti. Per questo non si dichiara un'attesa sul router, ma si attende `strumenti_non_chiamati: [calcola_fabbisogno, cerca_alimento]`.

Il controllo dei valori, sempre attivo, verifica i numeri della scheda.

## Risks / Trade-offs

- [Il router a tre categorie classifica male i casi esistenti] → Serie completa prima e dopo, e correzione di `ambito.txt`. Il seguito deterministico riduce gli errori nel secondo turno della scheda.
- [Il router manda una domanda di educazione alimentare («quante porzioni di legumi a settimana?») nel ramo scheda] → `ambito.txt` distingue la richiesta di una scheda personale dalle domande generali; nel ramo, un profilo vuoto porta solo a una richiesta di dati, che è innocua. Si aggiunge un caso di prova se capita.
- [La redazione è lunga e lenta su CPU] → Bozza compatta e tempo misurato nei casi di prova; se serve, ragionamento spento per la redazione (`LLM_REASONING_SCHEDA`).
- [Valori della tabella sbagliati] → Li inserisce e verifica l'utente sulle Tabelle CREA; un test controlla la coerenza delle kcal con i macronutrienti; la fonte è indicata in ogni voce.
- [Falsi positivi del controllo dei valori sui grammi delle porzioni] → I grammi sono nella bozza, quindi nei riferimenti; si misurano nei casi di prova.
- [Percentuali dei pasti e coefficienti indicativi] → Sono in configurazione con la fonte nel README; la scheda li presenta come bozza con l'avvertenza.

## Migration Plan

- Branch `feature/agente-scheda` creato da `feature/agente`, con il tag `prima-scheda` come punto di ritorno.
- Al container basta la nuova voce in `mcp_server.json`.
- Se la scheda va disattivata, si toglie il server `scheda` dalla configurazione: il ramo risponde «non disponibile» e il resto non cambia.
- Il contratto 2 resta invariato. In `docs/contratti.md` si aggiungono i nuovi strumenti (come informazione) e il gruppo viene avvisato.

## Open Questions

- Percentuali esatte dei pasti e coefficienti LAF: si fissano verificando i LARN durante l'implementazione, senza effetti su spec e struttura.
- Elenco preciso dei codici candidati del catalogo per ogni categoria: si sceglie in fase di implementazione tra i prodotti con Nutri-Score A/B.
