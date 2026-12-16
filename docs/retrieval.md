# Documenti e retrieval — diario, scelte ed evidenze

Parte Retrieval (`retrieval/`). Change OpenSpec archiviato: `openspec/changes/archive/2026-12-13-rag-ingestion-baseline/` (proposal, design, spec, task); spec correnti in `openspec/specs/ingestion-linee-guida/` e `openspec/specs/ricerca-linee-guida/`.
Corpus: *Linee guida per una sana alimentazione*, CREA, revisione 2018 (PDF di 231 pagine, ISBN 9788833850375).

## 1. Ispezione del PDF e delle librerie (12/12/2026)

Fatta **prima** di scrivere il parser, con PyMuPDF 2.2 (`page.get_text("dict")`) sul PDF reale, `qdrant-client` 1.20.1 e LM Studio.

### Pagine
- **Pagina stampata = pagina fisica − 1**, senza eccezioni: verificato su tutte le 192 pagine che riportano il numero.
- Il numero è uno span ArialMT 9,1 pt a y ≈ 798 (piè di pagina). Non ci sono intestazioni ricorrenti.
- Pagine senza numero: vuote, separatrici dei gruppi e le pagine delle Tabelle 9.1–9.3 (fisiche 131–141). Per queste si usa lo stesso scarto.

### Direttive
- Le 13 direttive iniziano alle pagine fisiche 22, 40, 52, 62, 76, 92, 102, 112, 126, 146, 184, 204 e 224 (stampate 21, 39, 51, 61, 75, 91, 101, 111, 125, 145, 183, 203, 223), in accordo con l'indice.
- Il titolo è la prima riga della pagina, in grassetto, a 13,9 pt. Fa eccezione la direttiva 12, dove il titolo è a y ≈ 89.
- Il titolo della direttiva 4 è estratto come `ϰ. BEVI OGNI GIORNO…`: è un glifo con la cifra «4» mappata male. Si risolve con la normalizzazione.

### Titoli delle sezioni
- **Il grassetto li distingue bene.** Il bit 16 dei flag, o `Bold` nel nome del font, è affidabile.
- Numero e titolo sono span diversi sulla stessa riga (`1.` a x=50, `Abbiamo bisogno del sale?` a x=71), e a volte il punto è su una linea base leggermente diversa. Per questo le righe si ricompongono per coordinata y, con una tolleranza di 3,5 pt.
- Alcuni span sono spezzati in singole lettere (`Fr u tta`): lo spazio si inserisce solo se tra due span c'è uno stacco reale (> 1,5 pt).
- **Scelta per D4: grassetto, non solo espressioni regolari.** È titolo di sezione una riga che rispetta tutte queste condizioni:
  - è interamente in grassetto, inizia a x < 90 e ha corpo ≥ 10,5 pt;
  - inizia con maiuscola o cifra e non ha colonne staccate (stacchi tra span ≤ 20 pt);
  - non è una didascalia `Tabella`/`Figura` né l'intestazione di una tabella. Dopo una didascalia, le righe in grassetto sono intestazione di tabella fino alla prima riga normale.
- Due eccezioni:
  - «COME COMPORTARSI» è sempre un titolo: a pagina fisica 204 non è in grassetto;
  - un titolo su due righe (distanza < 16 pt) diventa un solo titolo.
- Con queste regole il prototipo trova circa 220 titoli nelle 13 direttive.
- I titoli comprendono i numerati, i riquadri in maiuscolo (`FALSE CREDENZE…`) e alcuni sottotitoli in minuscolo (es. «Il valore nutrizionale dei cereali», «Lattanti», «Allattamento»). Questi ultimi sono stati tenuti come sezioni perché nel documento hanno lo stesso ruolo: nella direttiva 10 separano i gruppi di popolazione.
  - **Deviazione dal design**, che prevedeva tre soli schemi: è più fedele alla struttura reale.

### Caratteri anomali
In PyMuPDF sono meno di quelli visti con `pdftotext`:
- punti elenco con font SymbolMT (`•`) o Wingdings (`"`, `!`, `ü`): ogni span in font Wingdings diventa `•`;
- `ϰ` → 4 e `ϭ` → 1 (una volta ciascuno, nei titoli);
- `͘` (U+0358) → `.`, sette volte, nei titoli numerati della direttiva 4 e in «1͘ CEREALI»;
- `Ͳ` → `-`, una volta, nella didascalia della Tabella 4.2;
- caratteri raddoppiati solo nel testo delle figure (`IIMMCC==ppeessoo…`, pagina fisica 27).

### Qdrant e LM Studio
- **Qdrant**: si usa il servizio `qdrant` del `docker-compose.yml` di `feature/app`, senza duplicarlo. Comando di prova:

  ```bash
  git show origin/feature/app:docker-compose.yml > <cartella temporanea>/docker-compose.yml
  docker compose -p projectwork_llm -f <cartella temporanea>/docker-compose.yml up -d qdrant
  ```

  Si avvia solo `qdrant`: le avvertenze sulle variabili di PostgreSQL non contano. Il volume è `projectwork_llm_qdrant_dati`, lo stesso che il compose ufficiale crea dalla radice della repository.
- **`qdrant-client` 1.20.1** (verificato in memoria e con il server `v1.20.3`):
  - `create_collection(..., metadata={...})` registra i metadati, letti con `get_collection().config.metadata`. **Scelta per D10: metadati di collezione**; non serve il ripiego sul payload;
  - `create_payload_index` funziona sul server; in memoria non ha effetto (avviso della libreria);
  - `query_points` con `query_filter` filtra durante la ricerca;
  - `delete` con `FilterSelector` e `must_not` rimuove i punti obsoleti.
- **LM Studio**: `text-embedding-nomic-embed-text-v1.5` restituisce vettori di **768** dimensioni. Con i prefissi `search_document: ` / `search_query: `, la domanda «Quanto sale al giorno?» ha similarità 0,728 con una frase sul sale e 0,47 con una sull'acqua.

## 2. Contenuti esclusi, tabelle e limiti dell'estrazione

