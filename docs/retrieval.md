# Documenti e retrieval — diario, scelte ed evidenze

Parte Retrieval (`retrieval/`). Change OpenSpec: `openspec/changes/rag-ingestion-baseline/` (proposal, design, spec, task).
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
