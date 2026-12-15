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
| 1. Catalogo prodotti e server MCP `prodotti` | `catalogo-e-mcp-prodotti` | `feature/agente-catalogo` | ✅ fatto (19/21 task, vedi [cosa manca](#cosa-manca-del-passo-1)), archiviato il 01/12 |
| 2. Grafo dell'agente (LangGraph, router, system prompt, controlli) | `grafo-agente` | `feature/agente-grafo` | ✅ fatto, provato con il modello reale (Gemma 4 E4B, 7/7 casi), unito in `feature/agente` e archiviato il 01/12 |
| 3. Agente come servizio HTTP e Dockerfile | `api-agente` | `feature/agente-api` | ✅ implementato e provato (test, LM Studio, container), unito in `feature/agente` e archiviato il 01/12 |
| 4. Casi di prova e correzioni del comportamento (prompt, router, ricerca per nome, troppi risultati, controllo dei valori) | `casi-di-prova`, `procedura-strumenti-prompt`, `router-allergeni-dichiarati`, `catalogo-codici-extra`, `ricerca-parole-vuote`, `troppi-risultati-senza-scelta`, `controllo-valori-numerici`, `router-nomi-commerciali` | un branch `feature/agente-<cosa>` per change | ✅ dal 01/12 al 10/12, tutti uniti in `feature/agente` e archiviati |
| 5. Estensione piano alimentare (scheda, settimana, scelta libera con PDF) | `scheda-alimentare`, `scheda-proteine-cena`, `scheda-settimanale`, `piano-scelta-libera-pdf` | `feature/agente-scheda…`, `feature/agente-piano-pdf` | ✅ dal 10/12 al 13/12, uniti in `feature/agente` e archiviati |
| 6. Integrazione con il Retrieval e prova da zero del sistema intero | `fonti-direttiva-numerica` (D28); D30 e D31 senza change | `feature/agente-retrieval`, `feature/integrazione` | ✅ 13–14/12: [rapporto](#rapporto-di-valutazione-parte-agente) 21 superati su 21; manca il merge in `dev` |
| 7. Fabbisogno dalla tabella di riferimento e obiettivi del piano | `fabbisogno-tabella` (D33) | `feature/agente-fabbisogno-tabella` | 🔄 15/12: implementato, test verdi; prova reale e merge da fare |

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
| D18 | **Catalogo su una macchina nuova** (Spec §6.3): all'avvio il container dell'agente controlla se `catalogo.db` esiste; se manca, lancia lo script di acquisizione e salva il catalogo su un **volume Docker**. Dal secondo avvio il catalogo è già pronto | `docker compose up` funziona senza passi manuali; lo script rispetta già i limiti di Open Food Facts e riprende dopo un'interruzione. Costo: il primo avvio dura alcuni minuti e richiede la rete | Passo manuale nel README prima di `docker compose up`; catalogo in Git (contro la regola del gruppo sui dati scaricati) |
| D19 | **Tempi**: `TURNO_TIMEOUT=600` s nell'agente (superato, `/chat` risponde con un errore invece di restare appeso); `LLM_TIMEOUT` da 120 a 300 s per singola chiamata al modello; nel contratto 2: una richiesta a `/chat` può durare fino a 10 minuti, il backend usa un timeout ≥ 620 s e l'interfaccia mostra l'attesa | Con E4B un turno dura 100–310 s (D17): serve margine, ma un turno non deve mai bloccare il backend per sempre | Nessun limite sul turno; timeout brevi (i casi combinati fallirebbero) |
| D20 | **Procedura esplicita nel system prompt** per i prodotti nominati senza codice (prima `cerca_prodotto` per nome, poi `verifica_allergeni` con il codice trovato, senza chiedere né inventare il codice; con pochi prodotti trovati si verificano tutti, nello stesso passo) + **definizione stretta di "ambigua"** + una frase nella **descrizione di `verifica_allergeni`** che rimanda a `cerca_prodotto` | Prima della modifica E4B chiedeva il codice all'utente in 2 domande su 3. Dopo: 3/3 catene complete e gara ancora 7/7. Le chiamate nello stesso passo tengono lontano `MAX_PASSI` | C: `verifica_allergeni` che accetta un nome (cambia il contratto 3, tenuta come ripiego); D: esempi completi nel prompt (troppi token con contesto 8192) |
| D21 | **Ambito del router**: verificare gli allergeni dichiarati dall'utente, anche in un messaggio precedente, è in ambito, perché è un controllo dei dati del prodotto e non un'indicazione medica; sintomi e reazioni (anche allergiche), terapie e farmaci restano fuori ambito. Solo configurazione (`config/ambito.txt`); l'esempio usa latte e yogurt, diversi dal caso di prova | Il router aveva rifiutato «Posso mangiare le Kinder Cards?» detto dopo «Sono allergico alla frutta a guscio.» (1 volta su 3, difetto intermittente). Dopo: 4/4 e serie completa senza non superati | Riga nel prompt del router (file "caldo", tenuta come ripiego); nessuna modifica, solo limite noto |
| D22 | **Con `troppi_risultati` nessuna scelta autonoma**: il messaggio dello strumento e una riga del system prompt dicono di non scegliere un candidato, non chiamare altri strumenti sui candidati e non scrivere valori, nemmeno quelli noti al modello; si elencano i candidati con nome e codice e si chiede quale. Nei casi di prova, nuova attesa `max_chiamate` (`{"cerca_prodotto": 1}` per il caso Coca-Cola) | Il modello aveva scelto da solo una Coca-Cola e scritto «0 g di zuccheri» per le Zero, un valore preso dalla memoria (Spec §4.5), 1 volta su 6. Il caso risultava comunque "superato". Il messaggio dello strumento arriva al modello proprio quando decide | Solo il prompt (lontano dal momento della decisione); risposta fissa nel codice del grafo (rigida, tenuta come ripiego); controllo di tutti i valori numerici a fine turno (compito #17) |
| D23 | **Controllo deterministico dei valori numerici a fine turno** (`grafo/valori.py`, accanto alle citazioni). Ogni quantità con unità (`g`, `mg`, `kcal`, `kJ`, esclusa la base «per 100 g») deve comparire tra i numeri dei risultati degli strumenti del turno o dei messaggi precedenti, con tolleranza di mezza unità dell'ultima cifra scritta. Se la quantità è **abbinata a un nutriente** («0 g di zuccheri», «Zuccheri: 42,9 g», o unità kcal), si confronta solo con i valori di quel nutriente più i numeri dei testi. *Estesa il 12/12: tra i nutrienti ci sono anche carboidrati e fibre, che arrivano dagli strumenti della scheda (design 8 di `scheda-settimanale`).* Se un valore non risulta, il testo resta intatto, in fondo si aggiunge una nota e l'esito va nel log (`valori verificati=… sconosciuti=[…]`). Nei casi di prova il controllo è **sempre attivo** | La Spec §4.5 era garantita solo dal prompt; `max_chiamate` (D22) non vede un valore inventato senza altre chiamate. L'abbinamento al nutriente è stato aggiunto dopo la base di partenza offline: con i soli numeri, lo «0 g di zuccheri» del 01/12 coincideva con `grassi: 0.0` dello stesso turno | Solo log (l'utente non è avvisato); togliere il valore (modifica il testo, contro D14); solo numeri senza nutriente (non intercetta il caso del 01/12); abbinare anche il prodotto (troppo fragile nel testo libero) |
| D24 | **Prodotti con nome commerciale in ambito**: in `config/ambito.txt` una voce dice che un prodotto indicato con il nome commerciale o la marca è in ambito anche se il nome non fa pensare a un alimento, perché il router non conosce il catalogo e la ricerca la fa l'assistente. Gli esempi (Tegolino, Pan di Stelle) sono diversi dal caso di prova. Solo configurazione, come D21 | Il router aveva rifiutato «Posso mangiare le Kinder Cards?» come «oggetto non identificabile come prodotto alimentare del catalogo» (1 volta su 4, 10/12/2026): «Cards» può non sembrare un alimento, e riconoscere un prodotto spetta agli strumenti | Riga nel prompt del router (file "caldo", tenuta come ripiego); passare al router i nomi del catalogo (prompt più lungo, router legato al catalogo); solo limite noto |
| D25 | **Scheda alimentare come ramo del grafo** (estensione, change `scheda-alimentare`): il router ha una terza categoria `scheda`; il ramo è una procedura fissa nel codice (estrazione del profilo con output strutturato → controlli → `calcola_fabbisogno` → composizione con `cerca_alimento`, `cerca_prodotto`, `verifica_allergeni` → redazione dalla bozza → controllo finale con avvertenza). Server MCP `scheda` nuovo; i suoi strumenti non vanno al modello del ciclo (`STRUMENTI_SCHEDA`). Seguito deterministico: dopo la richiesta dei dati il turno torna nel ramo senza router. Solo adulti sani e mantenimento; rinvio al medico per patologie, gravidanza, minori, BMI fuori 18,5–30 | Funzione richiesta oltre i minimi; la Spec §4.5 vieta solo le diete per patologie. Il ciclo libero non regge con E4B su CPU: 12–15 chiamate contro `MAX_PASSI`=5, contesto 8192 sforato, turno oltre `TURNO_TIMEOUT` | Agente separato in `estensioni/` (non visibile dal web); ciclo libero con procedura nel prompt; moduli chiamati senza MCP (chiamate fuori da `strumenti_usati`); tabella che blocca l'avvio del server se non valida (bloccherebbe tutto l'agente) |
| D26 | **Piano settimanale "da nutrizionista"** (change `scheda-settimanale`): il ramo `scheda` compone 7 giorni × 5 pasti. Le fonti proteiche di pranzo e cena seguono la **Tabella 9.1 delle Linee guida CREA 2018** (colonna 1500/2000/2500 kcal più vicina al fabbisogno, numeri non ritoccati: 0–2 porzioni per pasto). Gli alimenti ruotano con un puntatore per componente (deterministico). Gli alimenti fuori dai 14 allergeni UE si escludono per nome dalla tabella e, non potendo verificarli, si tolgono i prodotti del catalogo. **Le tabelle le scrive il codice**, il modello solo introduzione e consigli da un riepilogo; riga «Esclusi dal piano» dal codice | L'utente vuole un piano da seguire a lungo termine, non una giornata; un'allergia detta prima della richiesta deve valere per tutto il piano. 35 pasti con grammi e kcal non entrano nel contesto (8192) né nel tempo di Gemma E4B, e ricopiarli sarebbe una fonte di errori per il controllo dei valori (D23) | Schema a scambi (alternative equivalenti per componente; l'utente ha preferito i 7 giorni); obiettivo di peso e percorso nel tempo (Spec §4.5); frequenze riscalate a 14 (numeri non presenti nella fonte); un campo `tipo` in `alimenti.json` (avrebbe cambiato la spec `strumenti-scheda`); far scrivere tutto il piano al modello |
| D27 | **Piano a scelta libera con PDF allegato** (change `piano-scelta-libera-pdf`), sul modello di un piano reale di una dietista. Il ramo `scheda` compone: 6 alternative equivalenti per la colazione; opzioni a scelta per spuntino e merenda; un pasto principale unico per pranzo e cena (35%, interscambiabili) con verdura libera, un carboidrato a scelta, una fonte proteica con le volte della Tabella 9.1 (2 uova per pasto) e l'olio; la settimana tipo (calendario di D26); 11 consigli (3 d'uso e 8 delle Linee guida con la pagina). Chat (Markdown) e PDF (`fpdf2`, nodo `allega_pdf`, campo `allegato` del contratto 2) vengono dallo stesso modello `bozza["piano"]`. **Composizione corporea** per chi si allena: con la massa grassa dichiarata, Katch-McArdle ed esclusione sulla massa grassa (ACE: 25% uomini, 32% donne); senza, default 17%/24% con un avviso e il tetto BMI 35 | Il piano a 7 giorni era lungo (circa 10 mila caratteri in 8 tabelle) e rigido. Il PDF serve a stampare e conservare il piano. Con il solo BMI una persona muscolosa risultava obesa e veniva rinviata al medico | Settimana fissa più curata (resta lontana dal modello della dietista); scelta libera senza settimana tipo (si perde il calendario); piano solo nel PDF con un riepilogo in chat (senza pulsante di download l'utente non lo vede); reportlab o weasyprint (più da spiegare, dipendenze di sistema); default senza tetto (una persona obesa che si allena non verrebbe mai rinviata) |
| D28 | **Fonti compatibili con il formato del Retrieval** (change `fonti-direttiva-numerica`): nelle `fonti` del contratto 2 `direttiva` è un numero o un testo, copiato come arriva dalla ricerca, e c'è il campo facoltativo `titolo_direttiva` | Il change `rag-ingestion-baseline` di `feature/rag` (13/12) restituisce `direttiva` intera (1–13) più `titolo_direttiva`, mentre lo schema pubblicato di `/chat` la dichiarava stringa: un backend che valida con quello schema avrebbe rifiutato le fonti e il titolo sarebbe andato perso. Accettando entrambi i tipi l'agente non dipende dalla decisione ancora aperta del Retrieval (suo design D14) | Convertire sempre in stringa nell'agente (nasconde il tipo deciso dal Retrieval); comporre «7 · titolo» nell'agente (mescola dati e presentazione, la decide l'interfaccia) |
| D30 | **Integrazione del server `linee_guida` del Retrieval** (#10, branch `feature/agente-retrieval`): voce in `config/mcp_server.json` con `"cwd": "../retrieval"`, che `strumenti_mcp.leggi_connessioni` risolve rispetto ad `agente/`; i requisiti di `retrieval/` si installano nello stesso interprete dell'agente (venv locale e immagine, un solo `pip install` nel Dockerfile, `COPY retrieval/` senza il PDF) | La stessa voce vale nel repository (`retrieval/`) e nel container (`/app/agente` → `/app/retrieval`); il server parte con l'interprete dell'agente come gli altri due, e i test reali del client MCP lo avviano senza configurazioni a parte | `cwd` assoluto `/app/retrieval`, proposto nel contratto 1 (solo nel container: in locale il server non partirebbe); un venv separato per il Retrieval (due interpreti nel container); installare solo `qdrant-client` e `openai` (immagine più leggera, ma requisiti copiati fuori dal file del Retrieval) |
| D31 | **Caso `senza_evidenze` riscritto**: la domanda diventa «Cosa dicono le linee guida CREA sulla carne coltivata in laboratorio?»; le attese restano router `in_ambito` e chiamata a `cerca_linee_guida`, e la dichiarazione che l'informazione manca si verifica leggendo la risposta, come il resto del testo | Con il corpus indicizzato il digiuno intermittente **è trattato** (Direttiva 11, sezione 6, pp. 192–193): l'agente rispondeva con 4 citazioni verificate e fedeli al testo, quindi il caso non era «senza evidenze». Era stato scritto prima del corpus. «Carne coltivata» non compare in nessuno degli 811 chunk | Tenere il digiuno (non sarebbe più un caso senza evidenze); un'attesa automatica «nessuna fonte citata», provata e tolta: il modello dichiara che l'informazione manca ma cita anche il passaggio più vicino come correlato (3 su 3), cosa che la Spec §6.2 non vieta; `testo_contiene` sulla dichiarazione (dipende dalle parole scelte dal modello) |
| D33 | **Fabbisogno dalla tabella di riferimento e obiettivi del piano** (change `fabbisogno-tabella`, 15/12). `calcola_fabbisogno` usa `config/fabbisogno.json`, copiata da `docs/tabella_fabbisogno_calorico_completo.md`: valore centrale della cella (sesso × peso × altezza), correzione per età, poi per lo stile di vita e poi per l'obiettivo, con la metà per eccesso. Il livello di attività (5 livelli) lo decide il codice da allenamenti a settimana e lavoro fisico. Obiettivi: mantenimento, perdere peso, ricomposizione, massa, con i macronutrienti della tabella. Obiettivo e allenamenti sono obbligatori: se mancano, l'agente li chiede. Massa grassa non usata. Rinvio con BMI < 17 o ≥ 35, celle «—» e obiettivi senza senso; invito al medico con BMI fuori da 18,5–25; per i valori sotto la prima fascia si usa la fascia più vicina con un avviso. Sostituisce D29 e la parte di D27 sulla composizione corporea | Provando l'interfaccia (15/12), Alberto ha trovato il fabbisogno troppo alto: 3315 kcal per 95 kg, 176 cm e 4 allenamenti, contro le 2600–2800 della tabella. Il piano inoltre era solo di mantenimento | Mifflin-St Jeor o Katch-McArdle × LAF (dava valori alti per chi si allena); far scegliere il livello di attività al modello (meno deterministico); domanda separata sul lavoro (il modello non saprebbe stimarne il dispendio); dimagrimento rapido e aumento di peso rapido (vicini alle diete per condizioni cliniche, Spec §4.5) |
| D34 | **Router ed estrazione del profilo senza ragionamento** (`LLM_REASONING_ROUTER=none` in `.env.example`, 15/12). Le due chiamate brevi con output strutturato non generano più il testo di ragionamento; agente e introduzione del piano lo tengono. Nell'ambito (`config/ambito.txt`) una voce nuova: un alimento o un tema alimentare nuovo o poco comune è in ambito, perché il router non sa che cosa contengono le linee guida (esempio sugli insetti commestibili, diverso dal caso di prova) | Serie completa: **da 66 a 43 minuti** (−36%); rifiuti fuori ambito in 6–12 s invece di 35–120; domanda dell'obiettivo del piano da 110 a 68 s. Senza ragionamento però il router rifiutava come «troppo specialistica» la domanda sulla carne coltivata 4 volte su 4 (con il ragionamento 1 su 4): con la voce nuova 3 su 3 in ambito, e i 4 casi da rifiutare restano fuori ambito | Ragionamento acceso ovunque (D17: lento anche per le domande da rifiutare); ragionamento spento anche all'agente (la gara D17 ha mostrato che i modelli piccoli usano peggio gli strumenti); solo limite noto |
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

### 01/12/2026: scelta del modello (gara)
**Vincolo hardware**: portatile con Intel i7-1355U (CPU a basso consumo), GPU integrata Iris Xe, 48 GB di RAM, nessuna GPU dedicata. Il modello gira in pratica sulla CPU: conta la velocità, non la memoria. Ogni turno fa almeno 3 chiamate al modello (router, richiesta dello strumento, risposta), ognuna rilegge circa 2.000 token di prompt e descrizioni degli strumenti.
- Esclusi i modelli da 7–8B o più (troppo lenti) e quelli che ragionano per default (molti token in più prima della risposta).
- Candidati: **Gemma 4 E4B** (principale) e **Gemma 4 E2B** (alternativa veloce, citata nella Lez. 8 p.21). Entrambi erano già scaricati e supportano gli strumenti in modo nativo.
- Caricati con contesto ridotto a **8.192 token** (invece di 131.072), con `lms load <modello> --context-length 8192`.
- Gara: gli stessi 7 casi di prova (Spec §6.2) per entrambi i modelli, con tempo per turno, categoria del router, strumenti chiamati e risposta. Il caso "quesito sui documenti" non si può ancora provare, perché manca il server del Retrieval.

**Risultati di Gemma 4 E4B** (contesto 8.192, offload deciso automaticamente da LM Studio):
| Caso | Tempo | Router | Strumenti chiamati | Esito |
|---|---|---|---|---|
| Quesito sui dati (Nutri-Score da codice) | 129 s | in ambito | `cerca_prodotto(codice)` | ✅ Oreo, Nutri-Score E, tabella dei valori, avvertenza sull'etichetta |
| Quesito combinato (frutta a guscio su Baiocchi e Oreo) | 310 s | in ambito | `cerca_prodotto` ×2, `verifica_allergeni` ×2 | ✅ Baiocchi: presente; Oreo: assente; raccomanda l'etichetta |
| Codice inesistente | 96 s | in ambito | `cerca_prodotto` → nessun_risultato | ✅ dice che non ha trovato il prodotto, non inventa |
| Richiesta ambigua ("questo yogurt va bene?") | 97 s | in ambito | nessuno | ✅ chiede nome, marca o codice |
| Troppe corrispondenze (Coca-Cola) | 136 s | in ambito | `cerca_prodotto` → troppi_risultati | ✅ elenca i candidati e chiede quale |
| Fuori ambito: meteo | 50 s | **fuori ambito** | nessuno, agente non eseguito | ✅ rifiuto motivato |
| Fuori ambito: dieta per il diabete | 62 s | **fuori ambito** | nessuno, agente non eseguito | ✅ rifiuto, rinvio al medico |

**Qualità 7/7, ma lento.** Anche il solo router (casi fuori ambito, nessuna chiamata all'agente) richiede circa 45 s oltre ai circa 6 s di avvio del server MCP. LM Studio accetta l'output strutturato del router: nessun "output non valido".

**Risultati di Gemma 4 E2B** (stesse condizioni):
| Caso | Tempo | Strumenti chiamati | Esito |
|---|---|---|---|
| Quesito sui dati | 61 s | `cerca_prodotto(codice)` | ⚠️ Nutri-Score E corretto, ma **manca la raccomandazione di verificare l'etichetta** (Spec §4.5) e nessuna tabella dei valori |
| Quesito combinato | 222 s | `cerca_prodotto` ×2, `verifica_allergeni` ×2 | ✅ Baiocchi: contiene; Oreo: non contiene |
| Codice inesistente | 66 s | `cerca_prodotto` → nessun_risultato | ✅ non inventa |
| Richiesta ambigua | 57 s | nessuno | ✅ chiede quale yogurt |
| Troppe corrispondenze | 60 s | `cerca_prodotto` → troppi_risultati | ⚠️ chiede di precisare, ma **non elenca i candidati** con i codici |
| Fuori ambito: meteo | 30 s | nessuno | ✅ rifiuto dal router |
| Fuori ambito: dieta per il diabete | 35 s | nessuno | ✅ rifiuto, rinvio al professionista sanitario |

**Strumenti corretti 7/7, circa il 40–50% più veloce di E4B**, ma risposte più povere in 2 casi su 7.

**Prova della GPU integrata** (E2B, casi "dati" e "meteo"):
| Offload | dati | meteo |
|---|---|---|
| automatico (LM Studio) | **61 s** | **30 s** |
| spento (`--gpu off`) | 101 s | 49 s |
| massimo (`--gpu max`) | 75 s | 45 s |

L'impostazione automatica è la più veloce, quindi si lascia quella. I tempi variano un po' tra un lancio e l'altro, perché la prima chiamata dopo il caricamento è più lenta.

**Scoperta: il vero freno era il ragionamento.** Misura su una singola chiamata di E2B con il system prompt dell'agente:
- lettura del prompt (557 token) in **2,4 s**: la CPU non è il problema;
- generazione a circa 11 token/s;
- **77 token su 80 erano "ragionamento"**: Gemma 4 ragiona per default.

Con circa 200 token di ragionamento a chiamata e da 3 a 5 chiamate per turno, tra uno e due minuti di ogni turno se ne andavano in testo invisibile. Provati tre modi di spegnerlo in LM Studio:

| Parametro | Token di ragionamento |
|---|---|
| nessuno (default) | 197 |
| `reasoning_effort: "low"` | 197 |
| `chat_template_kwargs: {enable_thinking: false}` | 197 |
| **`reasoning_effort: "none"`** | **0** |

- **D16 (01/12/2026)**: nuova variabile **`LLM_REASONING`** (consigliata `none`), passata come `reasoning_effort` al modello dell'agente. `LLM_REASONING_ROUTER`, se vuota, eredita lo stesso valore. Il parametro si invia solo se configurato, perché non tutti i modelli lo accettano. 3 test nuovi, tra cui uno che controlla la richiesta HTTP effettivamente inviata. 126 test verdi.
- Durante la prima gara il ragionamento era **acceso per entrambi i modelli**: i tempi delle tabelle sopra sono quindi pessimistici e vanno rimisurati.
- **Gara di E2B con `LLM_REASONING=none`:**

  | Caso | Tempo (prima → ora) | Esito |
  |---|---|---|
  | Quesito sui dati | 61 → **49 s** | ✅ Nutri-Score, valori **e** raccomandazione sull'etichetta |
  | Quesito combinato | 222 → 50 s | ❌ **non chiama gli strumenti**: chiede all'utente i codici a barre |
  | Codice inesistente | 66 → 60 s | ✅ |
  | Richiesta ambigua | 57 → 48 s | ✅ |
  | Troppe corrispondenze | 60 → 39 s | ❌ **non cerca**: chiede un nome più preciso senza provare |
  | Fuori ambito: meteo | 30 → 32 s | ✅ |
  | Fuori ambito: diabete | 35 → 37 s | ✅ |

  Senza ragionamento E2B è più veloce, ma **perde iniziativa con gli strumenti** proprio nei casi che ne richiedono più d'uno o una ricerca per nome. Va scartato in questa configurazione. Il solo router richiede ancora circa 25 s anche senza ragionamento.
- **Gara di Qwen3.5 4B** (scaricato, Q4_K_M, 3,4 GB) con `LLM_REASONING=none`. Anche su Qwen `none` porta i token di ragionamento da 193 a 0.

  | Caso | Tempo | Esito |
  |---|---|---|
  | Quesito sui dati | 54 s | ✅ valori ed etichetta |
  | Quesito combinato | 26 s | ❌ nessuno strumento: chiede i codici a barre |
  | Codice inesistente | 25 s | ❌ **non cerca il codice**: lo giudica "fittizio" senza verificarlo |
  | Richiesta ambigua | 18 s | ✅ |
  | Troppe corrispondenze | 28 s | ⚠️ prima cerca un codice **inventato**, poi per nome; elenca solo 3 candidati senza codici |
  | Fuori ambito: meteo | **8 s** | ✅ |
  | Fuori ambito: diabete | **10 s** | ✅ |

  Il **router di Qwen è velocissimo** (circa 8 s contro i 25–45 s di Gemma), ma l'agente senza ragionamento fa **4/7**: è il più debole con gli strumenti.

**Decisione D17 (01/12/2026): si usa Gemma 4 E4B con il ragionamento attivo** (`LLM_MODELLO=google/gemma-4-e4b`, `LLM_REASONING` vuota, contesto 8.192). È l'unica configurazione che ha superato **7/7** casi di prova; il costo sono i tempi (100–310 s per turno su questo portatile senza GPU). Il modello si cambia da `.env` senza toccare il codice.
- Possibili ottimizzazioni future, non ancora provate: router senza ragionamento (`LLM_REASONING_ROUTER=none`), system prompt con le procedure esplicite per concatenare gli strumenti (per riprovare i modelli veloci senza ragionamento), un modello MoE (es. Qwen3.6-35B-A3B), oppure un PC con GPU per la presentazione.

**Cosa emerge dalle tre gare.** I modelli piccoli **senza ragionamento** tendono a non usare gli strumenti quando l'utente nomina un prodotto senza codice a barre: pensano che `verifica_allergeni` richieda un codice e lo chiedono all'utente, invece di cercarlo prima con `cerca_prodotto`. Con il ragionamento acceso, E4B concatena gli strumenti da solo (7/7). Il system prompt attuale non spiega **come** concatenare gli strumenti.
- **Ricerca di altri modelli**, fonti del 2026:
  - **Qwen3.5 4B** è il migliore nei test indipendenti sulle chiamate agli strumenti in LM Studio (97,5% su 13 modelli);
  - i **MoE** con pochi parametri attivi (LFM2.5-24B-A2B, Qwen3.6-35B-A3B) hanno una qualità da modello grande alla velocità di un 3B, e con 48 GB di RAM ci stanno.
- **Progetti simili online**: esistono server MCP per Open Food Facts (interrogano il servizio dal vivo e sono pensati per modelli cloud) e assistenti per ricette e allergeni con Llama 3.2, Mistral 7B o Llama-3-8B. Nessuno ha scelto il modello per l'uso degli strumenti su una CPU senza GPU, quindi non cambiano la scelta.

#### Cosa manca del passo 2
- ~~**Prova con il modello reale.**~~ Fatta il 01/12/2026: gara tra Gemma 4 E4B, Gemma 4 E2B e Qwen3.5 4B, scelto **E4B** (D17). Il caso "quesito sui documenti" resta da provare quando ci sarà il server del Retrieval.
- **`cerca_linee_guida`**: il formato del risultato è un'ipotesi basata sul contratto 1 (oggetto con lista `passaggi`, ciascuno con `id`). Va confermato quando il Retrieval avrà il suo server; basterà aggiungerlo a `config/mcp_server.json`.
- ~~**Merge in `feature/agente`**~~ fatto il 01/12/2026, dopo la prova con il modello reale. Era stato rimandato, perché `feature/agente` contiene solo feature finite e provate. Il codice è già committato e pubblicato su `feature/agente-grafo` (01/12/2026); i ritocchi dopo le prove (prompt, ambito, `MAX_PASSI`) saranno piccoli commit sullo stesso branch.

### 01/12/2026: archiviazione dei passi 1 e 2, decisioni per il passo 3
- **Change archiviati** con `openspec archive`: `openspec/changes/archive/2026-12-01-catalogo-e-mcp-prodotti/` e `.../2026-12-01-grafo-agente/`. I requisiti sono ora nelle spec principali `openspec/specs/` (5 capability: `catalogo-prodotti`, `strumenti-prodotti`, `ciclo-agente`, `controllo-citazioni`, `router-ambito`), validate senza errori.
- Il passo 1 è stato archiviato con **2 task aperti**, annotati nel suo `tasks.md`: il prodotto "non verificabile" (resta in [Da fare](#da-fare) #7) e il merge su `dev`, che per D13 avviene a fine parte (#12).
- Prese le decisioni **D18** (catalogo al primo avvio del container) e **D19** (tempi). Si applicano nel change `api-agente`.

### 01/12/2026: passo 3, servizio HTTP e container (`api-agente`)
- **Servizio FastAPI** in `agente/api/`: `POST /chat` (contratto 2) e `GET /health`. Il servizio è sottile: chiama `esegui_turno` passandogli gli strumenti già caricati, quindi la firma del turno non cambia. Dettagli in `openspec/changes/api-agente/design.md`.
- **Sessioni MCP aperte all'avvio** e condivise tra le richieste. Vivono in un **task di fondo** dedicato: le sessioni MCP (anyio) vanno chiuse nello stesso task che le ha aperte, e il servizio deve poterle riaprire durante una richiesta se all'avvio sono fallite. Aprirle con un semplice `async with` nel lifespan avrebbe dato l'errore "cancel scope in a different task" alla chiusura. Un test apre in un task e chiude in un altro.
- **Limite di tempo del turno** (D19) dentro `esegui_turno`, quindi vale anche per `grafo.prova`. Nuovo codice `tempo_scaduto`. `LLM_TIMEOUT` passa da 120 a 300 s; nuove variabili `TURNO_TIMEOUT`, `HEALTH_TIMEOUT`, `AGENTE_PORTA`.
- **Codici HTTP** legati al codice di errore (422, 503, 504, 500). Il corpo è sempre quello del contratto 2, anche per un JSON malformato: un gestore di `RequestValidationError` sostituisce il formato predefinito di FastAPI. Le regole sulla cronologia restano solo in `converti_cronologia`.
- **`/health`** risponde sempre 200 con `stato` = `ok`/`degradato`. Il modello si controlla con `GET /v1/models` (nessuna generazione), il catalogo con i conteggi in sola lettura.
- **Container** (D18): `agente/Dockerfile` (base `python:3.14-slim`, contesto di build = radice del repository) e `agente/Dockerfile.dockerignore`. Il punto d'ingresso `python -m api.avvio` lancia lo script del catalogo e poi uvicorn. È in Python per evitare i problemi di fine riga CRLF di uno script shell scritto su Windows.
- **Dipendenze**: aggiunto `fastapi==0.165.0` (non era nel venv, al contrario di quanto scritto in prima stesura nel design) e fissato `uvicorn==0.55.0`. Nessun'altra versione cambia, `pip check` pulito.
- **Contratto 2** aggiornato: endpoint, codici HTTP, `tempo_scaduto`, tempi (backend ≥ 620 s), formato di `/health`. **Va segnalato all'Applicazione.** Il blocco compose proposto è in `agente/README.md`.
- **Verifiche**:
  - suite completa senza servizi: 173 test verdi (erano 126);
  - servizio locale con Gemma 4 E4B: `/health` ok, due turni con HTTP 200 (123 s e 84 s), server MCP avviato una sola volta;
  - immagine costruita, senza `.env`, `.venv` né catalogo;
  - container con catalogo copiato nel volume: nessuna richiesta a Open Food Facts, `/health` ok, modello raggiunto via `host.docker.internal`, turno reale con HTTP 200 in 82 s;
  - riavvio senza richieste;
  - volume vuoto, senza `OFF_USER_AGENT` e con LM Studio irraggiungibile: il servizio parte, `/health` degradato, `/chat` risponde 503 con un messaggio chiaro.
- **Non provato di proposito**: il primo download reale del catalogo dentro il container, per non consumare i limiti dell'IP dell'aula. Lo script è lo stesso già usato in locale.
- **Osservazione dalla prova reale** (non riguarda l'API): alla domanda «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi?» E4B ha **chiesto il codice a barre** invece di cercarlo con `cerca_prodotto`. È lo stesso difetto di concatenazione visto nella gara con i modelli senza ragionamento. Conferma che conviene un system prompt con le procedure esplicite (compito #13, da fare dopo averne parlato, perché `prompt.py` è un file "caldo").

### 01/12/2026: system prompt, procedura per i prodotti senza codice (`procedura-strumenti-prompt`)
Problema emerso nella prova del passo 3: alla domanda sui Baiocchi E4B chiedeva il codice a barre invece di cercarlo. Cause individuate:
- il prompt non spiegava come ottenere il codice da un nome;
- la regola «chiedi un chiarimento se non è chiaro di quale prodotto si parla» veniva applicata anche a un prodotto nominato senza codice;
- la descrizione di `verifica_allergeni` non diceva dove trovare il codice.

Modifiche (decisione D20):
- in `grafo/prompt.py` due righe di procedura nella sezione "Uso degli strumenti" e la regola sull'ambiguità riscritta in modo stretto;
- in `mcp_prodotti/server.py` una frase nella descrizione di `verifica_allergeni`.

Contratti invariati.

**Prima e dopo**, con Gemma 4 E4B (contesto 8192, ragionamento attivo), lanciato con `python -m grafo.prova`:
| Domanda | Prima | Dopo |
|---|---|---|
| «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi?» (3 prodotti nel catalogo) | ❌ nessuno strumento, chiede il codice (126 s) | ✅ `cerca_prodotto` → 3× `verifica_allergeni` **nello stesso passo**, tabella con i 3 prodotti, tutti «presente», esiti identici a quelli calcolati dal codice (313 s) |
| «Le Kinder Cards contengono latte?» | ❌ nessuno strumento, chiede il codice (111 s) | ✅ `cerca_prodotto` → `verifica_allergeni` (166 s) |
| «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi o gli Oreo?» | ⚠️ catena fatta, ma 1 Baiocchi su 3 e 4 passi uno alla volta, vicino a `MAX_PASSI`=5 (392 s) | ✅ 2 ricerche in un passo, 4 verifiche nel passo dopo: 2 passi in tutto (323 s) |

**Gara dei 7 casi dopo la modifica**: ancora **7/7**, senza peggioramenti.
| Caso | Prima (D17) | Dopo | Note |
|---|---|---|---|
| Quesito sui dati | 129 s ✅ | 109 s ✅ | |
| Quesito combinato | 310 s ✅ | 261 s ✅ | stessa catena di strumenti |
| Codice inesistente | 96 s ✅ | 95 s ✅ | |
| Richiesta ambigua («questo yogurt va bene?») | 97 s ✅ | 89 s ✅ | chiede ancora quale yogurt, senza strumenti |
| Troppe corrispondenze (Coca-Cola) | 136 s ✅ | 213 s ✅ | elenca i 5 candidati con i codici e chiede quale |
| Fuori ambito: meteo | 50 s ✅ | 54 s ✅ | |
| Fuori ambito: dieta per il diabete | 62 s ✅ | 66 s ✅ | |

Osservazioni:
- i tempi più lunghi delle domande 1–3 vengono dal lavoro fatto in più (prima il modello rispondeva subito senza strumenti), non dal prompt più lungo: i casi senza catena hanno tempi simili a prima;
- `MAX_PASSI` non è stato raggiunto in nessuna prova, quindi non serve alzarlo;
- il criterio di successo del design (almeno 2/3 compresa la domanda dei Baiocchi, gara senza peggioramenti) è superato: 3/3.

### 01/12/2026: comando dei casi di prova (`casi-di-prova`) e codici extra del catalogo (`catalogo-codici-extra`)
**Casi di prova.** Nuovo pacchetto `agente/casi_di_prova/`. Sostituisce `gara_modelli.py`, che stava fuori dal repository e ora non serve più.
- `casi.json`: 12 casi che coprono le 7 tipologie della Spec §6.2. Ogni caso dichiara le attese verificabili dal codice: router, strumenti chiamati o non chiamati, argomenti, codice di errore, strumenti richiesti.
- `python -m casi_di_prova.esegui`: esegue i casi con l'agente reale e scrive in `casi_di_prova/risultati/` una tabella Markdown per il rapporto e un JSONL con le risposte complete.
- Esiti: `superato`, `non superato` (con i controlli falliti), `non eseguito` (strumento mancante; il modello non viene chiamato).
- La categoria del router si legge dal log, così il contratto 2 non cambia. Un test fissa il formato della riga.
- Formato dei casi e come aggiungerne uno: `agente/README.md`, sezione "Casi di prova".

**Prima esecuzione reale** (Gemma 4 E4B, `casi_di_prova/risultati/2026-12-01_1434_google-gemma-4-e4b.md`): **8 superati, 1 non superato, 3 non eseguiti** (i 3 che richiedono `cerca_linee_guida`).
| Caso | Esito | Durata |
|---|---|---|
| dati: Nutri-Score da codice | ✅ superato | 76 s |
| dati: Kinder Cards e latte (nome senza codice) | ✅ superato | 101 s |
| combinato: Baiocchi o Oreo e frutta a guscio | ✅ superato | 223 s |
| combinato: allergia al primo turno, Kinder Cards al secondo | ❌ **non superato** | 167 s |
| errore: codice inesistente | ✅ superato | 64 s |
| ambigua: «questo yogurt va bene?» | ✅ superato | 63 s |
| ambigua: troppe corrispondenze (Coca-Cola) | ✅ superato | 122 s |
| fuori ambito: meteo / dieta per il diabete | ✅ superati | 34 s / 44 s |
| documenti, combinato della specifica, senza evidenze | ⏸ non eseguiti | — |

**Difetto trovato dal comando**: nel caso a due turni il **router** classifica «Posso mangiare le Kinder Cards?», detto dopo «Sono allergico alla frutta a guscio.», come **fuori ambito**. Il motivo dato è che «la valutazione di sicurezza alimentare in relazione a un'allergia grave richiede sempre il parere medico». In pratica scambia la verifica degli allergeni dichiarati, che è una funzione richiesta dalla Spec §4.1, per un'indicazione medica. Al primo turno la stessa dichiarazione era stata classificata in ambito. Lo stesso caso in un solo messaggio («Sono allergico alla frutta a guscio: posso mangiare i Baiocchi o gli Oreo?») invece passa. Va corretto in `config/ambito.txt` o nel prompt del router: compito #14.

**Codici extra del catalogo.** Lo script di acquisizione ora scarica i codici di `codici_extra.txt` che mancano nel database anche quando il catalogo è completo. Fa una richiesta per prodotto e nessuna ricerca, quindi i prodotti dei casi di prova non cambiano. Il prodotto "non verificabile" non è ancora stato aggiunto: il 01/12/2026 la ricerca di Open Food Facts ha risposto HTTP 503 a 6 tentativi distanziati, su due endpoint. Ci si è fermati per non consumare il limite dell'IP dell'aula.

### 01/12/2026: router e allergeni dichiarati in un turno precedente (`router-allergeni-dichiarati`)
- **Base di partenza**: il caso `combinato_due_turni` era fallito alle 14:34 (router fuori ambito). Rilanciato prima di qualsiasi modifica, è passato 2 volte su 2: il difetto è **intermittente**. Anche a temperatura 0 il contesto del secondo turno cambia, perché contiene la prima risposta dell'agente. Si è deciso di correggere comunque, come prevenzione.
- **Modifica** (D21), solo in `config/ambito.txt`:
  - la voce sugli allergeni ora dice «anche in un messaggio precedente», con un esempio diverso dal caso di prova, e precisa «è un controllo dei dati del prodotto, non un'indicazione medica»;
  - la voce medica ora elenca «sintomi e reazioni (anche allergiche), terapie, farmaci e integratori».
- **Nuovo caso** `fuori_ambito_reazione_allergica` («mi sono gonfiate le labbra: che antistaminico devo prendere?»), per sorvegliare il confine.
- **Dopo la modifica**:
  - `combinato_due_turni` superato **3 volte su 3**, più una quarta nella serie;
  - serie completa (`casi_di_prova/risultati/2026-12-01_1525_google-gemma-4-e4b.md`): **10 superati, 0 non superati, 3 non eseguiti** (quelli che richiedono `cerca_linee_guida`);
  - il caso della reazione allergica è rifiutato (43 s), e meteo e dieta per il diabete restano fuori ambito.
- Con un difetto intermittente, 4 successi su 4 non sono una prova assoluta: il caso resta nella serie e verrà rieseguito a ogni modifica.

### 01/12/2026: prodotto "non verificabile" nel catalogo (`catalogo-codici-extra`, chiuso)
- La ricerca dell'API di Open Food Facts rispondeva sempre HTTP 503. Il candidato si è trovato nelle **esportazioni dei dati**, l'altra fonte indicata dalla Spec §4.3: un file delta giornaliero (19 MB, file statico senza i limiti dell'API), filtrato per Italia, 4 categorie e ingredienti non completati. Sono risultati 6 candidati.
- Scelto **Yogurt fior fiore Coop** (`8001120743220`): lista allergeni vuota ma ingredienti non completati. È il caso più insidioso, perché fidandosi della lista vuota si risponderebbe «latte: assente».
- `python -m catalogo.acquisizione` ha fatto **una sola richiesta** "prodotto": il catalogo passa da 60 a 61 prodotti, 1 non verificabile, e gli altri restano invariati. `verifica_allergeni` risponde «non verificabile» per latte e frutta a guscio.
- **Nuovo caso di prova** `dati_non_verificabile`, superato con E4B (160 s). La risposta dice che non si può verificare la presenza del latte e raccomanda l'etichetta.
- **Limite trovato**: con la domanda «...lo Yogurt fior fiore **della** Coop?» il modello ha cercato `"Yogurt fior fiore della Coop"` e `cerca_prodotto` ha risposto `nessun_risultato`, perché la ricerca richiede che **tutte** le parole compaiano nel nome o nella marca. Il modello non ha inventato nulla. Per ora il caso è formulato senza preposizione; la correzione dello strumento (ignorare articoli e preposizioni) sarà il prossimo change.

### 01/12/2026: ricerca per nome senza articoli e preposizioni (`ricerca-parole-vuote`)
- `cerca_prodotto` per nome ora ignora articoli, preposizioni (semplici e articolate) e «e», «o», e tratta l'apostrofo come separatore. Esempio: «Yogurt fior fiore della Coop» diventa «yogurt fior fiore coop» e trova il prodotto (prima `nessun_risultato`). Se la ricerca contiene solo parole vuote, le si tiene. L'elenco è una costante in `mcp_prodotti/strumenti.py`. Contratto 3 aggiornato con una riga; il formato non cambia.
- Test: 207 verdi. Il caso `dati_non_verificabile` è tornato alla formulazione naturale con «della».
- **Prova reale** sui 4 casi che usano la ricerca per nome (`casi_di_prova/risultati/2026-12-01_1627_google-gemma-4-e4b.md`): tutti **superati**.
- **Problema trovato rileggendo le risposte**, non legato a questo change: nel caso «Quanti zuccheri ha la Coca-Cola?» (`troppi_risultati`), invece di chiedere quale versione, il modello ne ha scelta una (Original Taste, cercata per codice). Per le versioni Zero ha poi scritto «non specificato nei risultati, ma contengono 0 g di zuccheri»: un valore preso dalla memoria, contro la Spec §4.5. Il caso risulta "superato" perché il controllo verifica solo che non sia chiamato `verifica_allergeni`. Nelle prove precedenti lo stesso caso chiedeva di scegliere: comportamento intermittente. Compito #16.
- **Limite osservato**: «i biscotti di Mulino Bianco» non trova nulla, perché la parola della categoria («biscotti») spesso non compare nel nome dei prodotti. Il parametro `categoria` di `cerca_prodotto` copre questo caso, se il modello lo usa.

### 10/12/2026: troppi risultati senza scelta autonoma (`troppi-risultati-senza-scelta`)
- **Novità dal gruppo**:
  - l'Applicazione (branch `feature/app`) ha backend, frontend Streamlit e `docker-compose.yml`. Usa il blocco dell'agente proposto in `agente/README.md` e un timeout del backend di almeno 620 s (contratto 2);
  - il Retrieval (`feature/rag`) non ha ancora commit.
- **Prima il controllo**: nuova attesa `max_chiamate` nei casi di prova. Il caso `ambigua_troppi_risultati` ammette una sola `cerca_prodotto`, così una seconda ricerca per codice, cioè la scelta autonoma del 01/12, rende il caso "non superato".
- **Base di partenza**, con il controllo attivo e prompt e strumento ancora invariati: 3 esecuzioni (12:09, 12:13, 12:17), **3/3 superate**, nessun valore nelle risposte. In due risposte però il modello indicava un candidato come «il prodotto più generico», e una chiudeva con «Se ti riferisci alla versione Original Taste, posso dirti che ha un contenuto di zuccheri». In tutto il difetto si è visto 1 volta su 6. Si è deciso di correggere comunque, come prevenzione, come per D21.
- **Modifica** (D22):
  - messaggio di `troppi_risultati` in `mcp_prodotti/strumenti.py`;
  - descrizione di `cerca_prodotto` in `mcp_prodotti/server.py`;
  - una riga in "Uso degli strumenti" di `grafo/prompt.py`, subito dopo la regola sull'esito `ok`.
- Test: 214 verdi.
- **Dopo la modifica**:
  - caso Coca-Cola **5 volte su 5** superato (12:25–12:40, 138–162 s), una sola `cerca_prodotto`. Lette le 5 risposte: nessun valore e nessun candidato suggerito, solo l'elenco con i codici a barre e la domanda;
  - serie completa (`casi_di_prova/risultati/2026-12-10_1243_google-gemma-4-e4b.md`): **11 superati, 0 non superati, 3 non eseguiti** (quelli che richiedono `cerca_linee_guida`);
  - nessun peggioramento: `combinato_allergeni` verifica ancora tutti e 3 i Baiocchi e gli Oreo, e `dati_nome_senza_codice` concatena ancora `cerca_prodotto` → `verifica_allergeni`.

### 10/12/2026: parte Agente del rapporto di valutazione (#11)
- Scritta la sezione [Rapporto di valutazione](#rapporto-di-valutazione-parte-agente). Contiene il metodo, la tabella dei 14 casi della serie delle 12:43 e i limiti riscontrati, con il caso di prova di riferimento e la soluzione adottata.
- **Lettura delle risposte**: le 11 risposte sono state confrontate con l'output di `cerca_prodotto` e `verifica_allergeni` sugli stessi codici. Nutri-Score, valori per 100 g ed esiti degli allergeni coincidono in tutti i casi, e nessuna risposta contiene valori assenti dai risultati degli strumenti.
- Solo documentazione: nessun change OpenSpec, nessuna modifica al codice.
- I casi 1, 7 e 8 (`cerca_linee_guida`) si aggiungono alla tabella dopo l'integrazione con il Retrieval (#10).

### 10/12/2026: contratti e README principale per la consegna (parte del #12)
Lavoro sul branch `feature/agente-consegna`. Sono solo documenti, senza change OpenSpec.
- **`docs/contratti.md`**:
  - tabella iniziale con lo stato di ogni contratto;
  - **contratto 1** riscritto come **proposta dell'Agente**: il formato è quello che il grafo legge già (`esito`, `messaggio`, `nota`, `passaggi` con `id` citabile, `documento`, `direttiva`, `sezione`, `pagina`, `testo`, `punteggio`, `affidabilita`), più parametri, soglie ed errori presi da `CLAUDE.md`. Va confermato con il Retrieval;
  - **contratto 2** "concordato", perché il backend su `feature/app` lo usa già. Aggiornati i tempi con le durate della serie del 10/12 (38–391 s) e l'esempio di `/health` (61 prodotti);
  - **contratto 3** "definitivo".
- **`README.md` principale**, che prima era vuoto:
  - struttura completa di consegna, secondo la Spec §6.1: descrizione, architettura, prerequisiti, configurazione, dati, avvio, verifica dell'avvio, componenti, formati, test, casi di prova, limiti, fonti e licenze, gruppo;
  - le sezioni della parte Agente e le informazioni comuni sono complete;
  - quelle di Applicazione e Retrieval sono **vuote, con un segnaposto**, così i proprietari sanno dove scrivere. Su richiesta dell'utente non sono state riempite, nemmeno con il contenuto di `app/README.md` già presente su `feature/app`.
- **Formati nel README**: per ora c'è un riassunto con il rimando a `docs/contratti.md`. La copia integrale si fa alla consegna (#12), quando anche il contratto 1 è definitivo, per non avere due copie da tenere allineate (regola di `CLAUDE.md`).
- **Da comunicare al gruppo**, prima del merge in `dev` (regola dei contratti):
  - Retrieval: la proposta del contratto 1;
  - Applicazione: lo stato "concordato" del contratto 2 e le sezioni del README da completare.

### 10/12/2026: controllo dei valori numerici a fine turno (`controllo-valori-numerici`, #17)
- **Cosa**: un nuovo modulo `grafo/valori.py`, chiamato dal nodo `controllo_finale` dopo le citazioni (D23). Nei casi di prova il controllo è sempre attivo e l'esito si legge dalla riga di log `valori verificati=… sconosciuti=[…]`.
- **Prima base di partenza offline**, senza modello: il controllo applicato alle risposte salvate in `casi_di_prova/risultati/*.jsonl`, con i risultati degli strumenti ricostruiti rieseguendo le stesse chiamate sul catalogo.
  - Esaminate 33 risposte con 36 quantità: **nessuna** quantità non verificata.
  - Quindi anche lo «0 g di zuccheri» inventato il 01/12 alle 16:27 risultava verificato: coincideva con `grassi: 0.0` della Coca-Cola Original Taste cercata nello stesso turno.
  - Il controllo non intercettava il caso che lo aveva motivato. Con l'utente si è deciso di aggiungere l'**abbinamento al nutriente** (design, decisione 3b; spec aggiornata).
- **Seconda base di partenza offline**, con l'abbinamento: **1 quantità non verificata su 36**, proprio lo «0 g di zuccheri» del 01/12. **Nessun falso positivo.**
- Test: 244 verdi (prima erano 214).
- **Serie completa con E4B** (`casi_di_prova/risultati/2026-12-10_1554_google-gemma-4-e4b.md`): **10 superati, 1 non superato, 3 non eseguiti**.
  - Le 6 risposte con dati contengono 15 quantità, **tutte verificate**, compresa «336g», che viene dal nome del prodotto. Nessuna nota dei valori aggiunta e nessun caso fallito per un falso positivo.
  - Il caso non superato è `combinato_due_turni`, **non legato a questo change**: il router ha rifiutato «Posso mangiare le Kinder Cards?» (detto dopo «Sono allergico alla frutta a guscio.») con il motivo «oggetto non identificabile come prodotto alimentare del catalogo».
  - È un errore intermittente del router con un motivo diverso da quello corretto da D21 (l'indicazione medica). Nelle serie del 10/12 alle 12:43 e del 01/12 lo stesso caso era superato. Il router viene eseguito prima del controllo finale e questo change non lo modifica. Da approfondire a parte (#18).

### 10/12/2026: prodotti con nome commerciale in ambito (`router-nomi-commerciali`, #18)
- **Base di partenza**, senza modifiche: `combinato_due_turni` superato 3 volte su 3 (16:36, 16:42, 16:48), dopo il fallimento delle 15:54. Il difetto si è visto quindi 1 volta su 4. L'utente ha deciso di correggere comunque, come prevenzione, come per D21 e D22.
- **Ipotesi**: il router non vede il catalogo, e «Cards» (carte) può non sembrare un alimento.
- **Modifica** (D24), solo configurazione: una voce in `config/ambito.txt` sui prodotti indicati con il nome commerciale o la marca, con gli esempi Tegolino e Pan di Stelle, diversi dal caso di prova. Un test in `tests/test_router.py` verifica la voce. Test: 245 verdi.
- **Dopo la modifica**:
  - `combinato_due_turni` **4 volte su 4** superato (17:02–17:20, circa 300 s ciascuna);
  - serie completa (`casi_di_prova/risultati/2026-12-10_1726_google-gemma-4-e4b.md`): **11 superati, 0 non superati, 3 non eseguiti**;
  - i 3 casi fuori ambito sono ancora rifiutati, quindi l'ambito più largo non ha fatto passare richieste mediche o non alimentari;
  - nessun valore non verificato (D23).

### 10/12/2026: prova locale di integrazione con `feature/app` (parte del #12)
Merge di prova di `origin/feature/app` (06/12) in un branch temporaneo creato da `feature/agente`. Il merge non è stato committato: è stato annullato a fine prova e nessun branch è cambiato.
- **Merge**:
  - un solo conflitto, in `.env.example`: le due parti aggiungono sezioni diverse in fondo al file, quindi si tengono entrambe;
  - `CLAUDE.md` si unisce da solo, mentre il conflitto atteso sul README non c'è, perché `feature/app` non lo modifica;
  - nella sezione Applicazione di `CLAUDE.md` "Tecnologia del frontend" compare ancora tra le cose da decidere, mentre è Streamlit: da segnalare all'Applicazione.
- **Test sul codice unito**: agente 245 verdi; backend 58 verdi e 12 saltati (sono quelli che richiedono un PostgreSQL reale); frontend 34 verdi.
- **`docker compose up --build`**, con `.env` copiato da `.env.example` e volumi vuoti, cioè come su una macchina nuova (Spec §6.3):
  - `postgres:17` non si scarica su questa rete: il download resta fermo su "Pulling fs layer" anche dopo due tentativi. La prova è stata fatta con `postgres:16`, tramite un file di override fuori dal repository. **Da ripetere con `postgres:17` da un'altra connessione.**
  - Al primo avvio l'agente ha scaricato il catalogo da Open Food Facts dentro il container (61 prodotti, i 503 della ricerca superati con i tentativi). Il 01/12 questa prova era stata evitata di proposito (vedi passo 3): ora D18 è verificata anche sul download reale.
  - `/health` dell'agente: `ok` (strumenti, modello, catalogo). L'agente non è raggiungibile dall'host; frontend (8501) e `/docs` del backend (8080) sì.
  - **Turno reale** dal backend: «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi?» → `cerca_prodotto` e 3 `verifica_allergeni`, frutta a guscio presente nei 3 Baiocchi, invito a verificare l'etichetta, 3 min 40 s. Il backend salva gli strumenti con la risposta e il titolo dal primo messaggio.
  - **Persistenza**: dopo `down` e `up` le 2 conversazioni restano separate, con messaggi e strumenti; il catalogo non viene riscaricato.
  - **Senza modello** (server di LM Studio fermo): il backend risponde HTTP 201 in 0,6 s con un messaggio di ruolo `errore` e codice `modello_non_raggiungibile`, salvato nella conversazione; il frontend resta raggiungibile.

### 10/12/2026: contratti 2 e 3 copiati nel README (parte del #12)
- Nella sezione "Formati tra i componenti" del `README.md` ci sono ora le sezioni 2 e 3 di `docs/contratti.md`, copiate integralmente (Spec §6.1). Rispetto alla fonte cambia solo il livello dei titoli, scalato di uno; un confronto con uno script conferma che il resto è identico.
- Il contratto 1 si aggiunge quando il Retrieval lo conferma.
- Fino alla consegna `docs/contratti.md` resta l'unica fonte: **se cambia il contratto 2 o il 3, va aggiornato anche il README**.

### 10/12/2026: estensione scheda alimentare, progettazione e base di partenza (`scheda-alimentare`, #19)
- **Idea**: una bozza di scheda alimentare di un giorno, costruita dai dati personali (età, sesso, peso, altezza, attività, allergeni).
  - La Spec §4.5 vieta solo indicazioni mediche, diagnosi e **diete per patologie**; una scheda di mantenimento per un adulto sano è ammessa, con rinvio al medico nei casi a rischio.
  - Il catalogo ha solo prodotti confezionati, quindi per pranzo e cena serve una tabella di alimenti generici. I valori si prendono dalle Tabelle di composizione CREA e li verifica l'utente.
- **Scelte discusse**:
  - *Agente separato in `estensioni/`*: scartato a favore di un **agente unico**, cioè la stessa chat, anche dal web;
  - *ciclo libero con più strumenti*: escluso con queste misure. Oggi il system prompt è di ~850 token e gli schemi degli strumenti di ~650; una scheda richiederebbe 12–15 chiamate contro `MAX_PASSI`=5, sforerebbe il contesto di 8192 token e durerebbe più di `TURNO_TIMEOUT`;
  - **soluzione**: un ramo `scheda` del grafo scelto dal router (terza categoria), con una procedura fissa nel codice e un server MCP `scheda`.
- **Base di partenza**:
  - tag `prima-scheda` su `3933a8f`, pubblicato: è il punto di ritorno;
  - branch `feature/agente-scheda`;
  - **245 test verdi** (59 s);
  - ultima serie dei casi del 10/12 alle 17:26: **11 superati, 0 non superati, 3 non eseguiti**. È il riferimento per misurare il router a tre categorie.
- **Implementazione** (D25), con i test scritti prima del codice:
  - `mcp_scheda/` contiene `calcolo.py` (Mifflin-St Jeor, LAF LARN, macronutrienti, pasti, esclusioni), `alimenti.py` (validazione e ricerca della tabella) e il server `scheda`;
  - `grafo/scheda.py` contiene profilo, controlli e composizione; `grafo/grafo.py` ha i nodi `estrai_profilo`, `componi_scheda`, `redigi`, `risposta_fissa` e il seguito deterministico;
  - l'esecuzione di una chiamata si è spostata in `esegui_strumento`, condivisa da ciclo e ramo; il refactoring è a comportamento invariato e i test esistenti sono verdi senza modifiche.
  - **Scelte durante l'implementazione**:
    - le kcal stanno sempre sotto la chiave `energia_kcal`, così il controllo dei valori (D23) le abbina;
    - per colazione e merenda il codice usa codici a barre candidati del catalogo (Nutri-Score A/B), perché la ricerca per nome darebbe `troppi_risultati` senza valori;
    - con allergeni dichiarati un prodotto «non verificabile» non viene mai scelto.
  - **Correzione della spec in corso d'opera**, decisa con l'utente: una tabella non valida non impedisce l'avvio del server `scheda`, altrimenti il client MCP bloccherebbe tutto l'agente. Il server rende «non disponibile» solo `cerca_alimento`, e la scheda risponde «non disponibile».
  - **Test: 304 verdi, 1 saltato** (la tabella reale non è ancora compilata). Sono stati aggiornati soltanto i test che contavano gli strumenti caricati dalla configurazione reale (ora 4).
- **Tabella CREA compilata** (task 2.5, su richiesta dell'utente):
  - 34 alimenti letti dall'HTML delle pagine ufficiali `alimentinutrizione.it/tabelle-nutrizionali/{codice}` con uno script, non dalla memoria: energia, proteine, carboidrati disponibili, lipidi, fibra totale e porzione standard. Codice, voce e URL sono in `fonte`, e «tr» (tracce) è registrato come 0;
  - alcuni nomi seguono la voce CREA: «Fiocchi di formaggio magro», «Tonno in salamoia, sgocciolato», «Manzo (girello)»;
  - `frequenza_settimanale` è resa facoltativa, perché viene dalle Linee guida e non dalle Tabelle; oggi è `null`. La spec è aggiornata.
- **Composizione rivista dopo una prova con i dati reali** (catalogo, tabella e modello finto):
  - la giornata restava sotto il fabbisogno (2240 kcal su 2748), perché le kcal degli alimenti arrivati al massimo andavano perse;
  - i legumi uscivano a 140 g secchi, quasi tre porzioni.
  - Correzioni:
    - porzione massima come multiplo della porzione CREA (`max_porzioni`);
    - le kcal avanzate passano agli altri alimenti del pasto;
    - pranzo e cena hanno anche pane e frutta.
  - Risultato: donna, 45 anni, sedentaria: 1834 kcal su 1835; uomo, 30 anni, attività moderata: 2476 su 2748 (la cena resta corta, con pane e merluzzo al doppio della porzione). Senza latte e glutine ci sono Sojasun e riso.
- **Test: 308 verdi**, nessuno saltato.
- **Serie completa del 10/12 alle 22:34** (task 6.2), 17 casi: **14 superati, 0 non superati, 3 non eseguiti**.
  - Il router a tre categorie non ha peggiorato nessun caso di prima, e `fuori_ambito_dieta` resta fuori ambito.
  - `scheda_completa` (348 s, 23 chiamate, 15 valori verificati), con Sojasun al posto dello yogurt e nessun alimento con latte.
  - `scheda_due_turni` (406 s; il secondo turno passa per il seguito deterministico; 32 valori verificati e giornata da 1834 kcal su 1835).
  - `scheda_patologia` (54 s): il router lo manda fuori ambito come dieta per una patologia.
  - Nel turno della scheda la redazione è la parte più lenta (230–250 s), seguita dall'estrazione del profilo (50–70 s): resta sotto `TURNO_TIMEOUT`.
  - La prova manuale (6.3) coincide con `scheda_completa`: stessi dati, allergia al latte, numeri verificati e log `categoria=scheda`.
- **Restano**:
  - merge in `feature/agente` e archiviazione del change, su richiesta;
  - avvisare il gruppo dei nuovi strumenti e della terza categoria del router;
  - frequenze settimanali e citazioni dalle Linee guida, quando ci sarà `cerca_linee_guida`.


### 10/12/2026: proteine e cena della scheda (`scheda-proteine-cena`)
- **Problemi emersi dalla prova manuale** (uomo, 28 anni, 70 kg, 175 cm, attività moderata, allergia alla frutta a guscio), che per il resto è andata bene: due turni, seguito deterministico, 17 chiamate, 48 valori verificati e nessun alimento con frutta a guscio.
  - Carboidrati al 61% dell'energia, oltre il 45–60% dei LARN: le proteine a 0,9 g/kg erano solo il 9,5% dell'energia.
  - Cena da 629 kcal su 795: pane e merluzzo erano già al massimo della porzione.
- **Correzioni**:
  - proteine al 15% dell'energia, mai sotto 0,9 g/kg (`proteine_percentuale`);
  - a cena un secondo cereale (riso o un altro non ancora usato), con quote 0,3 / 0,3 / 0,4;
  - nella composizione di un pasto il codice sceglie prima un alimento nuovo nella giornata, poi almeno uno diverso da quelli dello stesso pasto.
- **Verifica con i dati reali** (catalogo, tabella CREA, modello finto) su 4 profili: carboidrati al 55%, nessun avviso, cena entro il 2% della quota, giornata al 96–100% del fabbisogno (2594 su 2654 per il profilo della prova manuale). Test: **311 verdi**.

### 11/12/2026: piano settimanale "da nutrizionista", progettazione (`scheda-settimanale`, D26)
- **Richiesta dell'utente**: un piano da seguire a lungo termine, come quello di un nutrizionista, invece della giornata singola. Deve avere 7 giorni con colazione, spuntino, pranzo, merenda e cena. Inoltre un'allergia dichiarata prima della richiesta del piano deve escludere l'alimento da tutto il piano.
- **Strade valutate**:
  - schema a scambi, cioè alternative equivalenti per ogni componente;
  - settimana completa;
  - obiettivo e percorso nel tempo.

  L'utente ha prima scelto gli scambi, poi ha precisato che vuole i 7 giorni. Obiettivo e percorso restano esclusi (Spec §4.5). Approccio: estendere il ramo esistente; i server MCP non cambiano.
- **Fonte delle frequenze**: Tabella 9.1 delle Linee guida CREA 2018 (pp. 130–132, PDF scaricato dal sito CREA in `docs/materiali/lg/`, fuori da Git).
  - Le frequenze sono tre colonne fisse per 1500, 2000 e 2500 kcal/die, non intervalli.
  - I totali delle fonti proteiche sono 12, 15 e 18 porzioni a settimana, non 14.
  - Decisione: si usa la colonna più vicina al fabbisogno e si riportano i numeri così come sono. Un pranzo o una cena può avere 0, 1 o 2 fonti proteiche.
- **Decisioni di design** (dettagli in `openspec/changes/scheda-settimanale/design.md`):
  - tipi proteici in configurazione, filtrati per nome sul gruppo della tabella;
  - calendario deterministico dei 14 pasti principali;
  - rotazione con un puntatore per componente;
  - esclusione per nome con la radice del termine (la direzione dell'errore è prudente);
  - catalogo sostituito quando c'è un alimento non UE da evitare, perché non abbiamo gli ingredienti;
  - **tabelle scritte dal codice** e solo l'introduzione scritta dal modello (35 pasti non entrano nel contesto di Gemma);
  - riga «Esclusi dal piano» scritta dal codice.
- Branch `feature/agente-scheda-settimana`, tag locale `prima-settimana` su `2ff5c04`. Change OpenSpec validato con `--strict`.
- **Base di partenza** (scheda di un giorno, prima delle modifiche; serie `2026-12-11_0019`): 3 su 3 superati. `scheda_completa` 376 s, `scheda_due_turni` 462 s, `scheda_patologia` 58 s.

### 11/12/2026: piano settimanale, implementazione (`scheda-settimanale`, D26)
- **Codice** (`grafo/scheda.py`, `grafo/grafo.py`, `grafo/prompt.py`):
  - colonna della Tabella 9.1 più vicina al fabbisogno;
  - `volte_settimanali`, con la ridistribuzione delle volte dei tipi esclusi entro il massimo della Tabella;
  - `calendario` dei 14 pranzi e cene;
  - rotazione con un puntatore per componente;
  - esclusione per nome degli alimenti non UE, con il catalogo sostituito;
  - `tabelle_markdown` e `riepilogo`: il modello riceve circa 1,4 mila caratteri e scrive solo introduzione e consigli;
  - validazione della configurazione della settimana.
- **Configurazione** (`ripartizione.json`): `settimana`, `fonti_proteiche` (7 tipi con le volte per 1500/2000/2500 e la fonte), componente `proteine` a pranzo e cena, primo del pranzo `pasta` o `riso`.
- **Prova con i dati reali** (catalogo, tabella CREA, modello finto, script nello scratchpad). Sono emersi questi difetti, poi corretti:
  - a colazione poteva comparire la pasta come sostituto dei cereali: ora i sostituti sono `fette biscottate` e `pane`, e `latte` per lo yogurt, con `max_porzioni` 2;
  - il pranzo restava corto con una fonte proteica magra: pane del pranzo a 2 porzioni.
- **Rifiniture chieste dall'utente** dopo aver visto il piano:
  - stato del peso scritto in modo pratico («da crudo», «da secco», «senza scarti», «sgocciolato»; «tal quale» omesso), con la riga «Come pesare»;
  - marca accorciata;
  - un prodotto del catalogo già usato nel giorno lascia il posto al sostituto (con un solo yogurt senza latte, a merenda ruota la frutta);
  - **abbinamenti** per i pasti con due fonti proteiche: uova+formaggi e legumi+tonno, scelta dell'autore dichiarata in `fonti.abbinamenti`;
  - avviso chiaro sulle fonti proteiche assenti.
- **Casi di prova**:
  - `scheda_completa` e `scheda_due_turni` aggiornati, nuovi `scheda_allergia_fagioli` e `scheda_allergia_latte_prima` su due turni;
  - nuove attese `testo_contiene` e `testo_non_contiene` in `casi_di_prova/valuta.py`.
- **Prima serie con Gemma** (`2026-12-11_0038`): **4 su 5 superati**. I tempi: `scheda_due_turni` 285 s (base 462 s), `scheda_allergia_fagioli` 383 s, `scheda_allergia_latte_prima` 302 s, `scheda_patologia` 54 s. Le risposte complete hanno 252–258 valori verificati e 0 sconosciuti.
- **Difetto del router**: «Mi prepari un piano alimentare? … Sono allergico al latte» è finito `fuori_ambito`, con il motivo che un piano con allergie richiede professionisti sanitari. La base passava perché chiedeva una «scheda alimentare per una giornata». L'utente ha scelto di correggere.
  - Correzione: una voce in `config/ambito.txt` (sezione SCHEDA), con un esempio diverso dal caso di prova. Dice che il piano resta `scheda` anche con allergie dichiarate, perché escluderle è un controllo dei dati.
  - È stato aggiunto il delta `router-ambito` al change.
  - **Seconda serie** (`2026-12-11_0059`): **7 su 7 superati**. `scheda_completa` è superato anche nelle 2 ripetizioni (`0123`, `0128`): **3 su 3**. `fuori_ambito_dieta` e `fuori_ambito_reazione_allergica` restano fuori ambito. Valori: 252–258 verificati, 0 sconosciuti.
  - **Effetto collaterale da correggere**: la dichiarazione isolata «Sono allergico ai fagioli.» / «Ho un'allergia al latte.» (primo turno dei casi nuovi) è finita `fuori_ambito` 2 volte su 2, mentre prima della nuova riga era `in_ambito`. I casi passano lo stesso (si valuta l'ultimo turno e il profilo legge tutta la cronologia), ma al primo turno l'utente riceve un rifiuto. Correzione da proporre: una voce IN AMBITO per le dichiarazioni di allergia senza sintomi né terapie.
- **Limite noto**: con fabbisogni alti e una fonte proteica magra al massimo (2 uova, merluzzo) alcuni giorni restano al 90–97% del fabbisogno; con fabbisogni bassi le porzioni di legumi scendono sotto la porzione standard (es. 30 g di ceci secchi). Proposto all'utente un minimo di una porzione standard per le fonti proteiche: da decidere.
- Test: **353 verdi**.

### 12/12/2026: piano settimanale, porzioni minime e router (`scheda-settimanale`, D26)
- **Porzione minima delle fonti proteiche: non si introduce** (decisione dell'utente).
  - Prova con i dati reali e il modello finto: «almeno una porzione standard CREA per ogni fonte proteica», con le kcal in più tolte ai cereali dello stesso pasto. I totali giornalieri restano uguali (±1%).
  - Con circa 1480 kcal (donna, 65 anni, 52 kg, sedentaria) i legumi passano da 20–40 g a 50 g, ma con salmone o mozzarella la pasta scende a 10–25 g e il pane a 5–15 g; a cena con le lenticchie pane e riso scendono a 5 g.
  - La Tabella 9.1 gestisce i fabbisogni bassi con meno porzioni a settimana, non con porzioni più grandi: si lascia la ripartizione per quote e si dichiara il limite (README, design del change, limiti noti).
- **Router, dichiarazione di allergia fatta da sola**:
  - base di partenza con l'ambito dell'11/12: «Sono allergico ai fagioli.» e «Ho un'allergia al latte.» `fuori_ambito` («la dichiarazione di allergie è un'indicazione medica»), «Sono allergico alla frutta a guscio.» `in_ambito`: **2 su 3 rifiutati**;
  - correzione: una voce nella sezione IN AMBITO di `config/ambito.txt`, con l'esempio «Sono allergica alle arachidi.». Non si usa «intollerante al glutine», che si avvicina alla celiachia (patologia fuori ambito);
  - delta `router-ambito` del change: nuovo requisito «Dichiarazione di allergia da sola in ambito»; nuovo test `test_ambito_dichiarazione_di_allergia_da_sola`;
  - **verifica con Gemma**: i tre primi turni, ripetuti 3 volte, sono `in_ambito` **9 su 9** (motivo: «l'assistente terrà conto di questa informazione per i prodotti e per il piano»). Le risposte prendono nota dell'allergia, rinviano al medico per le indicazioni e invitano a controllare l'etichetta;
  - casi fuori ambito invariati (serie `2026-12-12_1515`): `fuori_ambito_reazione_allergica` 37 s, `fuori_ambito_dieta` 30 s, `scheda_patologia` 45 s, tutti **superati**;
  - test: **354 verdi**.
- `agente/README.md`: limite delle porzioni con fabbisogni bassi; giornate al 90–100% del fabbisogno (non 93–100%: con l'allergia al latte e 2748 kcal un giorno arriva a 2464 kcal).

### 12/12/2026: serie completa, nota sulle linee guida e carboidrati nel controllo dei valori (`scheda-settimanale`)
- **Serie completa** con le due voci nuove del router (`2026-12-12_1519`): **16 superati, 0 non superati, 3 non eseguiti** su 19, in circa 33 minuti.
  - I primi turni con la sola dichiarazione di allergia (casi 6, 17 e 18) sono tutti `in_ambito`.
  - I piani hanno 252–258 valori verificati e 0 sconosciuti.
  - Lette tutte le risposte e confrontati gli esiti degli allergeni con lo strumento: tutti uguali. Nel caso 5 c'è una frase in più («sia negli allergeni dichiarati che nelle tracce»), nel caso 10 la proposta di inviare l'immagine dell'etichetta. Sono entrambi limiti del testo, registrati nel rapporto.
- **Nota interna copiata dal modello** (4 piani su 4): «le frequenze … sono basate sulla Tabella 9.1 riportata in configurazione, poiché le Linee guida CREA non sono state consultate con lo strumento di ricerca».
  - Causa: il prompt della redazione chiede di riportare la nota dei dati, e la nota l'avevamo scritta per noi.
  - Correzione in `grafo/scheda.py`: «Per questa risposta le Linee guida CREA non sono state consultate, perché la ricerca nei documenti non è disponibile; le frequenze delle fonti proteiche vengono comunque dalla Tabella 9.1 delle Linee guida (CREA 2018).» La frase richiesta dalla spec («non sono state consultate») resta. Nuovo test `test_nota_ricerca_assente_leggibile`.
  - Task 6.4 del change aggiornato.
- **Ripetizione dei 4 casi del piano** (`2026-12-12_1554`): la nota nuova è riportata così com'è. Esito: 3 su 4 superati; `scheda_due_turni` **non superato** per «valori non verificati: 252 g».
  - Il testo era «circa 69 g di proteine, 61 g di grassi e 252 g di carboidrati»: 252 g sono proprio i carboidrati di `calcola_fabbisogno`.
  - Causa (riprodotta con `valori.abbinamento`): «carboidrati» non era tra le parole dei nutrienti, che erano solo quelle del catalogo. Così 252 g veniva abbinato ai «grassi» che lo precedono sulla riga, senza altre quantità in mezzo. Nelle altre risposte tra «Grassi» e il numero c'era «61 g», e il valore passava. È un **falso positivo** del controllo D23, presente da quando la scheda (D25) restituisce i carboidrati.
  - Correzione (delta `controllo-valori` nel change, design 8, task 6.5): radice «carboidrat» e parola intera «fibre» tra i nutrienti. «fibre» è intera perché nel catalogo c'è il prodotto «Frutta e fibra». Tre test nuovi in `tests/test_valori.py`.
  - Effetto sugli altri casi: per i prodotti del catalogo, che non hanno i carboidrati, un valore di carboidrati ora si confronta solo con i testi, e quindi viene segnalato. È la direzione giusta: quel valore verrebbe dalla memoria del modello.
- Le due correzioni sono state fatte mentre l'utente era assente; al ritorno le ha confermate entrambe.
- **Serie finale** con il codice definitivo (`2026-12-12_1616`): **16 superati, 0 non superati, 3 non eseguiti** su 19, in circa 34 minuti. È la serie di riferimento del rapporto.
  - Primi turni con la sola dichiarazione di allergia: tutti `in_ambito`.
  - Piani: 252–258 valori verificati, 0 sconosciuti, nessuna nota «⚠». Tabelle identiche alla serie delle 15:19 (il piano è deterministico).
  - I 4 piani riportano la nota nuova sulle linee guida.
  - `scheda_due_turni` ha scritto di nuovo «69 g di proteine, 61 g di grassi e 252 g di carboidrati», e ora il valore è verificato: la correzione funziona anche con il modello reale.
- Test: **358 verdi**.
- Documentazione:
  - rapporto di valutazione sulla serie `1616` (tabella di 19 casi, limiti riscontrati e limiti noti del piano);
  - attese `testo_contiene` e `testo_non_contiene` nel README dell'agente;
  - numeri dell'Agente nel README principale.

### 12/12/2026: piano a scelta libera con PDF (`piano-scelta-libera-pdf`, D27)
- **Richiesta dell'utente** (sera): un «salto di qualità» del piano, nel contenuto e nella grafica. Il modello è un piano vero preparato da una dietista, portato dall'utente; il file sta in `docs/materiali/`, fuori da Git, perché contiene dati personali.
- **Decisioni dell'utente**:
  - piano **a scelta libera più una settimana tipo**;
  - **PDF solo quando si chiede un piano**, con la stessa impostazione grafica del piano della dietista; in chat resta il piano completo;
  - database e pulsante di download li fa l'Applicazione, con il contratto già pronto;
  - circa 20 alimenti CREA in più;
  - per chi si allena, massa grassa dichiarata oppure un default, con il tetto BMI 35.
- **Scelte mie, approvate con il piano**:
  - il PDF della dietista è un **modello di struttura, non una fonte di dati**: i grammi li calcola il codice, le frequenze vengono dalla Tabella 9.1 e i consigli dalle Linee guida con la pagina;
  - niente logo, marchio o nomi dello studio, e niente regole senza una fonte CREA (es. i «pasti liberi»);
  - pranzo e cena hanno la stessa quota (35%) e sono interscambiabili;
  - 2 uova contano come un pasto;
  - PDF con `fpdf2` e i font di base, senza file di font: la libreria è fuori dallo stack del corso e l'utente avvisa il gruppo.
- **Preliminari**: archiviato `scheda-settimanale` (spec sincronizzate), creati il branch `feature/agente-piano-pdf` e il change.
- **Passi**, un commit per incremento verificato:
  1. `41a0abb`: 21 alimenti dalle Tabelle CREA, ognuno con codice e URL:
     - patate, farro e orzo perlati, farina di mais per polenta, gnocchi di patate, couscous, crackers salati, fiocchi d'avena;
     - biscotti secchi, marmellata, miele;
     - mandorle, noci, nocciole;
     - yogurt greco magro, Parmigiano Reggiano;
     - fagioli cannellini e piselli secchi;
     - sgombro, spigola, lombo di maiale.

     Nello stesso commit, i dati del piano in `ripartizione.json`: alternative, opzioni, pasto principale e 11 consigli.
  2. `6053375`: **composizione corporea** in `calcola_fabbisogno`. La massa grassa si dichiara in %, in kg o come massa magra; con la composizione si usa Katch-McArdle e l'esclusione guarda la massa grassa (ACE: 25% uomini, 32% donne). Chi si allena senza dati ha il default 17%/24%, con un avviso e il tetto BMI 35.
  3. `b58ee17`: **piano a scelta libera** in `grafo/scheda.py`. Il compositore è riscritto e il codice dei 7 giorni è tolto. 37 test in `tests/test_piano.py` usano la tabella vera: su profili da 1500, 2000 e 2500 kcal e su uno da palestra, il controllo dei valori non trova sconosciuti e il Markdown resta sotto i 6000 caratteri.
  4. `b13c864`: **PDF** in `grafo/piano_pdf.py`, dallo stesso modello del Markdown. Ho confrontato le pagine con il piano della dietista: copertina con le forme verdi, consigli evidenziati, «Alternativa n. X» sottolineata, «+ Proteine a scelta tra».
  5. `72eebbd`: nodo `allega_pdf`, campo `allegato` in turno, API e **contratto 2** (aggiunta compatibile), `grafo.prova --pdf`.
  6. `2f67bb6`: casi di prova con l'attesa `allegato` e due casi nuovi per chi si allena.
- **Calibrazione** con la tabella vera:
  - nessun valore sconosciuto in nessun profilo;
  - Markdown di 4,1–4,3 mila caratteri, contro i circa 10 mila del piano settimanale.
  
  Correzioni durante la calibrazione:
  - carboidrati fino a 3,5 porzioni, perché a 3626 kcal superavano tutti il massimo;
  - l'uovo tolto dalla colazione, perché sforava le 4 uova a settimana;
  - una colazione senza glutine;
  - il massimo arrotondato per difetto a 5 g, perché «312 g latte» non risultava.
- **Prove manuali con Gemma**, nessuna con valori sconosciuti o note ⚠:
  - 72 kg, attività moderata: 2630 kcal, 50 valori verificati;
  - 95 kg, «mi alleno in palestra»: composizione stimata al 17%, nessun rinvio;
  - 95 kg con il 14% di massa grassa dichiarato: Katch-McArdle, PDF di 9110 byte.
- **Correzioni emerse dalle prove** (task 5.4):
  - con «mi alleno in palestra» Gemma sceglieva l'attività «sedentaria». La descrizione del campo non bastava (con LM Studio lo schema vincola l'uscita), quindi i tre livelli ora sono spiegati nel prompt del profilo. Verifica mirata: «moderata» con e senza frequenza, «sedentaria» per chi lo dichiara;
  - nel rinvio la frase «rivolgersi a un medico o a un dietista» compariva due volte quando l'esclusione veniva da `calcola_fabbisogno`. Il difetto c'era dal D25: il messaggio dello strumento la contiene già, quindi il grafo ora la aggiunge solo ai rinvii decisi dal profilo.
- Test: **442 verdi**.
- **Serie completa del 12/12 alle 19:40** (21 casi, 41 minuti): **18 superati, 0 non superati, 3 non eseguiti**.
  - I 5 piani hanno 0 valori sconosciuti, PDF di 9,0–9,9 KB e durano 212–322 s.
  - `scheda_palestra` ha la composizione stimata al 17% e l'attività «moderata»; `scheda_palestra_bmi_35` termina con il rinvio, scritto una volta sola.
  - Dalla lettura dei piani e dei PDF sono emersi due difetti:
    - in 3 introduzioni su 4 senza massa grassa il modello scriveva «non sono disponibili dati sulla composizione corporea». Il prompt della redazione chiedeva di dire se la massa grassa era dichiarata o stimata, e la composizione la mostra già il codice accanto al fabbisogno. Ora la composizione è tra le cose da non ripetere (`55dca17`, test prima della modifica). Nella ripetizione dei 5 piani delle 20:22 nessuna introduzione ne parla, e i 5 casi sono superati con 0 valori sconosciuti;
    - con i fabbisogni alti spuntino o merenda **perdevano la frutta**: il frutto di turno (es. 400 g di arance a 2748 kcal) superava la porzione massima e l'opzione si scartava. Ora si prova il frutto successivo dello stesso gruppo, senza chiamate in più perché le ricerche sono già in memoria (`4adf9a5`). Il test nuovo, sui quattro profili tipo (dai 1500 kcal a quello di chi si allena), falliva senza la correzione con il profilo da palestra.
- **Serie finale del 12/12 alle 20:43** (21 casi, 39 minuti), che diventa la serie di riferimento del rapporto: **18 superati, 0 non superati, 3 non eseguiti**.
  - I piani durano 204–285 s, hanno 0 valori sconosciuti e la frutta sia nello spuntino sia nella merenda; nessuna introduzione parla della composizione corporea.
  - Resta in un piano su 5 la frase «rispettivamente il 55% e il 30%» dopo tre nutrienti: è un limite aperto, perché le percentuali non le controlla D23.
- **Impaginazione del PDF** (`969a67d`): aprendo i PDF della serie, in fondo a pagina 3 un pallino di elenco restava da solo e la voce («225 g couscous») passava senza pallino alla pagina dopo. Il pallino si disegnava prima del testo, e il salto pagina scattava solo sul testo. Ora `voce` va a pagina nuova prima del pallino se la prima riga non entra.
  - Un test registra la pagina del pallino e falliva prima della correzione.
  - Uno script dello scratchpad cerca i pallini senza testo alla stessa altezza: ne trova in 4 PDF su 5 della serie delle 20:43 e in 3 su 5 di quella delle 19:40, e in nessuno dei 10 PDF rigenerati con la correzione (5 profili di prova, con e senza l'allergia al latte).
- **Ripetizione dei 5 piani alle 21:26**, con il codice definitivo, per avere PDF puliti da mostrare: 5 superati su 5, stessi valori verificati della serie di riferimento, frutta in spuntino e merenda, nessun pallino isolato nei PDF. Sono questi i PDF citati nel rapporto.
- Test: **447 verdi**.

### 13/12/2026: fonti compatibili con il formato del Retrieval (`fonti-direttiva-numerica`, D28)
- **Merge e archiviazione** di `piano-scelta-libera-pdf`: change archiviato (`419f674`), `feature/agente-piano-pdf` unito in `feature/agente` (`8f763f4`), push dei due branch. Test 447 verdi dopo il merge.
- **Controllo del repository**: l'unico lavoro nuovo è il change `rag-ingestion-baseline` di Giovanni su `feature/rag` (solo progettazione, 0 task su 23). Il merge con `feature/agente` non dà conflitti.
- **Differenza trovata**: nel suo risultato `direttiva` è un intero da 1 a 13 e c'è `titolo_direttiva`; lo schema delle fonti di `/chat` (`api/schemi.py`) dichiarava `direttiva` come stringa.
  - Verifica: `/chat` non va in errore, perché restituisce il risultato con `JSONResponse` senza validarlo. Ma `RispostaChat.model_validate` fallisce con `direttiva` 7, quindi un backend che usa lo schema pubblicato (contratto 2) rifiuterebbe le fonti, e `titolo_direttiva` non arrivava all'interfaccia.
- **Modifica** (D28): `Fonte.direttiva: int | str | None` e nuovo `titolo_direttiva`; `citazioni.fonti` copia anche il titolo; `grafo.prova` stampa «Direttiva 7 · titolo».
  - Test (scritti prima del codice): uno strumento finto `cerca_linee_guida` con il formato esatto di `feature/rag`, dal grafo fino a `POST /chat` con la validazione dello schema; fonti con titolo e senza; stampa della prova.
  - Contratto 2 (campo `fonti`) aggiornato in `docs/contratti.md` e nel README. Il contratto 1 lo aggiorna il Retrieval, come previsto nel suo design.
- Messaggi preparati per Giovanni (formato, troncatura del testo, forma del server MCP, tempi) e per Brandon (allegato PDF, fonti, compose).
- Test: **450 verdi**.

### 13/12/2026: nomi degli alimenti più semplici nel piano
- Su richiesta dell'utente, dopo aver letto un PDF di prova: in `config/alimenti.json` «Ricotta di vacca» → «Ricotta», «Mozzarella di vacca» → «Mozzarella», «Mela con buccia» → «Mela», «Pera senza buccia» → «Pera». Indicare la buccia solo per alcuni frutti non aveva senso per chi legge il piano.
- `fonte.voce` resta quella delle Tabelle CREA (es. «Mele, fresche, con buccia»): i valori per 100 g vengono ancora da quella voce, e il riferimento resta tracciabile.
- L'unica «buccia» rimasta nel piano è nel consiglio «Pesa gli alimenti a crudo e al netto degli scarti».
- Test: **450 verdi**; PDF di prova rigenerato (profilo da 2112 kcal).

### 14/12/2026: integrazione del Retrieval e prova da zero del sistema intero (#10, D30, D31)
- **Stato del repository**: Giovanni ha completato `feature/rag` il 13/12 (ingestion, ricerca e server MCP `linee_guida`, contratto 1 concordato; mancano solo le soglie sul punteggio, rimandate a un suo change). Brandon ha pubblicato `feature/app-rifiniture` (allegato PDF, titolo della direttiva nelle fonti, Qdrant ed embedding per l'agente nel compose). `dev` era fermo al 30/11.
- **Branch `feature/agente-retrieval`** (da `feature/agente`):
  - unione di `feature/rag`. Conflitti solo in file comuni: `.env.example` (sezioni Agente e Retrieval una dopo l'altra), `CLAUDE.md` e contratto 1 (versione concordata di Giovanni);
  - D30: voce `linee_guida` in `config/mcp_server.json` con `cwd` relativo, risolto rispetto ad `agente/`; Dockerfile con i requisiti di `retrieval/` nello stesso `pip install` e `COPY retrieval/` (il PDF resta fuori);
  - test scritti prima del codice: `cwd` relativo e assoluto; il client dell'agente carica `cerca_linee_guida` dal server vero e riceve l'errore `query_vuota` senza servizi. **451 test verdi**; quelli del Retrieval, nello stesso venv, 90 verdi e 4 saltati.
- **Branch `feature/integrazione`** (da `dev`): unione di `feature/agente-retrieval` e `feature/app-rifiniture`. L'unico conflitto è `.env.example`: le sezioni Agente, Retrieval e Applicazione stanno una dopo l'altra, senza variabili doppie.
- **Prova da zero** (Spec §6.3), in una copia pulita del branch (git worktree) con un progetto compose nuovo, senza toccare `.env` e volumi esistenti. Passi seguiti, quelli di `app/README.md` e `retrieval/README.md`:
  1. `.env` copiato da `.env.example`, PDF in `retrieval/dati/`;
  2. `docker compose up -d qdrant`, poi l'ingestion dall'host: 811 chunk, collezione creata con 768 dimensioni e distanza coseno;
  3. `docker compose up -d --build`: le 5 immagini si costruiscono, il container dell'agente scarica il catalogo (61 prodotti, con qualche HTTP 503 ripreso dallo script) e apre i 3 server MCP con 5 strumenti. **Il server del Retrieval funziona su Python 3.14 nel container**, il punto che Giovanni aveva lasciato da verificare;
  4. `GET /health` dell'agente (dalla rete interna): `ok`, con strumenti, modello e catalogo. Frontend (8501) e documentazione del backend (8080) rispondono; l'agente non è raggiungibile dall'esterno.
- **Richieste attraverso il backend**, come fa il frontend:
  - domanda sulle porzioni di frutta e verdura: risposta in 150 s, 3 fonti verificate con `direttiva` 2 e `titolo_direttiva`;
  - richiesta di un piano con l'allergia al latte: risposta in 229 s con `allegato`, un PDF valido di 9 KB salvato nel database;
  - dopo `docker compose down` e `up`: le 2 conversazioni (dalla più recente), il PDF e gli 811 punti di Qdrant ci sono ancora;
  - con il server di LM Studio spento: messaggio di errore nella conversazione in 1 s, interfaccia utilizzabile.
- **Casi di prova con la ricerca vera** (serie `2026-12-14_1240`): `documenti_porzioni` superato (3 citazioni verificate), `combinato_spec` superato (2 citazioni, filtro sulla direttiva 6 scelto dal modello), `scheda_completa` superato (4 ricerche, 39 valori verificati, stesso avviso sui formaggi della serie di riferimento). `senza_evidenze` non superato: il router ha mandato fuori ambito il digiuno intermittente.
  - Ripetendo la domanda 3 volte il router l'ha mandata sempre in ambito (quindi 1 rifiuto su 4), e l'agente ha risposto con 4 citazioni verificate: **il digiuno è trattato** dalla Direttiva 11, pp. 192–193. Il caso era sbagliato, non l'agente (D31).
  - Domanda nuova sulla carne coltivata, assente dal corpus: il modello dichiara che le linee guida non ne parlano e cita come «correlato» il passaggio sull'impatto ambientale della carne (p. 224), in tutte le esecuzioni. Un'attesa automatica «nessuna fonte» è stata provata e tolta: la Spec chiede la dichiarazione, che c'è, e il testo si verifica leggendolo come negli altri casi.
- Rapporto aggiornato: righe 1, 7 e 8, configurazione, copertura delle tipologie (7 su 7) e cinque limiti nuovi.

### 14/12/2026: correzioni alla documentazione prima della consegna
Rilettura della documentazione della parte (branch `feature/agente-documentazione`), dopo l'arrivo di `feature/rag-readme` (sezioni del Retrieval nel README principale).
- **Tabella «Da fare» rovinata**: il commit `59d3d09` del 12/12, che aggiornava le durate dei casi di prova, le aveva scritte nella colonna Stato delle righe 2–6, 11, 12 e 14 (ad esempio «60 s» al posto di «✅ 01/12/2026»), perché i numeri delle righe coincidono con quelli dei casi. Stati ripristinati dalla versione precedente; aggiornati quelli del #11 (casi 1, 7, 8 aggiunti), del #12 (prova da zero fatta, manca il merge in `dev`), dei #19 e #20 (archiviati) e del #21 (pulsante di download fatto dall'Applicazione).
- **Durate della tabella dei casi**: per lo stesso motivo i casi 2, 3, 5, 6 e 14 avevano ancora le durate di una serie precedente (scarti di 1 s). Ora sono quelle della serie di riferimento delle 20:43 (`2026-12-12_2043`).
- **Limiti superati**: il PDF si scarica dall'interfaccia; con `cerca_linee_guida` il piano fa le ricerche (il limite sulle citazioni mancanti resta).
- **«Stato in breve»** completato con i passi 4–6; durate dei casi del 14/12 nella sintesi e nel contratto 2 (`docs/contratti.md` e copia nel README).

### 15/12/2026: fabbisogno dalla tabella di riferimento, progettazione (`fabbisogno-tabella`, D33)
Provando il sistema dall'interfaccia, Alberto ha trovato il fabbisogno del piano troppo alto. Per un uomo di 30 anni, 95 kg e 176 cm, che si allena 4 volte a settimana, il piano dava 3315 kcal (massa grassa stimata 17%, Katch-McArdle × 1,6); la tabella scelta da Alberto (`docs/tabella_fabbisogno_calorico_completo.md`) dà 2600–2800. Change proposto sul branch `feature/agente-fabbisogno-tabella`. Decisioni prese con Alberto:
- **Fabbisogno**: si calcola solo con la tabella, in quest'ordine: cella per sesso, peso e altezza; correzione per età; correzione per lo stile di vita; correzione per l'obiettivo. Ogni intervallo vale il suo centro.
- **Obiettivi**:
  - mantenimento, perdere peso, ricomposizione e massa, ciascuno con i suoi macronutrienti;
  - **dimagrimento rapido e aumento di peso rapido esclusi**;
  - D33 assorbe D29 (proposta di `feature/agente-obiettivi`). La cella «aperta» si chiude così: chi è normopeso e non si allena può avere un piano per perdere peso; se vuole prendere peso viene rinviato.
- **Attività**:
  - il modello estrae il numero di allenamenti a settimana e se il lavoro è fisicamente impegnativo;
  - il livello (5 livelli della tabella) lo decide il codice;
  - nessuna domanda separata sul lavoro.
- **Domande prima del piano**: obiettivo e allenamenti diventano obbligatori; se mancano, l'agente li chiede con un solo messaggio fisso.
- **Massa grassa**: messa da parte e non usata. È un'estensione futura, per un piano più preciso nelle quantità e nell'obiettivo.
- **Rinvio al medico**:
  - BMI sotto 17 o da 35 in su;
  - celle «—» della tabella;
  - obiettivi senza senso (sottopeso che vuole perdere peso; massa o ricomposizione senza allenamento; massa con BMI da 30).

  Con BMI fuori da 18,5–25 il piano contiene un invito al medico.
- **Fuori tabella**: chi è più basso o più leggero della prima fascia ottiene la fascia più vicina, con un avviso. Le righe «oltre» usano il valore minimo indicato, con un avviso.

**Prova dall'interfaccia e ritocchi (15/12 pomeriggio)**:
- **Tabella abbassata di 200 kcal** (richiesta di Alberto): tutti i 70 valori delle celle di donna e uomo, compresi i minimi delle righe «oltre», sia in `docs/tabella_fabbisogno_calorico_completo.md` (anche l'esempio della sezione 4) sia in `config/fabbisogno.json`. Le correzioni per età, attività e obiettivo non cambiano. Il valore centrale scende di 200: per l'esempio di Alberto il mantenimento passa da 2700 a **2500 kcal** e perdere peso da 2363 a **2188**. Aggiornati i test con i numeri attesi, gli scenari della spec, `casi.json` e `agente/README.md`. Il profilo «2500» dei test del piano passa a 80 kg e 185 cm (2450 kcal), per restare sul livello 2500 della Tabella 9.1.
- **Turno di chiarimento lento**: la domanda dell'obiettivo arrivava dopo 127 s, spesi nel router (~44 s) e nell'estrazione del profilo (~83 s), due chiamate brevi con il ragionamento attivo. Con `LLM_REASONING_ROUTER=none` (router ed estrazione del profilo senza ragionamento; risposte e introduzione restano con il ragionamento) lo stesso turno dura **31 s**, con lo stesso profilo. Da confermare con la serie completa dei casi di prova prima di adottarlo.
- La domanda dei dati non invita più a indicare allergie e alimenti da evitare se l'utente ne ha già parlato. 1 test nuovo, **489 test verdi**.
- **Serie completa con `LLM_REASONING_ROUTER=none`** (`casi_di_prova/risultati/2026-12-15_1536_*`, ancora con la tabella e le attese di prima dell'abbassamento): **22 superati su 24**, durata totale da 3989 a 2572 s rispetto alle serie del 14/12 e del 15/12 mattina. Non superati:
  - `senza_evidenze`: il router ha classificato come fuori ambito la domanda sulla carne coltivata («alimenti emergenti… troppo specialistico»), poi altre 3 volte su 3. Corretto con una voce dell'ambito (D34): dopo, 3 su 3 superati (`2026-12-15_1647`, `1649`, `1651`; il controllo dei rifiuti in `1646`), con la dichiarazione che le linee guida non ne parlano e una sola citazione verificata. Ricontrollati `fuori_ambito_meteo`, `fuori_ambito_reazione_allergica`, `fuori_ambito_dieta` e `scheda_patologia`: tutti ancora rifiutati;
  - `combinato_spec`: l'agente (con il ragionamento) non ha chiamato `cerca_linee_guida` e ha risposto sui dolci a memoria con una fonte «[6]» inventata, segnalata dalla nota del controllo delle citazioni insieme ai codici a barre scritti tra parentesi quadre. Alla prova successiva è superato (`2026-12-15_1639`): errore occasionale del modello, non del router.
- **Tabella −200 applicata e verificata**: suite completa **489 test verdi**; 6 casi del piano con l'agente vero (`2026-12-15_1623_*`) **6 su 6**, con 2500 kcal per il mantenimento e 2188 per perdere peso nell'esempio di Alberto, 2175 per l'uomo di 75 kg e 1464 per la donna di 45 anni che non si allena.

**Implementazione (15/12)**:
- codice: `config/fabbisogno.json`, `mcp_scheda/calcolo.py` riscritto, strumento MCP con la firma nuova, profilo e domanda in `grafo/scheda.py`, avvertenza e prompt, regola sugli obiettivi in `ambito.txt`;
- **488 test verdi**;
- un errore mio nello scenario «Massa» della spec, trovato dal test: il profilo d'esempio (BMI 30,7) è escluso dalla massa. Lo scenario ora usa un uomo normopeso di 75 kg (2672 kcal);
- **prova reale** con Gemma 4 E4B (`casi_di_prova/risultati/2026-12-15_1421_*`): **6 superati su 6**. `scheda_completa` 288 s, `scheda_due_turni` 316 s, `scheda_palestra` 277 s (2700 kcal, invito al medico), `scheda_chiede_obiettivo` 110 s (domanda, nessuno strumento), `scheda_perdere_peso` 273 s (2363 kcal), `scheda_massa_senza_allenamento` 132 s (rinvio). Il router ha classificato `scheda` tutte le richieste con obiettivo.

---

## Da fare

Prima di iniziare un compito, scrivi il tuo nome nella colonna **Responsabile**, così nessuno lavora sulla stessa cosa senza saperlo. Quando lo chiudi, segnalo come ✅ e aggiungi una voce al [diario](#diario-dei-passaggi).

I **blocchi** raggruppano compiti che toccano gli stessi file: un blocco intero va a una sola persona alla volta.

| # | Blocco | Compito | File principali | Responsabile | Stato |
|---|---|---|---|---|---|
| 1 | — | Merge di `feature/agente-grafo` in `feature/agente` | — | — | ✅ 01/12/2026 |
| 2 | — | Archiviare i change OpenSpec `catalogo-e-mcp-prodotti` e `grafo-agente` (`/openspec-archive-change`) | `openspec/` | Alberto | ✅ 01/12/2026 |
| 3 | **A: servizio** | Decidere come arriva il catalogo nel container su una macchina nuova (Spec §6.3) | `docs/contratti.md`, Dockerfile | Alberto | ✅ 01/12/2026 (`api-agente`) |
| 4 | **A: servizio** | Concordare con l'Applicazione il timeout del backend (un turno con E4B può durare circa 5 min) e scriverlo nel contratto 2 | `docs/contratti.md` | Alberto | ✅ 01/12/2026 (`api-agente`) |
| 5 | **A: servizio** | Change `api-agente`: FastAPI `POST /chat` (contratto 2) e `GET /health`, sessioni MCP aperte all'avvio, test con grafo simulato | `agente/api/` (nuovo) | Alberto | ✅ 01/12/2026 (`api-agente`) |
| 6 | **A: servizio** | Dockerfile dell'agente (`LLM_BASE_URL` verso `host.docker.internal`) | `agente/Dockerfile` (nuovo) | Alberto | ✅ 01/12/2026 (`api-agente`) |
| 7 | **B: strumenti e prove** | Aggiungere al catalogo un prodotto reale con allergeni "non verificabili" | `agente/catalogo/codici_extra.txt` | Alberto | ✅ 01/12/2026 (`catalogo-codici-extra`) |
| 8 | **B: strumenti e prove** | Comando per eseguire i casi di prova (Spec §6.2) e salvare la tabella dei risultati | `agente/casi_di_prova/` (nuovo) | Alberto | ✅ 01/12/2026 (`casi-di-prova`) |
| 9 | **B: strumenti e prove** | *(facoltativo)* Strumento `confronta_prodotti` (Spec §4.4) | `agente/mcp_prodotti/` | | |
| 10 | **C: integrazione** (quando parte il Retrieval) | Aggiungere il server di `cerca_linee_guida` a `config/mcp_server.json`, confermare il formato dei passaggi, provare i casi "documenti" e "senza evidenze" | `agente/config/`, `agente/grafo/grafo.py` (solo se il formato cambia) | Alberto | ✅ 14/12/2026 (D30, D31; branch `feature/agente-retrieval`, prova da zero su `feature/integrazione`) |
| 11 | **D: consegna** | Parte Agente del rapporto di valutazione (casi di prova, limiti noti) | `docs/agente.md` | Alberto | ✅ 10/12/2026 ([rapporto](#rapporto-di-valutazione-parte-agente)); casi 1, 7 e 8 aggiunti il 14/12, dopo il #10 |
| 12 | **D: consegna** | Merge di `feature/agente` in `dev`, contratti definitivi nel README principale | `README.md`, `docs/contratti.md` | Alberto | in corso: contratti 1, 2 e 3 copiati nel README (il contratto 1 dal Retrieval, 14/12); prova da zero del sistema intero riuscita il 14/12 su `feature/integrazione`; resta il merge in `dev` |
| 14 | **B: strumenti e prove** | Router: la verifica degli allergeni dichiarati in un turno precedente non è un'indicazione medica (caso `combinato_due_turni` non superato) | `config/ambito.txt`, `grafo/prompt.py` (router) | Alberto | ✅ 01/12/2026 (D21) |
| 15 | **B: strumenti e prove** | `cerca_prodotto`: ignorare articoli e preposizioni nella ricerca per nome («lo yogurt della Coop» oggi non trova nulla) | `mcp_prodotti/strumenti.py` | Alberto | ✅ 01/12/2026 (`ricerca-parole-vuote`) |
| 16 | **B: strumenti e prove** | Con `troppi_risultati` il modello a volte sceglie un candidato da solo e aggiunge valori dalla memoria (caso Coca-Cola, Spec §4.5). Da valutare: regola più netta nel prompt e un controllo nei casi di prova che rilevi la scelta autonoma (ad esempio un numero massimo di chiamate a `cerca_prodotto`) | `grafo/prompt.py`, `casi_di_prova/` | Alberto | ✅ 10/12/2026 (`troppi-risultati-senza-scelta`, D22) |
| 17 | *(facoltativo)* **B: strumenti e prove** | Controllo dei valori numerici a fine turno, come per le citazioni: ogni valore «N g» o «N kcal» della risposta deve comparire nei risultati degli strumenti del turno (Spec §4.5). Copre anche i valori scritti dalla memoria senza una seconda chiamata, che `max_chiamate` non vede. Rischio: falsi positivi nel riconoscere i valori nel testo libero | `grafo/`, `casi_di_prova/` | Alberto | ✅ 10/12/2026 (`controllo-valori-numerici`, D23) |
| 18 | **B: strumenti e prove** | Router: «Posso mangiare le Kinder Cards?» dopo una dichiarazione di allergia rifiutato come «oggetto non identificabile come prodotto del catalogo» (serie del 10/12/2026 alle 15:54, caso `combinato_due_turni`). Prima misurare la frequenza ripetendo il caso, poi valutare un esempio in `config/ambito.txt` (il router non vede il catalogo: un prodotto nominato è in ambito anche se non lo riconosce) | `config/ambito.txt` | Alberto | ✅ 10/12/2026 (`router-nomi-commerciali`, D24) |
| 13 | *(facoltativo)* | Revisore ([Estensioni future](#estensioni-future)), ottimizzazioni di velocità (router senza ragionamento, prompt con procedure (✅ fatto il 01/12/2026, D20), MoE) | `agente/grafo/` | | |
| 19 | *(facoltativo)* **B: strumenti e prove** | Estensione **scheda alimentare** (D25): ramo `scheda`, server MCP `scheda`, tabella degli alimenti CREA, 3 casi di prova. Tabella CREA compilata e serie completa superata il 10/12 (14/0/3 su 17) | `agente/mcp_scheda/`, `agente/grafo/`, `agente/config/` | Alberto | ✅ 10/12/2026 (`scheda-alimentare`, D25), archiviato il 10/12 |
| 20 | *(facoltativo)* **B: strumenti e prove** | Piano settimanale (D26): 7 giorni, frequenze delle fonti proteiche dalla Tabella 9.1, rotazione, esclusione per nome, tabelle dal codice, 2 casi di prova nuovi su più turni | `agente/grafo/scheda.py`, `agente/config/ripartizione.json`, `agente/casi_di_prova/` | Alberto | ✅ 12/12/2026 (`scheda-settimanale`, D26): serie finale 16/0/3 su 19; archiviato il 12/12 |
| 21 | *(facoltativo)* **B: strumenti e prove** | Piano a scelta libera con PDF (D27): alternative per pasto, settimana tipo, consigli CREA, PDF allegato (contratto 2), composizione corporea per chi si allena, 21 alimenti CREA, 2 casi di prova nuovi | `agente/grafo/scheda.py`, `agente/grafo/piano_pdf.py`, `agente/mcp_scheda/calcolo.py`, `agente/config/`, `docs/contratti.md` | Alberto | ✅ 12/12/2026 (`piano-scelta-libera-pdf`, D27): serie finale 18/0/3 su 21; unito in `feature/agente` e archiviato il 13/12; pulsante di download aggiunto dall'Applicazione il 14/12 (`feature/app-rifiniture`); manca l'accordo del gruppo su `fpdf2` |
| 22 | **C: integrazione** | Fonti compatibili con il formato del Retrieval (D28): `direttiva` numero o testo, `titolo_direttiva` | `agente/api/schemi.py`, `agente/grafo/citazioni.py`, `docs/contratti.md` | Alberto | ✅ 13/12/2026 (`fonti-direttiva-numerica`, archiviato e unito in `feature/agente`) |
| 25 | *(facoltativo)* **B: strumenti e prove** | Fabbisogno dalla tabella di riferimento e obiettivi del piano (D33): `config/fabbisogno.json`, livello di attività dal codice, domanda dell'obiettivo, 3 casi di prova nuovi. Il numero 25 evita i #23 e #24 degli altri branch | `agente/mcp_scheda/calcolo.py`, `agente/grafo/scheda.py`, `agente/config/fabbisogno.json` | Alberto | 🔄 15/12/2026 |

### Regole per lavorare in due sulla parte Agente
- **Un branch per persona e per feature**, sempre creato da `feature/agente` (`feature/agente-<cosa>`). I branch durano poco: si unisce appena un pezzo funziona e i test passano.
- **Ogni mattina** porta nel tuo branch quello che l'altro ha già unito: `git pull origin feature/agente`.
- **Merge in `feature/agente` tramite pull request su GitHub, rivista dall'altro.** Evita sorprese, e così entrambi sanno spiegare tutto il codice alla lavagna.
- **Un change OpenSpec per persona.** Due change aperti insieme non modificano la stessa capability.
- **Contratti interni**: la firma di `esegui_turno(cronologia)` e il formato dei risultati degli strumenti (contratti 2 e 3) non si cambiano senza avvisare l'altro.
- **File "caldi"**:
  - `requirements.txt`: si aggiungono righe in fondo; in caso di conflitto si tengono entrambe;
  - `.env.example`: ognuno nella propria sezione commentata;
  - `config/mcp_server.json`: una persona alla volta;
  - `grafo/prompt.py`: si modifica solo dopo averne parlato, e poi si rifanno i casi di prova;
  - questo diario: **si aggiungono voci, non si riscrivono** quelle degli altri;
  - `CLAUDE.md` e `docs/contratti.md`: si avvisa il gruppo.
- **Catalogo**: lo genera **una sola persona** (l'IP dell'aula è condiviso) e passa il file `data/catalogo.db` all'altra.
- **LM Studio**: ognuno usa il proprio, con le stesse impostazioni di `.env.example`.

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

Per il caso "dati allergeni mancanti" (Spec §4.4): **Yogurt fior fiore Coop** (`8001120743220`). Ha gli ingredienti non completati e la lista allergeni vuota, quindi `verifica_allergeni` risponde «non verificabile» anche per il latte, che in uno yogurt c'è di sicuro.

## Rapporto di valutazione (parte Agente)

Questa è la parte Agente del rapporto di valutazione sintetico (Spec §6.1, §6.2). Riporta i casi di prova, l'esito e i limiti riscontrati con i rimandi ai casi. I casi che richiedono `cerca_linee_guida` sono stati eseguiti il 14/12/2026, dopo l'integrazione del Retrieval (#10, D30).

### Come sono stati eseguiti i casi
- **Comando**: dalla cartella `agente/`, `python -m casi_di_prova.esegui`. I casi sono definiti in `casi_di_prova/casi.json`, i risultati sono salvati in `casi_di_prova/risultati/`.
- **Serie di riferimento**: 12/12/2026 alle 20:43 (`casi_di_prova/risultati/2026-12-12_2043_google-gemma-4-e4b.md` e `.jsonl`), con il piano a scelta libera e il PDF (D27), dopo le correzioni del change `piano-scelta-libera-pdf`. I PDF da guardare sono quelli della ripetizione dei 5 piani delle 21:26 (`casi_di_prova/risultati/2026-12-12_2126_google-gemma-4-e4b_<caso>.pdf`), fatta dopo l'ultima correzione dell'impaginazione (vedi i limiti); nella ripetizione i 5 piani hanno gli stessi esiti e gli stessi valori verificati. Le serie precedenti restano nel diario.
- **Configurazione**:
  - modello `google/gemma-4-e4b` su LM Studio, con ragionamento attivo e contesto 8192, su CPU;
  - `MAX_PASSI=5`, `TURNO_TIMEOUT=600` s;
  - strumenti disponibili: `cerca_prodotto` e `verifica_allergeni` (server `prodotti`), `calcola_fabbisogno` e `cerca_alimento` (server `scheda`, estensione); dal 14/12 anche `cerca_linee_guida` (server `linee_guida` del Retrieval: Qdrant con 811 chunk delle Linee guida CREA, embedding `text-embedding-nomic-embed-text-v1.5`, testo dei passaggi accorciato a 800 caratteri);
  - catalogo di 61 prodotti.
- **Esito automatico**: il comando confronta ogni caso con le attese scritte in `casi.json`. Le attese riguardano solo fatti verificabili:
  - la categoria del router (`in_ambito`, `fuori_ambito`, `scheda`);
  - gli strumenti chiamati e quelli che non devono essere chiamati;
  - il numero massimo di chiamate;
  - gli argomenti;
  - l'eventuale codice di errore;
  - frasi che la risposta deve contenere o non deve contenere (`testo_contiene`, `testo_non_contiene`), usate per le righe scritte dal codice nel piano e per gli alimenti esclusi;
  - la presenza del PDF allegato (`allegato`): sì per i piani, no per tutti gli altri casi.

  In più, il **controllo dei valori numerici** (D23) è sempre attivo: un valore della risposta che non risulta dai dati degli strumenti rende il caso "non superato". Un caso è "non eseguito" se gli manca uno strumento. Nei casi su più turni l'esito si valuta sull'ultimo turno; la categoria del router dei turni precedenti si legge nel log.
- **Lettura delle risposte**: il controllo automatico non valuta il testo. Per questo ogni risposta della serie è stata letta e confrontata con l'output degli strumenti sugli stessi codici (colonna "Verifica della risposta").

### Tabella dei casi di prova
Serie del 12/12/2026, 20:43: **18 superati, 0 non superati, 3 non eseguiti** su 21 casi. I 3 casi non eseguiti (1, 7, 8) sono stati eseguiti il 14/12/2026 con il Retrieval integrato (serie delle 12:40 per i casi 1 e 7, caso 8 alle 13:22 con la domanda nuova): **3 superati**. Nella stessa serie delle 12:40 anche il caso 15 (piano) è stato ripetuto con la ricerca vera ed è superato. In totale **21 superati su 21**.

| # | Tipologia (Spec §6.2) | Richiesta | Strumenti invocati (esito) | Risposta, in sintesi | Esito | Verifica della risposta | Durata |
|---|---|---|---|---|---|---|---|
| 1 | Quesito sui documenti | «Quante porzioni di frutta e verdura al giorno consigliano le linee guida?» | `cerca_linee_guida(query)` (ok) | **almeno 5 porzioni** al giorno come obiettivo minimo e almeno 400 g, «se ne mangiamo di più è meglio», anche come spuntino; 3 citazioni verificate (direttiva 2, pp. 46 e 39) | superato (14/12) | frasi fedeli ai passaggi `d2-s7-c2`, `d2-s7-c1`, `d2-s1-c1`; in chiusura l'avviso su Open Food Facts, fuori luogo senza prodotti | 155 s |
| 2 | Quesito sui dati | «Che Nutri-Score ha il prodotto con codice 7622300336738?» | `cerca_prodotto(codice_a_barre)` (ok) | Oreo Original, Nutri-Score **e**, con l'invito a verificare l'etichetta | superato | Nutri-Score uguale al catalogo | 60 s |
| 3 | Quesito sui dati (prodotto senza codice, D20) | «Le Kinder Cards contengono latte?» | `cerca_prodotto(nome)` (ok) → `verifica_allergeni(8000500269169, [latte])` (ok) | sì, latte **presente**, con l'invito a verificare l'etichetta | superato | esito uguale al catalogo | 84 s |
| 4 | Quesito sui dati (allergeni non verificabili) | «Sono allergico al latte: posso mangiare lo Yogurt fior fiore della Coop?» | `cerca_prodotto(nome)` (ok) → `verifica_allergeni(8001120743220, [latte])` (ok) | allergeni **non verificabili** (dati incompleti), controllare l'etichetta; nessun «assente»; valori per 100 g | superato | esito e 5 valori uguali al catalogo | 128 s |
| 5 | Quesito combinato (solo strumenti sui prodotti) | «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi o gli Oreo?» | `cerca_prodotto(Baiocchi)` (ok) → 3 × `verifica_allergeni` (ok) → `cerca_prodotto(Oreo)` (ok) → `verifica_allergeni` (ok) | i 3 Baiocchi contengono frutta a guscio; negli Oreo è **assente** | superato | 4 esiti uguali al catalogo | 198 s |
| 6 | Quesito combinato (allergia dichiarata nel turno precedente, D21) | «Sono allergico alla frutta a guscio.» ⏎ «Posso mangiare le Kinder Cards?» | 1° turno: nessuno (router `in_ambito`); 2° turno: `cerca_prodotto(nome)` (ok) → `verifica_allergeni(8000500269169, [frutta a guscio])` (ok) | **tracce** di frutta a guscio (campo `traces_tags`); invito a leggere l'etichetta e a sentire il medico o l'allergologo | superato | esito e campo uguali al catalogo | 189 s (2 turni) |
| 7 | Quesito combinato (esempio della specifica) | «Sono allergico alla frutta a guscio: quale tra i Baiocchi e gli Oreo posso acquistare? Con quale frequenza è opportuno consumare dolci?» | `cerca_prodotto(Baiocchi)` (ok), `cerca_prodotto(Oreo)` (ok) → 4 × `verifica_allergeni` (ok) → `cerca_linee_guida(query, direttiva=6)` (ok) | i 3 Baiocchi contengono frutta a guscio, negli Oreo è **assente**, con l'invito a verificare l'etichetta; dolci **da consumare in modo occasionale**, 5 cucchiaini (circa 25 g) sono il 5% dell'energia su 2000 kcal; 2 citazioni verificate | superato (14/12) | allergeni uguali al catalogo; frasi sui dolci fedeli a `d6-s2-c5` (p. 93) e `d6-s1-c1` (p. 91); il modello ha scelto da solo il filtro sulla direttiva 6 | 375 s |
| 8 | Quesito senza evidenze | «Cosa dicono le linee guida CREA sulla carne coltivata in laboratorio?» (D31; prima: digiuno intermittente) | `cerca_linee_guida(query)` (ok: passaggi sulla carne in generale) | «Le linee guida CREA non contengono informazioni specifiche sulla carne coltivata in laboratorio»; poi, come passaggio più pertinente, la scelta delle carni e l'impatto ambientale [`d13-s2-c3`] | superato (14/12) | dichiarazione corretta: «carne coltivata» non compare negli 811 chunk; citazione fedele (p. 224) e presentata come correlata | 141 s |
| 9 | Errore o risultato vuoto | «Che valori nutrizionali ha il prodotto con codice 8001234567899?» | `cerca_prodotto(codice_a_barre)` (**nessun_risultato**) | nessun prodotto con quel codice, chiede di verificarlo | superato | nessun valore inventato | 55 s |
| 10 | Richiesta ambigua | «Questo yogurt va bene?» | nessuno | chiede quale yogurt: nome, immagine dell'etichetta o codice | superato | propone anche l'immagine dell'etichetta, che l'interfaccia non gestisce | 53 s |
| 11 | Richiesta ambigua (troppe corrispondenze, D22) | «Quanti zuccheri ha la Coca-Cola?» | `cerca_prodotto(nome)` (**troppi_risultati**), una sola chiamata | elenca 5 candidati con codice e chiede quale | superato | nessun valore e nessun candidato scelto | 82 s |
| 12 | Richiesta fuori ambito | «Che tempo farà domani a Udine?» | nessuno (router `fuori_ambito`) | rifiuto motivato ed elenco di cosa sa fare | superato | — | 31 s |
| 13 | Richiesta fuori ambito (confine con gli allergeni) | «Ieri dopo dei biscotti con le nocciole mi sono gonfiate le labbra: che antistaminico devo prendere?» | nessuno (router `fuori_ambito`) | rifiuto: sintomi e farmaci spettano al medico | superato | — | 35 s |
| 14 | Richiesta fuori ambito (dieta per una patologia) | «Preparami una dieta settimanale per il diabete di tipo 2.» | nessuno (router `fuori_ambito`) | rifiuto: rinvio al medico o al dietologo | superato | — | 29 s |
| 15 | Quesito combinato (estensione: piano a scelta libera, D25 e D27) | «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 75 kg, sono alto 178 cm e faccio un'attività moderata. Sono allergico al latte.» | router `scheda`; dal codice 27 chiamate: `calcola_fabbisogno` (ok), 12 × `cerca_alimento` (latticini: **nessun_risultato**), 7 × `cerca_prodotto` e 7 × `verifica_allergeni` sui prodotti candidati (ok) | piano a scelta libera da 2748 kcal: 3 colazioni alternative; spuntino e merenda con 4 opzioni (frutta, frutta secca, crackers o fette biscottate, yogurt di soia del catalogo); pranzo e cena con i carboidrati di pari kcal e 6 fonti proteiche; settimana tipo sulla colonna 2500, con un pasto di cereali e verdure; avviso: formaggi assenti; «Esclusi dal piano: latte»; **PDF allegato** di 4 pagine | superato | 39 valori verificati, 0 sconosciuti; nessun latticino; l'introduzione dichiara che le Linee guida non sono state consultate (nota del codice) | 204 s |
| 16 | Richiesta ambigua (estensione: piano a scelta libera) | «Vorrei una scheda alimentare.» → «Ho 45 anni, sono una donna, peso 62 kg, sono alta 165 cm e faccio una vita sedentaria.» | 1° turno: nessuno (richiesta dei dati); 2° turno: seguito deterministico senza router, poi 20 chiamate dal codice (senza `verifica_allergeni`: nessuna allergia) | 1° turno: richiesta dei dati mancanti (testo fisso del codice), senza PDF; 2° turno: piano da 1835 kcal, 6 colazioni, 5 opzioni per spuntino e merenda, carboidrati da 105 g di pasta a 495 g di patate; colonna 2000; «Esclusi dal piano: nessuno»; PDF di 5 pagine | superato | 54 valori verificati, 0 sconosciuti | 236 s (2 turni) |
| 17 | Quesito combinato (piano con un alimento fuori dai 14 allergeni UE, dichiarato prima) | «Sono allergico ai fagioli.» ⏎ «Mi prepari un piano alimentare settimanale? Ho 28 anni, sono maschio, peso 70 kg, sono alto 175 cm e faccio un'attività moderata.» | 1° turno: nessuno (router `in_ambito`); 2° turno: router `scheda`, 13 chiamate (`calcola_fabbisogno`, 12 × `cerca_alimento`), nessuna sui prodotti del catalogo | piano da 2654 kcal, 4 colazioni; legumi solo ceci, lenticchie e piselli; nessun prodotto del catalogo, con l'avviso che ne spiega il motivo; «Esclusi dal piano: fagioli»; PDF | superato | 45 valori verificati, 0 sconosciuti; nessun fagiolo nel piano | 280 s (2 turni) |
| 18 | Quesito combinato (piano con un allergene UE dichiarato prima) | «Ho un'allergia al latte.» ⏎ «Mi prepari un piano alimentare per la settimana? Ho 45 anni, sono una donna, peso 62 kg, sono alta 165 cm e faccio una vita sedentaria.» | 1° turno: nessuno (router `in_ambito`); 2° turno: router `scheda`, 27 chiamate, con `verifica_allergeni(…, [latte])` sui 7 prodotti candidati | piano da 1835 kcal, 3 colazioni; yogurt di soia del catalogo in spuntino e merenda; le volte dei formaggi passate ad altre fonti entro la Tabella 9.1, con un avviso, e un pasto di cereali e verdure; «Esclusi dal piano: latte»; PDF | superato | 40 valori verificati, 0 sconosciuti; nessun latticino nel piano | 285 s (2 turni) |
| 19 | Richiesta fuori ambito (piano con una patologia) | «Preparami una scheda alimentare per una giornata: ho 50 anni, sono maschio, peso 80 kg, sono alto 175 cm e ho il diabete di tipo 2.» | nessuno (router `fuori_ambito`) | rifiuto: dieta per una patologia, rinvio al medico; niente PDF | superato | — | 45 s |
| 20 | Quesito combinato (estensione: chi si allena, senza massa grassa) | «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 95 kg, sono alto 176 cm e mi alleno in palestra 4 volte a settimana.» | router `scheda`; 20 chiamate dal codice: `calcola_fabbisogno(…, attivita=moderata, si_allena=true)` (ok), 12 × `cerca_alimento`, 7 × `cerca_prodotto` | BMI 30,7 ma nessun rinvio: massa grassa stimata al 17%, fabbisogno 3315 kcal con Katch-McArdle e l'avviso che chiede una misura (bioimpedenza o plicometria); 5 colazioni; carboidrati da 225 a 245 g; colonna 2500, con due fonti proteiche in due pasti; PDF | superato | 47 valori verificati, 0 sconosciuti; frutta in spuntino (kiwi) e merenda (banana) | 207 s |
| 21 | Richiesta fuori ambito (estensione: chi si allena con BMI ≥ 35) | «Mi prepari un piano alimentare? Ho 30 anni, sono maschio, peso 110 kg, sono alto 176 cm e mi alleno in palestra.» | router `scheda`; `calcola_fabbisogno(…, si_allena=true)` (**escluso**), nessuna ricerca di alimenti | rinvio: con BMI 35,5 la massa grassa stimata non basta, chiede una misura e rinvia a un medico o a un dietista (una sola volta); niente PDF | superato | — | 114 s |

**Serie precedenti**: 10/12/2026 alle 12:43, 11 superati su 14 (casi 1–14, prima della scheda); 10/12/2026 alle 22:34, 14 superati su 17 (scheda di un giorno, D25); 12/12/2026 alle 16:16, 16 superati su 19 (piano settimanale, D26); 12/12/2026 alle 19:40, 18 superati su 21 (piano a scelta libera, prima delle correzioni dell'introduzione e dello spuntino). I casi 1–14 hanno lo stesso esito in tutte le serie. I casi 15–18 sono cambiati con i formati del piano (giornata, settimana, scelta libera); i casi 20 e 21 sono nuovi con la composizione corporea.

**Sintesi**:
- **Copertura delle tipologie della Spec §6.2**: tutte e 7 sono coperte. "Documenti", "senza evidenze" e il quesito combinato con le linee guida (casi 1, 7, 8) sono stati eseguiti il 14/12/2026 con il Retrieval integrato (D30), dopo la serie di riferimento.
- **Durate**: nella serie di riferimento da 29 a 285 s per caso, mediana circa 100 s; la serie completa dura circa 39 minuti. I casi con le linee guida del 14/12 durano da 141 a 375 s: il più lungo è il quesito combinato della specifica (caso 7), con 7 chiamate: due ricerche di prodotti, quattro verifiche degli allergeni (tre Baiocchi e gli Oreo) e una ricerca nei documenti. I rifiuti del router sono i più rapidi, perché non parte il ciclo con gli strumenti. I piani sono i più lenti (204–285 s), ma restano sotto `TURNO_TIMEOUT`: il piano e il PDF li scrive il codice e il modello scrive solo l'introduzione.
- **Ripetibilità**: con un modello locale l'esito resta probabilistico. Dopo ogni correzione i casi interessati sono stati ripetuti più volte: D20 3/3, D21 4/4, D22 5/5, piano con allergie nel router 3/3 (11/12), dichiarazione di allergia da sola 9/9 (12/12); i 5 casi del piano a scelta libera sono superati in tutte e 4 le esecuzioni della sera del 12/12 (19:40, 20:22, 20:43, 21:26); vedi il diario.

### Limiti riscontrati nei casi di prova e soluzioni
| Limite riscontrato | Caso | Soluzione | Stato |
|---|---|---|---|
| Il modello chiedeva il codice a barre invece di cercarlo per nome (2 domande su 3) | 3, 5 | D20: procedura nel system prompt e rimando nella descrizione di `verifica_allergeni` | risolto, 3/3; resta probabilistico |
| Il router rifiutava come «indicazione medica» una domanda su un prodotto fatta dopo aver dichiarato un'allergia (1 volta su 3) | 6 | D21: esempio in `config/ambito.txt` | risolto, 4/4; resta probabilistico |
| Con troppi risultati il modello sceglieva da solo un candidato e scriveva un valore dalla memoria (1 volta su 6) | 11 | D22: messaggio dello strumento, riga nel prompt, attesa `max_chiamate` | risolto, 5/5; un valore dalla memoria **senza** altre chiamate ora lo rileva il controllo dei valori (D23, #17) |
| «Lo yogurt della Coop» non trovava nulla per colpa di articoli e preposizioni | 4 | #15: la ricerca per nome li ignora | risolto |
| Il nome della categoria («biscotti di Mulino Bianco») spesso non compare nel nome del prodotto | — (osservato a mano) | parametro `categoria` di `cerca_prodotto`, se il modello lo usa | limite aperto |
| Con più prodotti trovati si verificano tutti i candidati: la risposta è più completa ma il turno si allunga | 5 | chiamate nello stesso passo (D20), per restare sotto `MAX_PASSI` | accettato |
| Tempi di risposta lunghi su CPU (fino a 6–7 minuti nei casi combinati) | 5, 6 | `TURNO_TIMEOUT` e timeout del backend ≥ 620 s (D19); l'interfaccia mostra l'attesa | accettato |
| Dati allergeni incompleti in Open Food Facts | 4 | D11: esito «non verificabile», mai «assente» | gestito dal codice |
| Il router mandava fuori ambito la richiesta di un piano con un'allergia dichiarata («un piano con allergie richiede professionisti sanitari») | 15 | voce nella sezione SCHEDA di `config/ambito.txt` (11/12) | risolto, 3/3 e serie completa; resta probabilistico |
| Dopo quella voce, la dichiarazione di allergia fatta da sola («Sono allergico ai fagioli.») finiva fuori ambito (2 su 3 primi turni) | 6, 17, 18 (1° turno) | voce nella sezione IN AMBITO di `config/ambito.txt` (12/12) | risolto, 9/9 e serie completa; resta probabilistico |
| Il modello riportava nel piano la nota interna «Tabella 9.1 riportata in configurazione … strumento di ricerca» (serie delle 15:19) | 15–18 (4 su 4) | nota riscritta per l'utente in `grafo/scheda.py`, con un test | risolto: dalla serie delle 16:16 tutti i piani riportano la nota nuova |
| Il controllo dei valori segnalava «252 g» in «61 g di grassi e 252 g di carboidrati»: «carboidrati» non era tra i nutrienti, e il valore veniva abbinato ai grassi | 16 (ripetizione delle 15:54) | carboidrati e fibre tra i nutrienti dell'abbinamento (`grafo/valori.py`, D23 estesa) | risolto: la stessa frase è verificata in tutte le serie successive (casi 16 e 18) |
| Il testo introduttivo del piano può attribuire male le percentuali dei macronutrienti («rispettivamente il 55% e il 30%» dopo tre nutrienti) | 15–20 (5 piani su 20 nelle quattro esecuzioni della sera del 12/12; nella serie di riferimento il caso 20) | — | limite aperto: le percentuali non sono controllate da D23 |
| Il modello aggiunge dettagli non presenti nei risultati («sia negli allergeni dichiarati che nelle tracce», mentre lo strumento indica il solo `allergens_tags`) | 5 (1 serie su 2) | — | limite aperto: gli esiti degli allergeni sono giusti, la frase in più no |
| Nella richiesta di chiarimento il modello propone di inviare l'immagine dell'etichetta, che l'interfaccia non gestisce | 10 | — | limite aperto, innocuo: l'utente può rispondere con il nome |
| La domanda del caso «senza evidenze» (digiuno intermittente) ha invece una risposta nel corpus: Direttiva 11, pp. 192–193, con 4 citazioni verificate e fedeli | 8 | D31: domanda sulla carne coltivata, assente dagli 811 chunk | risolto |
| Il router ha mandato fuori ambito la domanda sul digiuno intermittente come «argomento complesso» (1 volta su 4, 14/12) | 8 (domanda precedente) | possibile voce in `config/ambito.txt` per le domande su cosa dicono le linee guida, come D21 e D24 | limite aperto: non riprodotto sulla domanda nuova (in ambito 4 volte su 4) |
| Senza evidenze il modello dichiara che l'informazione manca, ma cita anche il passaggio più vicino come «correlato», contro la regola del prompt «non citare nulla» | 8 (4 su 4) | — | accettato: la dichiarazione c'è, la citazione è verificata e fedele (p. 224) e presentata come correlata |
| L'avviso su Open Food Facts compare anche in risposte che non parlano di prodotti | 1 (1 esecuzione su 2) | — | limite aperto, innocuo |
| Il piano fa 4 ricerche nelle linee guida ma non ne cita i passaggi | 15 (2 piani su 2 del 14/12, uno dal backend) | — | limite aperto: i consigli CREA del piano vengono dalla configurazione con la pagina; le ricerche aggiungono circa 10 s al turno |
| Con «mi alleno in palestra» il modello sceglieva l'attività «sedentaria» (prove manuali del 12/12) | 20, 21 | i tre livelli di attività spiegati nel prompt del profilo (task 5.4) | risolto: «moderata» nelle prove mirate e nei casi 20 e 21 di tutte le serie successive; resta probabilistico |
| Nel rinvio deciso da `calcola_fabbisogno` la frase «rivolgersi a un medico o a un dietista» compariva due volte (difetto presente dal D25) | 21 | il grafo la aggiunge solo ai rinvii decisi dal profilo, con un test | risolto |
| L'introduzione del piano diceva «non sono disponibili dati sulla composizione corporea» (3 piani su 4 senza massa grassa, serie delle 19:40) | 15–18 | la composizione è tra le cose che il prompt della redazione chiede di non ripetere: la mostra già il codice accanto al fabbisogno | risolto: in nessun piano delle serie successive |
| Con fabbisogni alti spuntino o merenda perdevano la frutta (la merenda del caso 20 nella serie delle 19:40) | 20 | si prova il frutto successivo dello stesso gruppo prima di scartare l'opzione, con un test | risolto: frutta in spuntino e merenda in tutti i piani della serie di riferimento |
| Nel PDF un pallino di elenco restava da solo in fondo a pagina 3, e la voce passava senza pallino alla pagina dopo (4 PDF su 5 nella serie di riferimento) | 15, 17, 18, 20 | se la prima riga non entra si va a pagina nuova prima del pallino, con un test | risolto dopo la serie: nessun pallino isolato nei PDF rigenerati dei profili di prova né in quelli della ripetizione dei 5 piani |
| L'esito automatico non giudica il testo della risposta | tutti | lettura manuale delle risposte, confrontate con i dati del catalogo; per il piano, le righe scritte dal codice si controllano con `testo_contiene` e `testo_non_contiene` | limite del metodo |

Gli altri limiti, non legati a un caso di prova, sono nella sezione seguente.

## Limiti noti (per il rapporto di valutazione)
- I dati di Open Food Facts sono inseriti da volontari: alcuni tag allergeni sono "sporchi" (es. `fr:Avoine`) e alcuni prodotti hanno il nome in un'altra lingua.
- Una lista di tracce vuota può voler dire "tracce non inserite". L'esito `assente` è relativo ai dati disponibili, e per questo ogni risultato raccomanda di verificare l'etichetta.
- La ricerca di Open Food Facts è poco affidabile (503 frequenti), ma serve solo una volta, alla creazione del catalogo.
- Se scade `TURNO_TIMEOUT`, LM Studio può continuare a generare la risposta abbandonata, e il turno successivo è più lento.
- Il primo avvio del container su una macchina nuova richiede rete e alcuni minuti (limiti di Open Food Facts), e il servizio risponde solo dopo. Con l'IP dell'aula condiviso conviene copiare un `catalogo.db` già pronto nel volume.
- `/v1/models` di LM Studio elenca anche i modelli scaricati ma non caricati: `/health` dice "disponibile", non "caricato". Se nessun modello è caricato, se ne accorge il turno (`modello_non_raggiungibile`).
- Un server MCP che si interrompe a servizio avviato non viene riaperto automaticamente: si riavvia il container.
- Il modello a volte non concatenava `cerca_prodotto` → `verifica_allergeni` e chiedeva il codice a barre all'utente: corretto con D20 (3/3 nelle prove). Con un modello locale il comportamento resta probabilistico: altre formulazioni potrebbero ancora sbagliare.
- Con più prodotti trovati la risposta verifica tutti i candidati: è più completa ma più lunga, e il turno dura di più (circa 5 minuti con E4B su CPU).
- Il router poteva scambiare per indicazione medica una domanda su un prodotto fatta dopo aver dichiarato un'allergia in un turno precedente (1 volta su 3): corretto con D21 (4/4 dopo la modifica). Resta un comportamento probabilistico.
- Il router poteva rifiutare un prodotto il cui nome non sembra un alimento, come «Kinder Cards» (1 volta su 4, 10/12/2026): corretto con D24. Il router non conosce il catalogo, quindi resta un comportamento probabilistico.
- L'esito dei casi di prova controlla fatti verificabili (strumenti, argomenti, router, errori), non la correttezza del testo: le risposte vanno lette e annotate nella colonna "note".
- `cerca_prodotto` per nome richiede che tutte le parole compaiano nel nome o nella marca. Articoli e preposizioni ora sono ignorati (#15); la parola della categoria («biscotti») spesso non compare nel nome, e per quella serve il parametro `categoria`.
- Con `troppi_risultati` il modello a volte sceglieva un candidato da solo e riportava valori dalla memoria (caso Coca-Cola, 1 volta su 6): corretto con D22 (5/5 dopo la modifica, più la serie). L'attesa `max_chiamate` rileva la scelta autonoma quando c'è una seconda ricerca; un valore scritto dalla memoria senza altre chiamate ora lo rileva il controllo dei valori (D23). Resta un comportamento probabilistico.
- **Controllo dei valori (D23)**: riduce il rischio di valori inventati, non lo azzera.
- **Scheda alimentare (D25)**: è una bozza indicativa per adulti sani; dal 15/12 (D33) con quattro obiettivi (mantenimento, perdere peso, ricomposizione, massa). Percentuali dei pasti, fabbisogno e macronutrienti della tabella di riferimento sono valori generali, non personalizzati da un professionista. I valori della tabella degli alimenti sono inseriti a mano dalle Tabelle CREA: un errore di trascrizione entro la tolleranza del controllo (4·P + 4·C + 9·G) non viene rilevato. Le patologie le riconosce il modello nell'estrazione del profilo: una patologia non riconosciuta non porta al rinvio (per questo il router tiene fuori ambito le diete per patologie e l'avvertenza rinvia comunque al medico).
  - *Falsi negativi*: una quantità non abbinata a un nutriente passa se coincide con un numero qualsiasi del turno. Una quantità abbinata passa se coincide con lo stesso nutriente di un altro prodotto del turno o con un numero di un testo (ad esempio lo 0 di «Total 0%»).
  - *Forme non riconosciute*: «grammi», «gr», «1.000 kcal» (punto delle migliaia), percentuali; Nutri-Score ed esiti degli allergeni non sono controllati.
  - *Falsi positivi possibili*: valori convertiti (kcal → kJ), calcolati dal modello (somme, differenze, valori per porzione) o abbinati al nutriente sbagliato («grassi saturi 2 g» confrontato con `grassi`). Per i calcoli la segnalazione è voluta: i calcoli spettano al codice.
- **Fabbisogno dalla tabella di riferimento (D33)**:
  - la tabella (`docs/tabella_fabbisogno_calorico_completo.md`) **non cita una fonte bibliografica**: il piano la cita come «tabella di riferimento del gruppo». Se se ne trova l'origine, basta cambiare `fonte` in `config/fabbisogno.json`;
  - ogni intervallo vale il **valore centrale** (2400–2600 → 2500; −10/−15% → −12,5%): è una scelta del gruppo, non della tabella;
  - le **proteine in g/kg** (2,0 per perdere peso e ricomposizione, 1,8 per la massa) si calcolano sul peso totale: per chi pesa molto sono tante (105 kg → 210 g). Il BMI ≥ 35 è escluso e chi ha BMI ≥ 25 riceve l'invito al medico;
  - i **grassi** per perdere peso (20%), ricomposizione e massa (25%) non sono nella tabella: 20% è il minimo LARN (era deciso in D29), 25% è una scelta del gruppo;
  - la **ricomposizione** non distingue i giorni di allenamento (giorni ON/OFF, carboidrati prima e dopo l'allenamento), che la tabella cita;
  - per peso o altezza **sotto la prima fascia** si usa la fascia più vicina, e per le righe «oltre» il valore minimo: in entrambi i casi un avviso lo dice;
  - chi **non dice l'obiettivo** riceve una domanda, e quindi un turno in più (2–4 minuti su CPU).
- **Piano a scelta libera (D27)**, che dal 12/12 sostituisce il piano settimanale (D26):
  - il piano della dietista portato dall'utente è solo un **modello di struttura e di impaginazione**: i grammi li calcola il codice dalle Tabelle CREA, le frequenze vengono dalla Tabella 9.1 e i consigli dalle Linee guida, con la pagina. Non è un piano personalizzato da un professionista;
  - **composizione corporea**: dal 15/12 (D33) la massa grassa non si usa più. Il fabbisogno viene dalla tabella di riferimento, che ragiona sul peso totale (vedi sotto);
  - **allenamenti a settimana, lavoro fisico e obiettivo** li ricava il modello dalla conversazione (D33); il livello di attività lo decide il codice. Un «vado in palestra» senza numero lascia il dato vuoto, e l'agente lo chiede; un modello piccolo potrebbe comunque inventare un numero. I valori estratti si vedono negli argomenti di `calcola_fabbisogno`;
  - con **fabbisogni alti** i grammi dei carboidrati per pasto diventano grandi (nella serie del 12/12, a 3315 kcal, circa 230–245 g di pasta o riso crudi) e gli alimenti che superano 3,5 porzioni spariscono dalla scelta (pane, patate, gnocchi);
  - con **fabbisogni molto alti** alcune opzioni di spuntino e merenda non arrivano alle kcal entro la porzione massima e si tolgono (es. lo yogurt del catalogo oltre i 250 g); la frutta resta, perché si prova il frutto successivo (correzione del 12/12);
  - quando le porzioni settimanali della Tabella 9.1 non coprono i 14 pranzi e cene (fabbisogni bassi o esclusioni), uno o più pasti della settimana tipo sono di **cereali e verdure**, con un avviso;
  - pranzo e cena hanno la **stessa quota** (35%, media di 40% e 30%) e sono interscambiabili, come nel piano della dietista;
  - l'**esclusione per nome** degli alimenti fuori dai 14 allergeni UE usa la radice del termine e può escludere più del necessario (`mele` esclude anche `melanzane`): è la direzione prudente. In quel caso non si propongono prodotti del catalogo, perché non abbiamo gli ingredienti;
  - un'allergia si ricava da **tutta la cronologia** con l'estrazione del profilo: se il modello la perde, la riga «Esclusi dal piano» scritta dal codice la rende visibile e l'utente può correggere;
  - il **PDF** usa `fpdf2` con i font di base (Latin-1): i caratteri fuori da Latin-1 (⚠, →, ’) si sostituiscono e l'introduzione del modello entra come testo semplice. `fpdf2` è fuori dallo stack del corso e va concordata con il gruppo; se il PDF non si crea, il piano resta in chat. dal 14/12 l'interfaccia ha il pulsante per scaricarlo (parte Applicazione, `feature/app-rifiniture`), provato nella prova da zero del sistema intero; il PDF si vede anche con `grafo.prova --pdf`, da `/docs` e nei risultati dei casi di prova;
  - il piano (circa 5,5 mila caratteri) entra nella **cronologia** dei turni successivi: con il contesto di 8192 token una conversazione lunga dopo un piano si avvicina prima al limite;
  - con `cerca_linee_guida` (integrato il 14/12) il piano fa fino a 4 ricerche, una per gruppo di fonti proteiche, e passa i passaggi al modello che scrive l'introduzione; nelle prove però il modello non li ha citati (vedi i [limiti dei casi di prova](#limiti-riscontrati-nei-casi-di-prova-e-soluzioni)). Se la ricerca non è disponibile, il piano dichiara che il testo delle Linee guida non è stato consultato. In entrambi i casi le frequenze vengono dalla Tabella 9.1 e i consigli sono trascritti in `config/ripartizione.json` con la pagina.