### Pagine escluse (motivate)
| Pagine fisiche (stampate) | Contenuto | Motivo |
|---|---|---|
| 1–21 (–1–20) | frontespizio, autori, indice, Presentazione, Preface (in inglese), Introduzione, separatrice «Bilancia i nutrienti e mantieni il peso» | non appartengono a nessuna delle 13 direttive: sono presentazioni del documento, senza raccomandazioni nutrizionali proprie (decisione dell'utente: niente direttiva artificiale 0) |
| 38, 74, 124 | separatrici «Più è meglio», «Meno è meglio», «Scegli la varietà…» | solo il titolo del gruppo |
| pagine vuote (22 in tutto) | — | nessun testo |

### Tabelle
Ogni tabella è censita in `retrieval/config/esclusioni.json`, con pagina fisica, intervallo verticale `y0–y1` in pt, decisione e motivo. Le decisioni sono tre:
- **`tabella`**: testo tenuto, `contiene_tabella` vero e `qualita_estrazione` uguale a `buona`.
- **`degradata`**: testo tenuto, `contiene_tabella` vero e `qualita_estrazione` uguale a `degradata`.
- **`escludi`**: testo tolto dall'indice. Il resto della pagina resta.

Il criterio è quello concordato: si esclude solo ciò che è illeggibile o che ha perso l'associazione tra righe, colonne e valori numerici.

| Decisione | Tabelle | Motivo |
|---|---|---|
| `tabella` (13 aree) | 1.1, 1.2, 2.1, 4.3, 5.3, 6.1, 6.2, 6.3, 7.1, 7.2, 10.1, 10.4 | una riga per voce con i valori in ordine (es. «Pane 50 (1 fetta media) 0.75») |
| `degradata` (20 aree) | 1.4, 1.5, 2.2, 2.3, 4.2, 5.1, 5.2, 7.3, 8.1, 8.2, 10.2, 10.3, 11.1, 11.2, 12.1 | celle di testo su più colonne intrecciate nella stessa riga, o intestazioni frammentate: le parole si leggono, ma l'associazione riga/colonna è parziale |
| `escludi` | 1.3 (pagina fisica 28) | griglia IMC × circonferenza vita: i livelli di rischio si staccano dalle soglie |
| `escludi` | 9.1–9.3 (pagine fisiche 131–141, stampate 130–140) | pagine ruotate: il testo esce in frammenti («sceglierpequantitàesempio,») |
| `escludi` | Figura 1.1 (pagina fisica 26) e Figura 1.2 (pagina fisica 27) | griglia numerica peso × statura senza associazioni; grafico con caratteri raddoppiati. Senza esclusione la griglia diventava un unico chunk di 4037 caratteri di soli numeri. Restano le didascalie e il testo della pagina |

**Limiti noti che ne derivano:**
- **Porzioni consigliate per fasce d'età** (Tabelle 9.1–9.3): non sono nell'indice. Il testo della sezione «4. Standard quantitativi e porzioni consigliate» (direttiva 9) ne descrive i criteri, ma le quantità per età non si recuperano. Una trascrizione o un'estrazione dedicata va fatta in un change successivo.
- **Figure**: le etichette in grassetto non diventano titoli e il loro testo resta nel paragrafo, per esempio «Consumi fuori casa e prodotti trasformati 50%» nella Figura 7.1. Il testo con caratteri raddoppiati rimasto altrove (controllo automatico) rende il chunk `degradata`; quello della Figura 1.2 è escluso.
- **Parole unite a torto**: un trattino «vero» a fine riga, come in un composto, viene unito alla riga successiva.
- **Spazi spuri**: alcuni span sono spezzati nel PDF stesso e restano parole divise, per esempio «de lla» nel titolo «6. Misurazione de lla composizione corporea».

## 3. Struttura e chunk ottenuti (analisi senza servizi, 12/12/2026)

Comando: `python -m rag.ingestion --solo-analisi`, con la configurazione base (strategia `sezione`, 1200 caratteri, overlap 200). Il comando scrive `retrieval/dati/chunk.jsonl`, fuori da Git.

| Dir. | Titolo | Pagine stampate (fisiche) | Sezioni | Chunk |
|---|---|---|---|---|
| 1 | Controlla il peso e mantieniti sempre attivo | 21–36 (22–37) | 17 | 61 |
| 2 | Più frutta e verdura | 39–50 (40–51) | 12 | 49 |
| 3 | Più cereali integrali e legumi | 51–59 (52–60) | 16 | 44 |
| 4 | Bevi ogni giorno acqua in abbondanza | 61–71 (62–72) | 14 | 41 |
| 5 | Grassi: scegli quali e limita la quantità | 75–89 (76–90) | 21 | 70 |
| 6 | Zuccheri, dolci e bevande zuccherate: meno è meglio | 91–99 (92–100) | 11 | 36 |
| 7 | Il sale? Meno è meglio | 101–109 (102–110) | 14 | 35 |
| 8 | Bevande alcoliche: il meno possibile | 111–121 (112–122) | 15 | 51 |
| 9 | Varia la tua alimentazione: come e perché | 125–144 (126–145) | 11 | 41 |
| 10 | Consigli speciali per… | 145–181 (146–182) | 34 | 163 |
| 11 | Attenti alle diete e all’uso degli integratori senza basi scientifiche | 183–201 (184–202) | 16 | 93 |
| 12 | La sicurezza degli alimenti dipende anche da te | 203–221 (204–222) | 18 | 88 |
| 13 | Sostenibilità delle diete: tutti possiamo contribuire | 223–229 (224–230) | 12 | 39 |

- **Le 13 direttive sono tutte riconosciute**, alle pagine dell'indice.
- **Chunk: 811 in tutto.**
  - Lunghezza: minimo 97, mediana 1060, massimo 1423 caratteri. L'unico sopra 1200 è `d8-s3-c5`: righe della Tabella 8.1 senza punti fermi, che restano una «frase» unica come previsto.
  - Con tabella: 73. Di qualità `degradata`: 54. A cavallo di due pagine: 142.
- **Sezioni della direttiva 10**: i gruppi di popolazione fanno da contesto, per esempio «Allattamento – COME COMPORTARSI» e «Gli anziani – COME COMPORTARSI». Le cinque «COME COMPORTARSI» restano così distinguibili.
- **Caratteri non comuni rimasti**: solo `÷` (8 volte), che è legittimo: è la formula dell'IMC.

### Verifica dei riferimenti nel PDF
Cinque chunk estratti a caso (`random.seed(2026)`) da `chunk.jsonl`: per ognuno si è cercato nel PDF l'inizio del testo alla pagina fisica `pagina_pdf` e la fine alla pagina `pagina_pdf_fine`.

| ID | Sezione | Pagine stampate (fisiche) | Inizio | Fine |
|---|---|---|---|---|
| `d3-s5-c4` | I cereali integrali | 53 (54) | trovato | trovata |
| `d7-s10-c4` | 8. I validi alleati in cucina per la riduzione del sale | 107 (108) | trovato | trovata |
| `d10-s18-c1` | Fattori che influenzano le abitudini alimentari… | 165 (166) | trovato | trovata |
| `d10-s19-c4` | Buone abitudini alimentari e stili di vita… (con Tabella 10.4) | 167–168 (168–169) | trovato | trovata |
| `d11-s12-c6` | 8. Gli integratori alimentari | 196 (197) | trovato | trovata |

L'unico dubbio era `d7-s10-c4` («Nei piccoli è bene… alterare il meno possibile il sapore»), che parla di bambini come il riquadro «IL SALE NELLE PAPPE». La frase sta però a y=407 di pagina fisica 108, prima del titolo del riquadro (y=583): l'attribuzione alla sezione 8 è corretta.

## 4. Indicizzazione reale, idempotenza e persistenza (12/12/2026)

Ambiente:
- Qdrant `v1.20.3`, avviato con il servizio `qdrant` del compose di `feature/app` (§1), volume `projectwork_llm_qdrant_dati`;
- LM Studio con `text-embedding-nomic-embed-text-v1.5`;
- configurazione base.

| Prova | Comando | Risultato |
|---|---|---|
| Prima ingestion | `python -m rag.ingestion` | collezione `linee_guida_crea` **creata**, dimensione **768**, distanza coseno; punti: prima 0, scritti 811, obsoleti rimossi 0, **dopo 811**. Durata 14 min 23 s, quasi tutta per gli embedding con il modello appena caricato |
| Seconda ingestion | stesso comando | collezione **esistente**; punti: prima 811, scritti 811 (upsert), obsoleti rimossi 0, **dopo 811**. Durata 1 min 59 s |
| Duplicati | lettura completa dei punti | 811 punti, 811 ID citabili, 811 UUID e 811 testi tutti distinti; una sola `impronta` (`7d79d26127168522`) |
| Collezione | `GET /collections/linee_guida_crea` | vettori 768 / Cosine; metadati `modello_embedding`, `dimensione`, `prefisso_documento`, `prefisso_domanda`, `documento_id`, `versione_documento`; indice `direttiva` di tipo `integer` |
| Persistenza | `docker compose … down`, poi `up -d qdrant` | container rimosso e ricreato, volume conservato: ancora **811 punti**; la ricerca «Quanto sale al giorno?» (direttiva 7, k=3) restituisce **gli stessi ID e punteggi** di prima del riavvio |

Comportamenti verificati con i test (Qdrant in memoria ed embedder finto, `tests/test_indice.py`):
- un cambio di chunking lascia solo i nuovi punti;
- un errore di embedding lascia la collezione com'era;
- un modello diverso è rifiutato prima di calcolare gli embedding;
- `--ricrea` ricrea la collezione solo quando è chiesto esplicitamente.

L'impronta comprende PDF, versione del parser, `esclusioni.json` e parametri di chunking.

## 5. Ricerca da terminale (12/12/2026)

**Senza filtro**, `python -m rag.ricerca "Quanto sale al giorno?" --k 5`: tutti e 5 i passaggi vengono dalla direttiva 7.
- `d7-s2-c1` (0.731, «1. Abbiamo bisogno del sale?», p. 101)
- `d7-s6-c1` (0.709, «5. Meno sale ma iodato», p. 105)
- `d7-s14-c1` (0.706, «FALSE CREDENZE SUL SALE», p. 109)
- `d7-s2-c2` (0.696, p. 101: contiene «inferiore a 5g al giorno»)
- `d7-s5-c3` (0.696, p. 105)

**Con filtro**, `--direttiva 7 --k 50 --json`: `esito` uguale a `ok`, 10 passaggi tutti della direttiva 7, `nota` «k ridotto da 50 a 10, il massimo consentito.», tutti i campi del contratto 1. Il log è una sola riga per chiamata:

```
rag.ricerca strumento=cerca_linee_guida argomenti={"query": "Quanto sale al giorno?", "direttiva": "7", "k": "50"} esito=ok codice=- passaggi=10 durata_ms=3019
```

**Errori**, tutti con messaggio senza traceback e codice di uscita 1:

| Caso | Messaggio |
|---|---|
| `--direttiva 14` | «Direttiva '14' inesistente. Valori validi (numero = titolo): 1 = Controlla il peso…; …; 13 = Sostenibilità delle diete…» |
| LM Studio non raggiungibile (`EMBEDDING_BASE_URL` errato) | «Il servizio di embedding non risponde (http://localhost:9/v1): verificare che LM Studio sia avviato con il modello text-embedding-nomic-embed-text-v1.5 caricato.» |
| Qdrant fermo (`docker stop`) | «Qdrant non è raggiungibile (http://localhost:6333): verificare che il servizio sia avviato (docker compose up -d qdrant) e che QDRANT_URL sia corretto.» |
| collezione assente | «La collezione non_esiste non esiste in Qdrant (http://localhost:6333): eseguire l'ingestion con 'python -m rag.ingestion' dalla cartella retrieval/.» |

Una ricerca valida senza punti restituisce `esito` uguale a `nessun_risultato` con lista vuota, senza `codice`: è distinta da un errore tecnico ed è verificata nei test.

## 6. Valutazione iniziale (12/12/2026)

- **Domande**: `retrieval/valutazione/domande.json`, 8 con fonte attesa e 2 senza risposta.
  - Le fonti attese sono state fissate leggendo il PDF, con il passaggio ritrovato alle pagine indicate, **prima** di qualsiasi ricerca sulla collezione.
  - Le domande sono riformulate senza copiare le parole del testo.
- **Comando**: `python -m rag.valutazione --k 5`, nessun filtro, nessuna soglia.
- **Pertinenza**: un passaggio è pertinente se ha la direttiva attesa e le pagine si sovrappongono a quelle attese.
- **Riproducibilità**: eseguita due volte (17:47 e 17:48), con JSONL identici (posizioni, ID e punteggi). Le tabelle sono in `retrieval/valutazione/risultati/`; le osservazioni sono nella seconda.

**Fonte attesa trovata nei primi 5 in 5 casi su 8.**

| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | Primi risultati (id · p.) | Osservazioni |
|---|---|---|---|---|---|---|---|
| Qual è la quantità massima di sale che un adulto dovrebbe assumere in una giornata? | dir. 7, p. 101 | 5 | 0.740 | 0.756 | sì | d3-s4-c3 · 52, d7-s5-c3 · 105, d9-s5-c2 · 128 | la frase «inferiore a 5g» è in d7-s2-c2, che arriva 5ª; prima un passaggio sui cereali (d3) e sui consigli per ridurre il sale |
| Quanta acqua bisognerebbe bere in un giorno? | dir. 4, p. 61 | 1 | 0.741 | 0.741 | sì | d4-s1-c1 · 61, d8-s9-c4 · 116, d4-s14-c1 · 70 | COME COMPORTARSI della direttiva 4 al 1° posto, con «1.5-2 litri… 6-8 bicchieri» |
| Quante porzioni di frutta e verdura al giorno? | dir. 2, p. 46 | 1 | 0.801 | 0.801 | sì | d2-s7-c2 · 46, d13-s12-c2 · 229, d9-s4-c2 · 126 | trova esattamente il passaggio «almeno 5 porzioni… due di verdura e tre di frutta» |
| Quanto vino o birra può bere al massimo una donna per restare a basso rischio? | dir. 8, p. 111 | assente | — | 0.689 | no | d8-s3-c7 · 113, d8-s7-c1 · 114, d9-s4-c4 · 127 | mancata: la domanda non usa «unità alcolica»; vincono passaggi della stessa direttiva sul calcolo delle U.A. (p. 113–114); COME COMPORTARSI (2-1-0) è 10ª senza filtro e fuori dai primi 5 anche filtrando |
| Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | assente | — | 0.739 | no | d10-s28-c2 · 173, d11-s10-c11 · 194, d11-s2-c2 · 184 | mancata: «giro vita» contro «circonferenza vita» del testo; con filtro sulla direttiva 1 è 2ª (0.709) |
| Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | assente | — | 0.734 | no | d10-s28-c2 · 173, d6-s4-c1 · 94, d3-s2-c1 · 51 | mancata: 7ª senza filtro; con filtro sulla direttiva 6 è 2ª (0.723). Ricorre d10-s28-c2 (anziani), che sale in testa anche ad altre domande |
| Una donna incinta quante tazzine di caffè può prendere ogni giorno? | dir. 10, p. 149 | 1 | 0.773 | 0.773 | sì | d10-s4-c9 · 149, d10-s30-c2 · 176, d9-s8-c2 · 142 | 1° posto, passaggio con «non superare i 2 caffè al giorno durante la gravidanza» |
| Ogni quanto dovrebbe mangiare legumi un bambino? | dir. 10, p. 164 | 1 | 0.788 | 0.788 | sì | d10-s17-c2 · 164, d10-s17-c1 · 164, d10-s11-c2 · 159 | 1° e 2° posto dalla COME COMPORTARSI dei bambini (p. 164) |
| Qual è la ricetta del tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.717 | — | d13-s8-c4 · 227, d3-s10-c2 · 56, d9-s7-c3 · 141 | nessuna ricetta nel corpus, ma punteggio migliore 0.717, uguale a quello di domande con risposta: lo score da solo non basta |
| Quanto costa in media un litro di olio extravergine d'oliva? | nessuna (senza risposta nel corpus) | — | — | 0.729 | — | d5-s4-c5 · 77, d9-s4-c7 · 127, d5-s4-c7 · 77 | nessun prezzo nel corpus, ma punteggio migliore 0.729 (passaggi sugli oli, p. 77): serve una soglia o un controllo dell'agente |

### Prove con filtro e con k più ampio, sulle 3 domande mancate
| Domanda | Senza filtro, k = 10 | Con filtro sulla direttiva attesa, k = 5 |
|---|---|---|
| alcol, donna (dir. 8, p. 111) | 10ª | fuori dai primi 5: vincono i passaggi sul calcolo delle unità alcoliche (p. 113–114, 0.689) |
| giro vita, uomo (dir. 1, p. 26) | fuori dai primi 10 | **2ª** (`d1-s6-c1`, 0.709) |
| zuccheri OMS (dir. 6, p. 92) | 7ª | **2ª** (`d6-s2-c4`, 0.723) |

### Che cosa dicono i numeri
- **Le domande scritte con le parole del testo vanno bene**: acqua, porzioni, caffè e legumi sono al 1° posto, con punteggi 0.74–0.80.
- **Gli errori sono di vocabolario**: «giro vita» contro «circonferenza vita», «vino o birra» contro «unità alcolica». Il filtro per direttiva ne recupera due su tre. È un'indicazione per il change successivo: riscrivere la domanda e far scegliere la direttiva all'agente.
- **Il punteggio non separa le domande senza risposta.**
  - Tiramisù: 0.717; prezzo dell'olio: 0.729.
  - Le prime fonti pertinenti delle domande con risposta stanno tra 0.740 e 0.801; i migliori punteggi delle domande mancate tra 0.689 e 0.739.
  - Una soglia fissa a 0.6 lascerebbe passare tutto: lo score da solo non dice se il corpus contiene la risposta (Lez. 7). Le soglie andranno tarate su questa tabella nel change dedicato.
- **La granularità per pagina è grossolana**: un passaggio è «pertinente» se sta sulla pagina giusta, anche se la frase della risposta è nel chunk vicino. Per esempio `d6-s2-c4` e `d6-s2-c3` stanno entrambi a p. 92, ma la frase sul 10% è nel secondo.
- **Un chunk «tuttofare»**: `d10-s28-c2` («Gli anziani – COME COMPORTARSI», p. 173) arriva primo per domande diverse (girovita, zuccheri). È un elenco di raccomandazioni generiche su peso, zuccheri e sale, vicino a molte domande. Da osservare quando si aggiungerà il titolo della sezione al testo indicizzato.

## 7. Baseline ufficiale per i confronti successivi (approvata il 13/12/2026)

I risultati del change `rag-ingestion-baseline` sono il **riferimento** con cui si confrontano i change successivi: soglie, riscrittura della domanda, RRF, reranking, testo arricchito, chunking diverso. Si cambia **un parametro per volta** e si ripete la stessa valutazione (Lez. 7).

### Metriche
| Metrica | Valore | Come si calcola |
|---|---|---|
| Chunk indicizzati | **811** | punti nella collezione `linee_guida_crea` |
| Test automatici | **65 superati** | `pytest` da `retrieval/`, senza servizi |
| **Hit@5** | **62,5%** (5/8) | domande con risposta che hanno un passaggio pertinente nei primi 5 |
| **MRR@5** | **0,525** | media di 1/posizione del primo pertinente (0 se assente) sulle 8 domande con risposta: (1/5 + 1 + 1 + 0 + 0 + 0 + 1 + 1) / 8 = 4,2 / 8 |
| Punteggio migliore delle domande senza risposta | 0,717 e 0,729 | nella stessa fascia delle risposte corrette (0,740–0,801): il punteggio da solo non separa i casi |

### Configurazione della baseline
| Elemento | Valore |
|---|---|
| Documento | *Linee guida per una sana alimentazione*, CREA, revisione 2018 (PDF di 231 pagine), in `retrieval/dati/linee-guida-crea-2018.pdf` |
| Parser | PyMuPDF 2.2, `VERSIONE_PARSER = "1"`; esclusioni in `retrieval/config/esclusioni.json` (47 aree) |
| Chunking | strategia `sezione`, `CHUNK_DIMENSIONE=1200`, `CHUNK_OVERLAP=200`; impronta `7d79d26127168522` |
| Embedding | LM Studio, `text-embedding-nomic-embed-text-v1.5`, 768 dimensioni, lotti da 32, prefissi `search_document: ` / `search_query: ` |
| Indice | Qdrant `v1.20.3`, collezione `linee_guida_crea`, coseno, indice intero su `direttiva` |
| Ricerca | domanda originale, top-k = 5, nessun filtro, nessuna soglia, nessun modello generativo |
| Librerie | `retrieval/requirements.txt`: pymupdf 2.2, qdrant-client 1.20.1, openai 3.68.0, pytest 9.2.0 |
| Codice | commit `a9114eb` su `feature/rag` |

### Dataset di valutazione (da non modificare)
`retrieval/valutazione/domande.json`.
- Le fonti attese sono state fissate leggendo il PDF prima di qualsiasi ricerca.
- **Il file resta invariato nei change successivi**, così i confronti restano validi. Si controlla con `git diff a9114eb -- retrieval/valutazione/domande.json`, che deve restare vuoto.
- Nuove domande, se servono, vanno in un file separato, con una baseline propria.

| ID | Domanda | Fonte attesa (pagine stampate) | Risposta nel documento |
|---|---|---|---|
| `sale_massimo` | Qual è la quantità massima di sale che un adulto dovrebbe assumere in una giornata? | dir. 7, p. 101 | meno di 5 g al giorno (sezione «1. Abbiamo bisogno del sale?») |
| `acqua_giornaliera` | Quanta acqua bisognerebbe bere in un giorno? | dir. 4, p. 61 | 1,5-2 litri, almeno 6-8 bicchieri (COME COMPORTARSI) |
| `porzioni_frutta_verdura` | Quante porzioni di frutta e verdura al giorno? | dir. 2, p. 46 | almeno 5: due di verdura e tre di frutta (sezione «5. Quanta frutta e quanta verdura») |
| `alcol_donna` | Quanto vino o birra può bere al massimo una donna per restare a basso rischio? | dir. 8, p. 111 | fino a 1 unità alcolica al giorno (COME COMPORTARSI, regola 2-1-0) |
| `girovita_uomo` | Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | oltre 94 cm nel maschio (80 cm nella femmina), sezione «5. Circonferenza vita» |
| `zuccheri_oms` | Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | 10% dell'energia complessiva (sezione «1. Quali e quanti zuccheri?») |
| `caffe_gravidanza` | Una donna incinta quante tazzine di caffè può prendere ogni giorno? | dir. 10, p. 149 | non più di 2 caffè al giorno durante la gravidanza |
| `legumi_bambini` | Ogni quanto dovrebbe mangiare legumi un bambino? | dir. 10, p. 164 | almeno 2-4 volte a settimana (Bambini fino all'età scolare – COME COMPORTARSI) |
| `senza_risposta_tiramisu` | Qual è la ricetta del tiramisù? | — (senza risposta) | il corpus cita il tiramisù solo tra i cibi con uova crude da evitare in gravidanza: nessuna ricetta |
| `senza_risposta_prezzo_olio` | Quanto costa in media un litro di olio extravergine d'oliva? | — (senza risposta) | nessun prezzo di prodotti nel corpus |

### Come riprodurre la baseline
Dalla cartella `retrieval/`, con l'ambiente virtuale attivo e il PDF in `dati/`:
```bash
docker compose up -d qdrant                   # dalla radice del repository (vedi §1 finché il compose non è su dev)
# LM Studio sull'host con text-embedding-nomic-embed-text-v1.5 caricato
python -m rag.ingestion                       # 811 punti; rieseguita non cambia il conteggio
python -m rag.valutazione --k 5               # tabella e JSONL in valutazione/risultati/
```

Dal change `rag-metadata-enrichment` il default è `EMBEDDING_ARRICCHIMENTO=titoli`: per riprodurre questa baseline, eseguire ingestion e valutazione con `EMBEDDING_ARRICCHIMENTO=nessuno` (§8.4).

Con configurazione e dataset invariati, il JSONL prodotto coincide con `valutazione/risultati/2026-12-12_1748_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_k5.jsonl`. La tabella con le osservazioni è il `.md` con lo stesso nome, ed è anche nel §6.

## 8. Change `rag-metadata-enrichment`: filtro per tabelle e testo arricchito (13/12/2026)

Esercizio 2 della Lez. 7, adattato al corpus CREA. Il change ha due modifiche, valutate separatamente rispetto alla baseline del §7, che resta il riferimento:
- **A**: filtro `contiene_tabella`;
- **B**: titoli di direttiva e sezione nel testo inviato all'embedder.

**Controlli preliminari**:
- `git diff a9114eb -- retrieval/valutazione/domande.json` vuoto;
- 65 test superati.

**Comportamento di `qdrant-client` 1.20.1, verificato**:
- `update_collection(metadata=...)` **fonde** le chiavi, sia in `:memory:` sia sul server `v1.20.3`. L'ingestion passa comunque sempre il dizionario completo.
- Gli indici di payload si leggono da `get_collection(...).payload_schema` solo sul server. In `:memory:` non hanno effetto e lo schema resta vuoto.

### 8.1 Modifica A — filtro `contiene_tabella` (nessun nuovo embedding)

**Che cosa cambia**:
- `cerca(..., *, contiene_tabella=None)` e l'opzione CLI `--tabella si|no`. Il filtro si combina con `direttiva` e Qdrant lo applica durante la ricerca vettoriale (`must`).
- Il nuovo argomento si passa solo per nome: i tre parametri del futuro strumento MCP non cambiano.
- Un valore che non sia vero, falso o assente dà l'errore `filtro_non_valido`, prima di calcolare l'embedding.

**Indice**:
- `python -m rag.ingestion --solo-indici` → `Collezione linee_guida_crea: 811 punti, indici di payload: contiene_tabella (bool), direttiva (integer)`.
- Non legge il PDF e non chiama LM Studio: **811 punti prima e dopo**, vettori invariati.

**Valutazione dopo A** (10 domande, k=5, senza filtri):
- File: `valutazione/risultati/2026-12-13_1557_…_k5.jsonl`.
- Confronto con il riferimento del §7: `python -m rag.confronto <2026-12-12_1748…jsonl> <2026-12-13_1557…jsonl>`, salvato in `valutazione/risultati/confronto_baseline_vs_dopo-A.md`.
- Esito: **esecuzioni equivalenti**, cioè stessi ID nelle stesse posizioni per tutte le domande e punteggi entro ±0,002. **Hit@5 62,5%, MRR@5 0,525**, invariati.
- Senza filtro, la Modifica A non cambia il retrieval, come atteso.

**Domanda sulle tabelle** (fuori dal dataset): «Quali alimenti contengono sale nascosto?», con k=5.

| Filtri | Risultati | Tutti rispettano il filtro |
|---|---|---|
| `--tabella si` | 1. `d7-s4-c3` (0,707, contiene la **Tabella 7.1 «Le fonti "nascoste" di sale»** e la 7.2) · 2. `d6-s2-c6` · 3. `d2-s8-c6` (degradata) · 4. `d10-s15-c4` (degradata) · 5. `d12-s13-c9` (degradata) | sì, 5/5 con tabella |
| `--tabella si --direttiva 7` | 1. `d7-s4-c3` (0,707) · 2. `d7-s4-c4` (0,674, degradata: Tabelle 7.2–7.3) | sì; la direttiva 7 ha solo 2 chunk con tabella |
| `--tabella no` | `d7-s5-c3` (0,733), `d7-s1-c1`, `d12-s11-c1`, `d12-s3-c2`, `d7-s12-c1` | sì, nessuno con tabella |

**Commento**:
- **Query 1**: il chunk con la Tabella 7.1 è al 1° posto. Gli altri quattro posti sono riempiti da tabelle che non riguardano il sale, e tre su cinque sono `degradata`.
  - Il filtro restringe l'insieme dei candidati ma non dice nulla su pertinenza o affidabilità: `contiene_tabella` resta un dato strutturale e `qualita_estrazione` va letta a parte.
  - `d7-s4-c2`, il paragrafo che *rimanda* alla Tabella 7.1, ha giustamente `contiene_tabella` falso, perché contiene solo il riferimento e non la tabella.
- **Query 2**: il filtro combinato isola i due soli chunk con tabella della direttiva 7. Il risultato è utile quando si sa già dove cercare.

### 8.2 Modifica B — titoli di direttiva e sezione nel testo indicizzato

**Che cosa cambia**:
- Con `EMBEDDING_ARRICCHIMENTO=titoli`, il testo inviato all'embedder è `search_document: Direttiva 7. Il sale? Meno è meglio\nSezione: 1. Abbiamo bisogno del sale?\n\n<testo del chunk>`.
- Il payload, il testo restituito, il chunking, gli ID citabili e gli UUID non cambiano.
- La domanda non viene arricchita.
- Con `nessuno`, che è il default, il comportamento e l'impronta sono quelli della baseline (`7d79d26127168522`).

**Ingestion** (`EMBEDDING_ARRICCHIMENTO=titoli python -m rag.ingestion`, senza `--ricrea`):
```
Collezione linee_guida_crea (http://localhost:6333): esistente, dimensione 768, distanza coseno, arricchimento titoli, stato completa
Punti: prima 811, scritti 811 (upsert), obsoleti rimossi 0, dopo 811
```
- **811 punti prima e dopo**; la collezione non è stata ricreata.
- Gli UUID di `dati/chunk.jsonl` e gli ID dei punti in Qdrant coincidono con quelli della baseline.
- Il payload è identico a quello della baseline, tranne l'`impronta`: `67ba30d93ae94f39`, uguale su tutti gli 811 punti.
- Metadati della collezione: `arricchimento: titoli`, `stato: completa`.

**Collezione aggiornata a metà**:
- Durante la scrittura la collezione è segnata `stato: in_aggiornamento`. Se l'ingestion si interrompe, la ricerca restituisce l'errore `collezione_in_aggiornamento` finché l'ingestion non viene rieseguita fino in fondo. È verificato con un test che fa fallire l'upsert al secondo lotto.
- La valutazione rifiuta di partire se l'arricchimento configurato è diverso da quello della collezione. Prova reale con la collezione `titoli` e la configurazione `nessuno`: `ERRORE: La collezione linee_guida_crea è indicizzata con arricchimento 'titoli', la configurazione usa 'nessuno'…`.

### 8.3 Valutazione dopo B e confronto con la baseline

**Condizioni**: stesse 10 domande (`domande.json` invariato rispetto ad `a9114eb`), stesso modello, k = 5, nessun filtro, nessuna soglia.
- File della nuova esecuzione: `valutazione/risultati/2026-12-13_1608_…_arr-titoli_k5.jsonl`.
- Confronto: `python -m rag.confronto <2026-12-12_1748…jsonl> <2026-12-13_1608…jsonl>`, salvato in `valutazione/risultati/confronto_baseline_vs_titoli.md`.

| Metrica | Baseline (`nessuno`) | Dopo A | Dopo B (`titoli`) |
|---|---|---|---|
| Hit@5 | 62,5% (5/8) | 62,5% (5/8) | **75,0% (6/8)** |
| MRR@5 | 0,525 | 0,525 | **0,594**: (1/2 + 1 + 1 + 0 + 0 + 1/4 + 1 + 1) / 8 = 4,75 / 8 |
| Punteggio migliore, domande senza risposta | 0,717 · 0,729 | uguale | **0,698 · 0,719** |

| Domanda | Pos. baseline | Pos. `titoli` | Punt. fonte (base → titoli) | Primi 3 con `titoli` | Esito |
|---|---|---|---|---|---|
| sale_massimo | 5 | **2** | 0,740 → 0,746 | d7-s5-c3, d7-s2-c3, d7-s11-c1 | migliorata |
| acqua_giornaliera | 1 | 1 | 0,741 → 0,790 | d4-s1-c1, d4-s5-c5, d4-s5-c1 | invariata |
| porzioni_frutta_verdura | 1 | 1 | 0,801 → 0,816 | d2-s7-c2, d2-s7-c1, d2-s7-c4 | invariata |
| alcol_donna | assente | assente | — | d8-s7-c1, d4-s1-c2, d8-s3-c5 | invariata (mancata) |
| girovita_uomo | assente | assente | — | d11-s10-c11, d10-s28-c2, d10-s28-c12 | invariata (mancata) |
| zuccheri_oms | assente | **4** | — → 0,742 | d6-s4-c1, d6-s10-c5, d6-s1-c2 | migliorata |
| caffe_gravidanza | 1 | 1 | 0,773 → 0,759 | d10-s4-c9, d10-s30-c2, d4-s1-c1 | invariata |
| legumi_bambini | 1 | 1 | 0,788 → 0,773 | d10-s17-c2, d10-s17-c1, d7-s11-c2 | invariata |
| senza_risposta_tiramisu | — | — | migliore 0,717 → 0,698 | d5-s4-c14, d9-s7-c3, d3-s2-c1 | — |
| senza_risposta_prezzo_olio | — | — | migliore 0,729 → 0,719 | d5-s4-c5, d5-s4-c7, d5-s4-c6 | — |

**Migliorate**: `sale_massimo` (dalla 5ª alla 2ª posizione) e `zuccheri_oms` (da assente alla 4ª). **Peggiorate**: nessuna nelle posizioni. **Invariate**: le altre sei. Caffè e legumi restano al 1° posto, con un punteggio un po' più basso (−0,015).

**I tre casi mancati della baseline** (diagnosi con k = 10 e con il filtro per direttiva, fuori dalle metriche):
- **Zuccheri (OMS)**: recuperata. Con i titoli, i primi 10 risultati sono tutti della direttiva 6 «Zuccheri, dolci e bevande zuccherate». La fonte attesa `d6-s2-c4` (p. 92) è 4ª, e `d6-s2-c3`, che contiene la frase sul 10%, è 6ª. Il titolo della direttiva porta la domanda nel capitolo giusto. Dentro il capitolo, però, i punteggi sono quasi uguali (0,738–0,745) e l'ordine tra i chunk resta incerto.
- **Circonferenza vita**: ancora mancata. Il chunk «tuttofare» `d10-s28-c2` (anziani) resta in testa (2°), insieme a `d11-s10-c11` e `d10-s28-c12`. Con il filtro sulla direttiva 1 la fonte `d1-s6-c2` è 4ª (nella baseline `d1-s6-c1` era 2ª). Il titolo «Controlla il peso e mantieniti sempre attivo» è uguale per tutti i chunk della direttiva e riduce le differenze tra di loro. Il problema resta di vocabolario: la domanda dice «giro vita», il testo «circonferenza vita».
- **Alcol (donna)**: ancora mancata, anche con k = 10 e con il filtro sulla direttiva 8. Nella baseline era 10ª senza filtro. La domanda parla di «vino o birra», il testo di «unità alcolica» e della regola 2-1-0. Il titolo «Bevande alcoliche: il meno possibile» non colma questa distanza di vocabolario.

**Altri effetti osservati**:
- **Risultati raggruppati per direttiva**: per 4 domande su 8 (sale, acqua, porzioni, zuccheri) i primi 3 risultati sono tutti della stessa direttiva. Serve quando la direttiva è quella giusta. Riduce la varietà per le domande che toccano più capitoli.
- **Chunk «tuttofare»**: `d10-s28-c2` compare nei primi 5 una volta, contro le due della baseline. Ne esce per gli zuccheri, resta per il girovita.
- **Domande senza risposta**: i loro punteggi migliori scendono (0,698 e 0,719). Il primo pertinente più basso tra le domande trovate sale a 0,742; nella baseline era 0,740 contro 0,729. Il margine cresce da 0,011 a 0,023, ma resta troppo piccolo per una soglia affidabile: le soglie hanno un change dedicato.
- **Limiti della misura**: le domande con risposta sono 8, quindi una domanda in più vale 12,5 punti di Hit@5. Il miglioramento è coerente (nessuna posizione peggiorata), ma è misurato su un dataset piccolo.

### 8.4 Decisione e chiusura della parte della Lez. 7 (13/12/2026)

**Decisione**: `EMBEDDING_ARRICCHIMENTO=titoli` è il **default del progetto**, nel codice (`rag/configurazione.py`) e in `.env.example`. Lo ha scelto l'utente sui risultati del §8.3.
- La collezione locale è già indicizzata con `titoli`: `stato: completa`, 811 punti su 811 con l'impronta `67ba30d93ae94f39`.
- Non è servita una nuova ingestion. Con il nuovo default, la valutazione supera il controllo di coerenza.

**Risultati finali della parte**:

| | Baseline (§7) | Finale (`titoli`) |
|---|---|---|
| Chunk indicizzati | 811 | 811, stessi ID |
| Test automatici | 65 | **78** |
| Hit@5 | 62,5% | **75%** |
| MRR@5 | 0,525 | **0,594** |
| Domande peggiorate per posizione | — | nessuna |

**Come riprodurre la baseline**: `nessuno` resta disponibile.
```bash
EMBEDDING_ARRICCHIMENTO=nessuno python -m rag.ingestion   # upsert, impronta 7d79d26127168522, senza --ricrea
EMBEDDING_ARRICCHIMENTO=nessuno python -m rag.valutazione --k 5
python -m rag.ingestion                                   # per tornare al default titoli
```
Dataset di valutazione e risultati precedenti (§6, §7, §8.1–8.3 e i file in `valutazione/risultati/`) restano invariati.

**Limiti noti**:
- **Dataset piccolo**: le domande con risposta sono 8, quindi una sola domanda vale 12,5 punti di Hit@5. Il miglioramento (+1 domanda trovata, +1 salita) è coerente ma non statisticamente solido. Per confronti più fini servono più domande, in un file separato con una propria baseline (§7).
- **Risultati concentrati per direttiva**: il titolo della direttiva, ripetuto in tutti i suoi chunk, avvicina alla domanda l'intero capitolo.
  - In 4 domande su 8 i primi 3 risultati sono della stessa direttiva.
  - Le domande che toccano più capitoli ricevono meno varietà.
  - Dentro il capitolo i punteggi si comprimono (per gli zuccheri, 0,738–0,745 nei primi 10), quindi l'ordine tra chunk vicini è fragile.
  - Con il filtro per direttiva il caso girovita scende dalla 2ª alla 4ª posizione.
- **Errori di vocabolario non risolti**: girovita («giro vita» contro «circonferenza vita») e alcol («vino o birra» contro «unità alcolica») restano mancati. Sono il punto di partenza per la riscrittura della domanda (Lez. 8).
- **Tabelle degradate**: `contiene_tabella` è un dato strutturale, non un indice di affidabilità. Nella prova del §8.1, 3 risultati su 5 con `--tabella si` hanno `qualita_estrazione: degradata`, con le associazioni tra righe e colonne solo parziali. Chi usa i passaggi, cioè l'agente, deve leggere `qualita_estrazione`. Le Tabelle 9.1–9.3 restano escluse (§2).
- **Score e domande senza risposta**: il margine tra risposte trovate e domande senza risposta sale a 0,023, ancora insufficiente per una soglia fissa. Le soglie hanno un change dedicato.

## 9. Change `rag-mcp-server`: lo strumento MCP `cerca_linee_guida` (13/12/2026)

Contesto: l'allineamento con la parte Agente del 13/12 (Alberto). Proposta, design e spec sono archiviati in `openspec/changes/archive/2026-12-13-rag-mcp-server/`; la spec corrente è `openspec/specs/strumento-mcp-linee-guida/`.
- Server `linee_guida` in `rag/server_mcp.py`: FastMCP 3.4.11, stdio, un solo strumento che riusa `cerca()`.
- Formato del risultato: quello di `cerca()`. Cambiano solo `testo`, accorciato a `RICERCA_TESTO_MAX` caratteri (default 800), e `nota`.
- Contratto: `docs/contratti.md` §1.

### 9.1 Dipendenze separate
- `ricerca` arrivava a PyMuPDF per due strade:
  - tramite `struttura`, per i titoli delle direttive;
  - tramite `indice` → `chunking` → `struttura`, per le costanti del documento.
- I dati fissi del documento ora stanno in `rag/documento.py`, che non importa nulla. `indice` importa `Chunk` solo per le annotazioni di tipo.
- Un test importa il server in un nuovo interprete e verifica che `pymupdf` non sia tra i moduli caricati.
- Valori invariati: con `--solo-analisi`, `dati/chunk.jsonl` è identico byte per byte a prima (811 chunk, impronta `67ba30d93ae94f39`). **Nessuna nuova ingestion.**

### 9.2 La troncatura non toglie le risposte già trovate
- **Peso della troncatura**: 671 chunk su 811 (83%) superano gli 800 caratteri, quindi quasi ogni passaggio viene accorciato.
- **Come si è verificato** (offline, senza servizi né nuove ricerche):
  - per le 8 domande con risposta si sono presi i passaggi pertinenti (direttiva e pagine attese) tra i primi 5 dell'ultima valutazione con `titoli` (`valutazione/risultati/2026-12-13_1608_…_arr-titoli_k5.jsonl`);
  - si è cercato nel loro testo completo (`dati/chunk.jsonl`) il dato della risposta attesa;
  - si è controllato se il dato resta dopo `accorcia(testo, 800)`.

  I termini cercati sono scelti a mano dalla `risposta` del dataset, che non cambia.

| Domanda | Passaggio (posizione) | Lunghezza | Dato cercato | Caratteri | Dopo il taglio a 800 |
|---|---|---|---|---|---|
| sale_massimo | d7-s2-c2 (4) | 1061 | «inferiore a 5g al giorno» | 355–379 | resta |
| sale_massimo | d7-s2-c3 (2) | 612 | «a 5g, come nell’adulto» | 368–390 | resta (non accorciato) |
| acqua_giornaliera | d4-s1-c1 (1) | 1133 | «1.5-2 litri» | 99–110 | resta |
| acqua_giornaliera | d4-s2-c1 (5) | 1145 | «1.5-2 litri» | — | non è nel chunk |
| porzioni_frutta_verdura | d2-s7-c2 (1) | 1121 | «almeno” 5 porzioni» | 468–486 | resta |
| porzioni_frutta_verdura | d2-s7-c1 (2) | 1114 | «almeno 400g» | 607–618 | resta |
| porzioni_frutta_verdura | d2-s7-c4 (3) | 604 | «due di verdura» | 326–340 | resta (non accorciato) |
| zuccheri_oms | d6-s2-c4 (4) | 1134 | «10%» | — | non è nel chunk |
| caffe_gravidanza | d10-s4-c9 (1) | 1141 | «non superare i 2 caffè» | 745–767 | resta, la frase finisce al limite |
| legumi_bambini | d10-s17-c2 (1) | 1003 | «2-4 volte a settimana» | 52–73 | resta |
| legumi_bambini | d10-s17-c1 (2) | 1096 | «2-4 volte a settimana» | 1027–1048 | **tagliato** (ma resta nel c2, 1° posto) |

**Esito: superata.** In tutte le 6 domande la cui fonte è già tra i primi 5, il dato resta in almeno un passaggio pertinente. Il limite resta **800**, come concordato.
- `alcol_donna` e `girovita_uomo` non c'entrano, perché la fonte non è tra i primi 5 (§8.4).
- Per `zuccheri_oms` il passaggio pertinente per pagina non contiene il «10%» nemmeno per intero: è un limite del retrieval, non della troncatura.

**Limite**: il margine è stretto.
- Per il caffè la frase con la risposta si chiude a 767 caratteri. Il testo accorciato termina con «…non superare i 2 caffè al giorno durante la gravidanza…».
- Per i legumi una delle due copie del dato si perde.
- Se l'integrazione mostra risposte incomplete, il primo intervento è alzare `RICERCA_TESTO_MAX` (ad es. 1000), che non richiede di toccare il codice.

### 9.3 Prova reale con un client MCP su stdio (13/12/2026)
**Servizi**:
- Qdrant è il container `projectwork_llm-qdrant-1`. La collezione esistente è coerente: `stato: completa`, `titoli`, 768 dimensioni, 811 punti con l'impronta `67ba30d93ae94f39`. **L'ingestion non è stata ripetuta.**
- LM Studio sull'host, con `text-embedding-nomic-embed-text-v1.5`.

**Client fastmcp**: il server è stato avviato come processo con `python -m rag.server_mcp`, `cwd` `retrieval/`.

| Caso | Esito |
|---|---|
| elenco strumenti | solo `cerca_linee_guida`; schema: `query` stringa obbligatoria, `direttiva` e `k` `integer` o `null`, ciascuno con descrizione |
| «Quante porzioni di frutta e verdura al giorno?» | `ok`, 5 passaggi della direttiva 2 (pagine 39–49), 4 accorciati e dichiarati in `nota` |
| «Quanto sale al giorno?», `direttiva` 7, `k` 3 | `ok`, `d7-s2-c1`, `d7-s2-c2`, `d7-s6-c1`: **stessi id, ordine e campi** di `python -m rag.ricerca … --json` |
| `direttiva` 14 | `errore`, `direttiva_non_valida`, con l'elenco delle 13 direttive e dei titoli |
| `query` «   » | `errore`, `query_vuota` |
| `direttiva` «sette» | errore di protocollo (validazione di pydantic), nessun traceback nel testo |
| `k` 50 | `ok`, 10 passaggi; `nota` riporta «k ridotto da 50 a 10» seguito dall'elenco dei passaggi accorciati |
| `QDRANT_URL=http://localhost:6399` | `errore`, `qdrant_non_raggiungibile` con l'URL; il server risponde anche alla chiamata successiva |
| `RICERCA_TESTO_MAX=abc` | `errore`, `configurazione_non_valida`, che nomina la variabile; il server resta attivo |

**Stdout**: il server è stato avviato a mano e interrogato con JSON-RPC (`initialize` e `tools/call`).
- Su stdout ci sono 2 righe, entrambe messaggi JSON-RPC.
- Su stderr c'è una sola riga per chiamata, quella di `rag.ricerca`. Il logger `mcp` è portato a WARNING, perché aggiungeva «Processing request…».

**Compatibilità con l'agente** (Alberto, `origin/feature/agente` `3aad297`): in un venv temporaneo con `langchain-mcp-adapters==0.3.2`, il server è stato caricato come fa `grafo/strumenti_mcp.py` (`MultiServerMCPClient`, `load_mcp_tools(..., handle_tool_errors=False)`). Il risultato è stato letto con il codice dell'agente: `grafo._come_dati`, `passaggi_citabili`, `grafo/citazioni.py`, `api/schemi.Fonte`.
- Lo strumento risulta caricato con gli argomenti `query`, `direttiva`, `k`.
- `[d7-s2-c1, d7-s2-c2]` sono citazioni verificate e `[d99-s1-c1]` è sconosciuta.
- Le fonti passano la validazione di `Fonte`: `direttiva` vale `7` (intero) e `titolo_direttiva` «Il sale? Meno è meglio».
- Il tipo sbagliato arriva come `_MCPToolExecutionError`, sottoclasse di `ToolException`, che `grafo.esegui_strumento` trasforma in `esito: errore`.

**Limiti**:
- **La prova è su Python 3.13**, il venv del Retrieval. Su Python 3.14 è verificata la sola installazione delle dipendenze, insieme a quelle dell'agente (`python:3.14-slim`, `pip install --dry-run`). L'esecuzione nel container la verifica la parte Agente.
- **Un argomento di tipo sbagliato** non arriva nel formato `esito`/`codice`: lo rifiuta il protocollo, come concordato nel design (D2).
- **Durata**: ogni chiamata dura circa 2,5–3,5 s, quasi tutti spesi nell'embedding della domanda su LM Studio (CPU).

### 9.4 Decisioni e punti aperti
**Decisioni approvate dall'utente il 13/12**:
- `rag/documento.py` taglia entrambe le catene di import verso PyMuPDF.
- La configurazione si legge a ogni chiamata, quindi una variabile sbagliata non impedisce l'avvio del server.
- I tipi li valida lo schema MCP.
- Si tengono tutti i campi di `cerca()`, per avere un solo formato.
- `RICERCA_TESTO_MAX=800`, verificato al §9.2.

**Test automatici**: 94 (erano 78). I 16 nuovi sono:
- 14 in `tests/test_server_mcp.py`: troncatura, nota, errori, schema con il client MCP in memoria, assenza di PyMuPDF;
- 2 casi in `tests/test_configurazione.py`.

**Punti aperti**, da risolvere con gli altri:
- **Porta 6333 pubblicata dal compose**, necessaria per l'ingestion dall'host (`retrieval/README.md`). Va concordata con Brandon.
- **Esecuzione del server su Python 3.14** nel container dell'agente: la verifica la parte Agente.
- **Stack**: PyMuPDF (Retrieval) e fpdf2 (Agente) vanno proposte al gruppo nello stesso messaggio.

Soglie e `affidabilita` restano fuori, nel change dedicato. Non sono stati introdotti riscrittura, decomposizione, RRF né reranking.

### 9.5 Integrazione nel sistema completo (14/12/2026, prove della parte Agente)
Alberto ha integrato il server nell'agente (`feature/agente-retrieval`, poi `feature/integrazione`).
- **Voce in `agente/config/mcp_server.json`**: `"cwd": "../retrieval"`, relativo ad `agente/`. Vale sia in locale sia nel container (`/app/retrieval`). Il contratto 1 è aggiornato solo in questo punto.
- **Python 3.14 nel container**: il server gira e l'agente parte con 5 strumenti, compreso `cerca_linee_guida`. Il punto aperto del §9.4 è chiuso.
- **Porta 6333**: il compose la pubblica. Seguendo `retrieval/README.md` su una copia pulita, l'ingestion dall'host ha scritto 811 punti e creato la collezione come previsto. Anche questo punto aperto è chiuso.
- **Dal sistema intero, passando dal backend**:
  - «Quante porzioni di frutta e verdura al giorno?» ha 3 citazioni verificate (`d2-s7-c2`, `d2-s7-c1`, `d2-s1-c1`), con `direttiva` e `titolo_direttiva` nelle fonti;
  - nell'esempio della specifica (biscotti e dolci) il modello ha usato da solo il filtro `direttiva: 6`, e le frasi citate sono fedeli al testo.

**Dati per il change sulle soglie** (domande intere, k = 3):

| Domanda | Risposta nel corpus | Punteggio migliore |
|---|---|---|
| carne coltivata in laboratorio | no: non compare in nessuno degli 811 chunk | 0,701 (`d5-s4-c14`) |
| digiuno intermittente | sì: direttiva 11, sezione 6, pp. 192–193 | 0,732 (`d11-s10-c9`) |

- Lo scarto è di 0,03, in linea con il margine di 0,023 del §8.3: una soglia fissa non separa i due casi.
- Oggi l'agente si astiene comunque: dice che le linee guida non parlano della carne coltivata e cita un passaggio come «correlato». Quando arriverà `affidabilita`, il prompt dell'agente dice già di segnalare i passaggi di affidabilità `media` come da verificare.
- **Il digiuno non è una domanda senza risposta**: le linee guida ne parlano (direttiva 11, «6. È consigliabile il digiuno prolungato per dimagrire?»). Il caso di prova «senza evidenze» dell'agente ora usa la carne coltivata. Il dataset `domande.json` non usa il digiuno, quindi non cambia.

## 10. Change `rag-advanced-retrieval`: riscrittura, fusione RRF e reranking (14/12/2026)

Contesto: esercizio 3 della Lez. 8 (p. 25), confrontare riscrittura e scomposizione della domanda e reranking sulle stesse domande. Proposta, design e spec sono archiviati in `openspec/changes/archive/2026-12-15-rag-advanced-retrieval/`; la spec corrente è `openspec/specs/ricerca-avanzata-linee-guida/`.

### 10.1 Decisioni
- **Quattro modalità** scelte dalla configurazione del server con `RICERCA_MODALITA`, non dallo strumento (Lez. 8 p. 19):
  - `base`: ricerca vettoriale, il comportamento dei §7–9;
  - `riscrittura`: il modello generativo propone fino a 2 query in più; la domanda originale resta la prima. Una ricerca per query (15 candidati ciascuna) e fusione con **RRF** (Σ 1/(60 + rango));
  - `reranking`: il modello riordina fino a 10 candidati (testo accorciato a 800 caratteri) e restituisce solo gli id pertinenti. **Una lista vuota è un'astensione** (`nessun_risultato`);
  - `entrambe`: riscrittura, fusione, poi reranking.
- **Modello generativo**: `google/gemma-4-e4b` su LM Studio, lo stesso dell'agente. Output vincolato da schema JSON (`strict`), temperatura 0, `reasoning_effort=none`, nessun nuovo tentativo, `max_tokens` fisso per fase (200 per la riscrittura, 300 per il reranking).
- **Il modello non è mai un punto di rottura**: timeout, errore o JSON non valido portano a un **ripiego** dichiarato nella `nota` (sola domanda originale, oppure ordine della ricerca). Verso l'agente l'esito resta `ok`.
- **Contratto 1**: solo campi aggiunti (`modalita`, `query_usate`, `punteggio_rrf`); firma e schema dello strumento identici in tutte le modalità (verificato con `tools/list`, §10.2).
- **Default: `base`**. La scelta della modalità per il sistema integrato si fa con l'Agente (§10.6).

### 10.2 Prova reale sul server MCP (7.2)
Server avviato con `python -m rag.server_mcp` (stdio) e interrogato con `fastmcp.Client`; domanda del girovita, k = 5.

| Caso | Esito |
|---|---|
| `riscrittura` | `ok`; query aggiunte «giro vita uomini», «misura girovita rischio»; 40 candidati; fonte attesa non tra i primi 5 |
| `entrambe` | `ok`; il reranker tiene 2 passaggi, **`d1-s6-c2` (dir. 1, p. 26, la fonte attesa) al 1° posto**; riscrittura 10 s, reranking 21 s |
| schema in `base`, `riscrittura`, `entrambe` | identico |
| stdout (JSON-RPC grezzo, `entrambe`) | solo messaggi JSON-RPC; una riga di log per ricerca su stderr |
| `RICERCA_LLM_BASE_URL=http://localhost:1/v1` | `ok` senza `codice`; nota con i due ripieghi (motivo `errore`, circa 4 s ciascuno); stessi id di `base` |
| `RICERCA_LLM_MODELLO=modello-inesistente` | **nessun errore**: LM Studio risponde con un modello caricato (`model: google/gemma-4-e4b` nella risposta), quindi nessun ripiego (limite, §10.5) |

### 10.3 Confronto delle quattro modalità (7.3)
**Condizioni**: collezione del §8.4 (811 punti, impronta `67ba30d93ae94f39`, `titoli`), k = 5, nessun filtro, nessuna soglia. Domande: le 10 di `domande.json` (invariato) più le 3 composte di `valutazione/domande_composte.json`, ciascuna con due fonti in direttive diverse fissate sul PDF **prima** di qualsiasi ricerca. LM Studio su CPU con l'embedding e `gemma-4-e4b`.

**Non regressione** (7.1): `--modalita base --domande valutazione/domande.json` è equivalente alla baseline `2026-12-13_1608_…_arr-titoli_k5.jsonl` (stessi id nelle stesse posizioni).

**Come riprodurre** (da `retrieval/`):
```bash
python -m rag.valutazione --k 5 --modalita tutte
# quattro JSONL ..._mod-<modalita>_k5.jsonl e valutazione/risultati/confronto_modalita_<data>.md
python -m rag.confronto A.jsonl B.jsonl C.jsonl ...   # stesso confronto su file già scritti
```
Risultati: `valutazione/risultati/2026-12-14_1436_…_mod-*_k5.jsonl` e `confronto_modalita_2026-12-14_1436.md`.

| Metrica | base | riscrittura | reranking | entrambe |
|---|---|---|---|---|
| Hit@5 (8 domande semplici) | 75,0% | 75,0% | 75,0% | **100%** |
| MRR@5 | 0,594 | 0,656 | 0,750 | **0,917** |
| Copertura composte (fonti) | 1 su 6 | 1 su 6 | 2 su 6 | 2 su 6 |
| Liste vuote corrette (2 senza risposta) | 0 | 0 | 0 | 0 |
| Liste vuote errate | 0 | 0 | 0 | 0 |
| Chiamate al modello | 0 | 13 | 13 | 26 |
| Latenza media per ricerca | 2,3 s | 20,3 s | 34,3 s | 44,1 s |
| Latenza massima | 2,5 s | 38,1 s | 75,6 s | 91,2 s |
| Ripieghi | 0 | riscrittura 4 | reranking 1 | riscrittura 4, reranking 1 |
| Passaggi restituiti (media) | 5 | 5 | 2,8 | 2,6 |

| Domanda | base | riscrittura | reranking | entrambe |
|---|---|---|---|---|
| sale_massimo | 2 | 1 | 1 | 1 |
| acqua_giornaliera | 1 | 1 | 1 | 1 |
| porzioni_frutta_verdura | 1 | 1 | 1 | 1 |
| alcol_donna | assente | **4** | assente | **3** |
| girovita_uomo | assente | assente | assente | **1** |
| zuccheri_oms | 4 | assente | **1** | **1** |
| caffe_gravidanza | 1 | 1 | 1 | 1 |
| legumi_bambini | 1 | 1 | 1 | 1 |
| composta_legumi_pesce | 0 su 2 | 0 su 2 | 0 su 2 | 0 su 2 |
| composta_gravidanza_alcol_zuccheri | 0 su 2 | 0 su 2 | 1 su 2 | 1 su 2 |
| composta_avanzi_frutta | 1 su 2 | 1 su 2 | 1 su 2 | 1 su 2 |

Rispetto a `base`: **riscrittura** migliora sale e alcol, peggiora zuccheri; **reranking** migliora sale, zuccheri e la composta sulla gravidanza, nessuna peggiorata; **entrambe** migliora sale, alcol, girovita, zuccheri e la composta sulla gravidanza, **nessuna peggiorata**.

### 10.4 Casi commentati
- **Girovita** (errore di vocabolario, §8.4): la riscrittura aggiunge «giro vita uomini» e «misura girovita rischio», ma le query restano nel vocabolario della domanda e la fusione porta in alto `d1-s8-c1` (obesità a mela, p. 27–28), non la fonte. Nei candidati fusi però c'è `d1-s6-c2` «Circonferenza vita» (p. 26), e il reranker la mette al **1° posto**, tenendo solo 2 passaggi. Il reranking da solo non basta: senza le query aggiuntive la fonte non è tra i 15 candidati e il reranker tiene il solo `d1-s9-c2`. **Serve la combinazione.** Stesso risultato nella prova del §10.2: con temperatura 0, su questa domanda l'esito si è ripetuto.
- **Alcol** (errore di vocabolario): la query «bevande alcoliche quantità donne» porta tutti i primi 5 nella direttiva 8 e la fonte (`d8-s2-c2`, p. 111) al 4° posto; in `entrambe` è 3ª su 3. Il solo reranking non la trova, perché non è tra i candidati della domanda originale.
- **Zuccheri (OMS)**: con la riscrittura la fonte `d6-s2-c4` esce dai primi 5. Le query aggiunte, più generiche, premiano i chunk introduttivi della direttiva 6 (`d6-s1-*`) che compaiono in più liste e salgono con l'RRF. Il reranker la riporta al 1° posto: legge il testo e riconosce il passaggio sul limite dell'OMS.
- **Composte**: la scomposizione aiuta poco.
  - *Legumi e pesce*: 0 su 2 in tutte le modalità. Le query «sostituire carne legumi» e «consumo pesce frequenza» sono sensate, ma i risultati finiscono su direttive vicine (9, 10, 13).
  - *Gravidanza, alcol e zuccheri*: la riscrittura va in ripiego (§10.5) e la domanda resta intera. Il reranker tiene **un solo passaggio** (`d6-s1-c1`, zuccheri, p. 91) e perde la parte sull'alcol.
  - *Avanzi e frutta*: la parte sugli avanzi è sempre coperta (dir. 12); quella sulla frutta di stagione (dir. 2, p. 39) mai.
- **Domande senza risposta**: **il reranker non si è mai astenuto.** Sul prezzo dell'olio tiene 2 passaggi «correlati» (`d9-s4-c7`, `d10-s28-c12`); sul tiramisù va in ripiego e restituisce l'ordine della ricerca. Il segnale di astensione atteso dalla proposta non si è visto su queste 2 domande.

### 10.5 Limiti
- **Il ragionamento non si spegne sempre.** In 4 domande su 13 (caffè in gravidanza, tiramisù, prezzo dell'olio, composta sulla gravidanza) `gemma-4-e4b` inizia un «Thinking Process» anche con `reasoning_effort=none`. Spende i 200 token nel ragionamento e lascia il contenuto vuoto (`finish_reason: length`, motivo `json_non_valido`, circa 35 s). Le stesse 4 domande falliscono in `riscrittura` ed `entrambe`, quindi il fenomeno è **sistematico**, non casuale. Prove fatte sulla domanda del caffè:
  - senza `reasoning_effort`, con `low` e con `chat_template_kwargs.enable_thinking=false`: stesso esito;
  - con `max_tokens=1024`: il caffè riesce in **68 s** (contro 10 s); il tiramisù dura **122 s**, oltre il timeout di 120 s, e restituisce comunque una lista vuota di query.

  **Decisione**: il codice non cambia. Alzare il limite raddoppia o triplica la latenza senza togliere i ripieghi; il ripiego (sola domanda originale) è il comportamento previsto. Il reranking ha un caso analogo (tiramisù, 53–73 s).
- **Latenza su CPU**: da 2,3 s a 44 s in media per ricerca in `entrambe`, fino a 91 s. L'agente usa lo stesso modello in LM Studio, quindi le chiamate si mettono in coda con le sue: un turno con 2 ricerche può superare i 2 minuti.
- **Liste corte**: il reranker restituisce 2–3 passaggi in media. Questo alza MRR e Hit@5, perché premia la precisione. Ma con una domanda composta può lasciare scoperta una delle due parti (gravidanza: un solo passaggio).
- **Nessuna astensione osservata**: 0 liste vuote corrette su 2. Le soglie sullo score restano necessarie (change dedicato).
- **Nome del modello non verificato**: con un nome inesistente LM Studio risponde con un modello caricato, senza errore. Un errore di battitura in `RICERCA_LLM_MODELLO` non viene segnalato.
- **Non determinismo**: temperatura 0 e output vincolato rendono gli esiti ripetibili nelle prove fatte (stesse query in `riscrittura` ed `entrambe`, stesso esito sul girovita nel §10.2 e nel §10.3). Non è però garantito al variare della versione di LM Studio o del modello.
- **Dataset piccolo**: 8 domande semplici (una vale 12,5 punti di Hit@5), 3 composte e 2 senza risposta. Il miglioramento di `entrambe` è coerente (5 migliorate, nessuna peggiorata), ma non statisticamente solido.

### 10.6 Raccomandazione e punti aperti
- **Qualità**: `entrambe` è la configurazione migliore (Hit@5 100%, MRR@5 0,917, nessuna domanda peggiorata) ed è l'unica che risolve tutti e due gli errori di vocabolario del §8.4.
- **Costo**: su CPU porta la ricerca da circa 2 s a circa 45 s in media.
- **Proposta per l'integrazione**: lasciare `RICERCA_MODALITA=base` nel compose per i casi di prova e per la verifica dell'avvio, e attivare `entrambe` solo dove la latenza è accettabile (GPU, oppure la dimostrazione del confronto). **La scelta si fa con l'Agente** (Alberto). Il turno completo dell'agente con `entrambe` è stato misurato il 15/12: circa +35 s per ricerca, +10–15% sul turno (`docs/rag-agente.md` §1.4).
- **Possibile miglioramento, non fatto**: abbassare `max_tokens` della riscrittura (ad es. 80) farebbe fallire prima le chiamate che iniziano a ragionare (circa 15 s invece di 35 s), lasciando spazio alle risposte riuscite (20–40 token). Va misurato con un nuovo confronto.

**Test automatici**: 190 (erano 94). I nuovi coprono configurazione, client generativo, fasi avanzate (riscrittura, RRF, reranking, nota), integrazione nella ricerca e nel server MCP, e valutazione e confronto per modalità; tutti con modello e servizi finti.

## 11. Change `rag-soglie-affidabilita`: soglie sullo score e affidabilità (15/12/2026)

Proposta, design e spec sono archiviati in `openspec/changes/archive/2026-12-15-rag-soglie-affidabilita/`; la spec corrente è `openspec/specs/soglie-affidabilita-linee-guida/`.

Obiettivo (Lez. 8, esercizio 4): escludere i passaggi poco simili alla domanda, dichiarare una lista vuota quando non resta nulla e segnare come `media` i passaggi da verificare sulla fonte. Prima di questo change la ricerca restituiva sempre k passaggi, e il reranker non si è mai astenuto (§10.4).

Come funziona (design D1–D5):
- **due soglie** sulla similarità coseno (`punteggio`): `RICERCA_SOGLIA_BASSA` e `RICERCA_SOGLIA_ALTA`, numeri con il punto tra 0 e 1, con la bassa non maggiore della alta;
- **un solo punto di applicazione**, in `cerca_con_traccia()`, dopo la fusione RRF e prima del reranking, uguale in tutte le modalità. Il reranker riceve solo i candidati ammessi e non viene chiamato se non resta nulla;
- sotto la bassa il passaggio è **escluso**. Se non resta nulla, l'esito è `nessun_risultato` con il messaggio «Nessun passaggio raggiunge la soglia di pertinenza (0.70): le linee guida non offrono evidenze sufficienti per questa domanda.», senza `codice`;
- ogni passaggio restituito ha `affidabilita` `alta` (punteggio ≥ alta) o `media`. La `nota` elenca gli id `media` dopo la riduzione di k e i ripieghi, e prima di troncatura ed estrazione degradata;
- con **0 e 0** il comportamento è quello di prima (tutti i passaggi, tutti `alta`): è anche il **rollback**, senza toccare il codice.

### 11.1 Criterio di calibrazione (D6, fissato prima dei dati nuovi)
- **Dati**: una valutazione `base`, k = 5, **soglie a 0**, sui tre file di domande (`domande.json`, `domande_composte.json`, `domande_soglie.json`).
- **Griglia**: da 0,60 a 0,80 con passo 0,01.
- **Soglia bassa**: il valore più alto che **non fa perdere nessuna fonte attesa già trovata** nei primi k. Una domanda con risposta ma senza fonte nei primi k (alcol) non vincola: la lista vuota è un'astensione corretta, contata a parte come «lista vuota con risposta nel corpus».
- **Soglia alta**: il valore più basso **maggiore del punteggio migliore di ogni domanda senza risposta**, così nessun passaggio di una domanda senza risposta è `alta`; almeno uguale alla bassa.

In una frase, per la lavagna: *«non perdere mai una fonte trovata; non chiamare mai alta un passaggio di una domanda senza risposta»*.

**Domande nuove** (`retrieval/valutazione/domande_soglie.json`, commit `7e65da7`, scritto **prima** di qualsiasi ricerca):
- 6 domande **senza risposta**: carne coltivata (la stessa del caso di prova dell'agente), insetti, kombucha, spirulina, microplastiche, avocado. Per ognuna la `nota` del file riporta i termini cercati negli 811 chunk di `dati/chunk.jsonl` (0 occorrenze);
- il **digiuno** (dir. 11, pp. 192–193, verificato sul testo dei chunk `d11-s10-c1…c12`);
- **girovita** e **zuccheri OMS** con `direttiva_filtro` 1 e 6, le stesse domande e fonti di `domande.json`, per misurare i punteggi con il filtro come li usa l'agente.

Con le 2 domande senza risposta di `domande.json` (tiramisù, olio) sono **8 senza risposta** e **14 con risposta**, di cui 10 con la fonte nei primi 5.

### 11.2 Raccolta dei dati e tabella di calibrazione
Comandi, da `retrieval/`:
```
# soglie a 0
RICERCA_SOGLIA_BASSA=0 RICERCA_SOGLIA_ALTA=0 python -m rag.valutazione --k 5 --modalita base \
    --domande valutazione/domande.json valutazione/domande_composte.json valutazione/domande_soglie.json
python -m rag.calibrazione valutazione/risultati/2026-12-15_0939_…_mod-base_k5.jsonl
```
- Risultati senza soglie: `valutazione/risultati/2026-12-15_0939_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-base_k5.{jsonl,md}`.
- **Non regressione**: sulle 13 domande di `domande.json` e `domande_composte.json`, `python -m rag.confronto` dichiara le esecuzioni **equivalenti** a `2026-12-14_1436_…_mod-base_k5.jsonl` (§10.3).
- Tabella: `valutazione/risultati/calibrazione_2026-12-15.md`, riportata qui.

**Soglia bassa**

| Soglia bassa | Fonti perse | Liste vuote corrette | Liste vuote con risposta nel corpus |
|---|---|---|---|
| 0.67 | 0 | 1 su 8 | 0 |
| 0.68 | 0 | 1 su 8 | 0 |
| 0.69 | 0 | 1 su 8 | 1 |
| **0.70** | 0 | 2 su 8 | 1 |
| 0.71 | 1 | 4 su 8 | 1 |
| 0.72 | 1 | 6 su 8 | 2 |
| 0.73 | 2 | 6 su 8 | 5 |

Vincolo: il **girovita con filtro sulla direttiva 1**, fonte `d1-s6-c2` «Circonferenza vita» (p. 26) al 4° posto con **0,706**. A 0,71 si perde.

**Soglia alta** (fonti trovate con la bassa 0,70)

| Soglia alta | Domande senza risposta con passaggi `alta` | Fonti attese `alta` | Fonti attese `media` |
|---|---|---|---|
| 0.73 | 2 | 8 | 2 |
| 0.74 | 1 | 8 | 2 |
| 0.75 | 1 | 5 | 5 |
| **0.76** | 0 | 3 | 7 |
| 0.77 | 0 | 3 | 7 |
| 0.78 | 0 | 2 | 8 |
| 0.79 | 0 | 2 | 8 |

Vincolo: gli **insetti**, punteggio migliore **0,751**. Anche le microplastiche (0,736) superano la previsione.

### 11.3 Valori scelti e confronto con la previsione
**Scelti: bassa 0,70, alta 0,76**, default in `rag/configurazione.py` (`SOGLIA_BASSA_DEFAULT`, `SOGLIA_ALTA_DEFAULT`) e in `.env.example`.

| | Previsione (design D6, dati del 14/12) | Calibrazione (15/12) |
|---|---|---|
| bassa | 0,70, vincolata dal girovita filtrato (0,709, da rimisurare) | **0,70**, girovita filtrato rimisurato a 0,706 |
| alta | 0,72, sopra lo 0,719 dell'olio | **0,76**, sopra lo 0,751 degli insetti |

La alta differisce dalla previsione perché le domande nuove senza risposta hanno punteggi più alti di quelle note: insetti 0,751, microplastiche 0,736. Il costo, scritto nella tabella, è che **7 fonti trovate su 10 finiscono in `media`**; restano `alta` solo acqua, porzioni e legumi. Con 0,74 le fonti `alta` sarebbero 8, ma un passaggio degli insetti sarebbe `alta`: il criterio, fissato prima, dice 0,76, e si adotta quello.

### 11.4 Effetto con e senza soglie
Stesse domande e stessa collezione; con le soglie: `valutazione/risultati/2026-12-15_0942_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-base_soglie-0.70-0.76_k5.{jsonl,md}`.

| | Soglie 0 e 0 | Soglie 0,70 e 0,76 |
|---|---|---|
| fonte attesa nei primi 5 (domande semplici e filtrate) | 9 su 11 | 9 su 11 (nessuna persa) |
| copertura delle composte | 1 su 6 | 1 su 6 |
| liste vuote corrette (8 senza risposta) | 0 su 8 | **2 su 8** (tiramisù 0,698, avocado 0,659) |
| liste vuote con risposta nel corpus | 0 | 1 (alcol, 0,686: la fonte non era nei primi 5 nemmeno senza soglie) |
| passaggi restituiti (22 domande × 5) | 110, tutti `alta` | 83: 13 `alta`, 70 `media` (27 esclusi) |

Esiti **uguali alla previsione della calibrazione**: nessuna fonte persa, 3 fonti `alta` e 7 `media`, 2 liste vuote corrette, 1 lista vuota con risposta nel corpus.

Le altre 6 domande senza risposta (olio, carne coltivata, insetti, kombucha, spirulina, microplastiche) restano sopra la bassa: arrivano all'agente con passaggi **tutti `media`** e la nota che invita a verificarli. L'astensione in questi casi dipende ancora dal prompt dell'agente e dalle parole che usa nella ricerca (§11.6).

### 11.5 Prova reale dello strumento su stdio (15/12/2026)
Server avviato come processo, `python -m rag.server_mcp` con `cwd` `retrieval/`, **senza variabili di soglia** (valgono i default 0,70 / 0,76), client `fastmcp.Client` con `StdioTransport`. Servizi: Qdrant (`projectwork_llm-qdrant-1`, 811 punti) e LM Studio con `text-embedding-nomic-embed-text-v1.5`.

| Domanda | Esito | Passaggi | Nota |
|---|---|---|---|
| elenco strumenti | solo `cerca_linee_guida`, parametri `query`, `direttiva`, `k` (schema invariato) | — | — |
| «Qual è la ricetta del tiramisù?» | `nessun_risultato`, **nessun `codice`**, messaggio con «(0.70)» | 0 (5 candidati, `esclusi_soglia=5` nel log) | null |
| «Quanto costa un litro di olio extravergine?» | `ok` | 5, **tutti `media`**: `d5-s4-c7` 0,721, `d5-s4-c5` 0,716, `d5-s4-c6` 0,707, `d9-s4-c7` 0,706, `d5-s18-c4` 0,706 | prima «Affidabilità media (punteggio sotto 0.76, da verificare sulla fonte)…», poi troncatura ed estrazione degradata |
| «Quante porzioni di frutta e verdura al giorno?» | `ok` | 5, **tutti `alta`**: da `d2-s7-c2` 0,816 a `d2-s12-c1` 0,789 | solo la troncatura |

- La riga di log su stderr riporta `esclusi_soglia`, `soglia_bassa=0.70` e `soglia_alta=0.76`.
- Durata: 2,6–3,1 s per chiamata, come nel §9.3 (quasi tutta nell'embedding).
- La domanda sull'olio della prova è formulata in modo diverso da quella di `domande.json` («…in media… d'oliva», 3 passaggi): i passaggi ammessi cambiano con le parole, ma restano tutti `media`.

### 11.6 Prova dal lato dell'agente (15/12/2026)
Venv dell'agente (`agente/.venv`, Python 3.14.7, requisiti di `agente/` e `retrieval/`), dalla cartella `agente/` con `LLM_MODELLO=google/gemma-4-e4b`: `python -m grafo.prova "domanda"`, **senza modificare il codice dell'agente** e senza variabili di soglia (default 0,70 / 0,76). I tre server MCP (`prodotti`, `scheda`, `linee_guida`) partono su stdio; il catalogo non c'è su questo PC, ma nessuna delle due domande usa gli strumenti dei prodotti.

| Domanda | Chiamata dell'agente | Esito dello strumento | Risposta | Controlli a fine turno |
|---|---|---|---|---|
| «Cosa dicono le linee guida CREA sulla carne coltivata in laboratorio?» | `cerca_linee_guida(query="carne coltivata in laboratorio")` | `nessun_risultato`: 5 candidati, `esclusi_soglia=5` (migliore `d13-s2-c3` 0,682) | **astensione**: «Le linee guida CREA non offrono evidenze specifiche riguardo alla carne coltivata in laboratorio.» | citazioni verificate 0, sconosciute 0, ricerche 1 |
| «Quante porzioni di frutta e verdura al giorno consigliano le linee guida?» | `cerca_linee_guida(query="porzioni di frutta e verdura al giorno", direttiva="2")` | `ok`, 5 passaggi **tutti `alta`** (da `d2-s7-c2` 0,781 a `d2-s1-c2` 0,773) | 5 porzioni al giorno e almeno 400 g, con citazioni `[d2-s7-c2]`, `[d2-s7-c1]`, `[d2-s1-c2]` | citazioni **verificate 3**, sconosciute 0; valori verificati 1 |

- **Nessun errore** in nessuno dei due turni; la riga di log di `rag.ricerca` riporta `esclusi_soglia`, `soglia_bassa=0.70` e `soglia_alta=0.76` anche nel container dell'agente (stderr del server stdio).
- **La lista vuota arriva dalla query dell'agente, non dalla domanda**: l'agente cerca «carne coltivata in laboratorio» (migliore 0,682, sotto la bassa), mentre la domanda intera della valutazione arriva a 0,701 (`d5-s4-c14`) e passerebbe con un passaggio `media`. L'astensione qui è merito della soglia, ma con altre parole il caso torna nel limite del §11.7 («il punteggio non separa le domande»).
- Nessun passaggio `media` in queste due prove. Il comportamento dell'agente davanti a passaggi da verificare si è visto il 15/12 in una prova successiva, con la domanda composta su legumi e pesce in modalità `entrambe`: l'agente riporta nella risposta che due passaggi hanno «affidabilità media» e vanno verificati (`docs/rag-agente.md` §1.4). Va ancora provato nei casi di prova dell'agente, ad es. con olio, insetti o microplastiche.
- Durata del turno: 4 min 18 s (carne) e 4 min 55 s (porzioni), quasi tutta nel modello (router e due passi, fino a 144 s per la risposta finale); lo strumento 3,4 s.
- Il filtro `direttiva` arriva come stringa `"2"` dall'agente ed è convertita in intero dallo strumento (`"direttiva": 2` nella riga di `rag.ricerca`).

### 11.7 Limiti
- **Poche domande**: 8 senza risposta e 10 fonti trovate. Una domanda nuova può spostare le soglie: le domande del 15/12 hanno spostato la alta da 0,72 a 0,76. Il criterio a vincoli è scritto prima dei dati, ma i valori restano adattati a questo campione.
- **Il punteggio non separa le domande**: 6 domande senza risposta su 8 superano la bassa (fino a 0,751), mentre il girovita filtrato, con risposta, ha la fonte a 0,706. La soglia toglie solo i casi netti; per gli altri l'astensione resta affidata all'agente, aiutata dall'affidabilità `media`.
- **Molte fonti corrette in `media`**: 7 su 10. Se l'agente segnala sempre «da verificare», l'avviso perde valore. È il costo dichiarato del criterio (§11.3).
- **Dipendenza da modello, prefissi e arricchimento**: le soglie valgono per `text-embedding-nomic-embed-text-v1.5` con i prefissi `search_document:`/`search_query:` e l'arricchimento `titoli` (§8.4). Chi cambia uno di questi rifà la valutazione con le soglie a 0 e `python -m rag.calibrazione` (README e `.env.example` lo dicono).
- **Modalità avanzate non calibrate**: le soglie restano attive anche in `riscrittura`, `reranking` ed `entrambe`, ma i punteggi lì sono diversi (§10, ad es. l'alcol a 0,850 con le query riscritte). Il compose resta in `base`.
- **Lista vuota con risposta nel corpus**: l'alcol (dir. 8) ha punteggio migliore 0,686 e riceve una lista vuota. Senza soglie la fonte non era comunque nei primi 5 (errore di vocabolario, §8.4); con la lista vuota l'agente si astiene invece di rispondere con passaggi sbagliati, che è l'errore meno grave (Spec §4.5).

**Test automatici**: 230 (erano 190). I nuovi coprono configurazione delle soglie, esclusione e lista vuota, affidabilità e nota, reranker con i soli candidati ammessi, strumento MCP, domande della calibrazione, valutazione con soglie e filtro e il comando di calibrazione; tutti con modello e servizi finti.
