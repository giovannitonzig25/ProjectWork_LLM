# Design

## Context

Il punto di partenza è la pipeline del change archiviato `rag-ingestion-baseline`, in `retrieval/rag/`. Per le motivazioni vedi `proposal.md` (Why); i requisiti sono nelle delta spec di questo change.

Gli elementi esistenti su cui si innesta il change:
- **Payload**: contiene già `contiene_tabella` (73 chunk su 811 sono veri) e `qualita_estrazione`. La Modifica A non tocca il parser né i payload.
- **Testo inviato all'embedder**: `ingestion.indicizza()` passa a `embedding.embed_documenti()` i testi `c.testo`, a cui viene aggiunto il prefisso `search_document: `.
- **Impronta** (`chunking.calcola_impronta`): hash di PDF, versione del parser, esclusioni e chunking. È salvata nel payload di ogni punto. Dopo l'upsert, `rimuovi_obsoleti()` elimina i punti con un'impronta diversa.
- **Metadati della collezione** (`indice.metadati_attesi`): modello, dimensione, prefissi, documento e versione. `verifica_compatibilita()` ferma l'ingestion se cambia uno dei campi in `CAMPI_COMPATIBILITA`.
- **Indice di payload**: oggi esiste solo quello su `direttiva`, creato da `_indice_direttiva()` dentro `prepara_collezione()`.
- **Ricerca**: `ricerca.cerca(query, direttiva=None, k=None, *, config, embed, client)` costruisce un `models.Filter` passato a `query_points`.
- **Librerie**: `qdrant-client` 1.20.1 (server `v1.20.3`) offre `update_collection(..., metadata=...)`.

## Goals / Non-Goals

**Goals:**
- Due modifiche separate, ciascuna con il proprio test e il proprio commit, come chiede l'esercizio 2 della Lez. 7.
- Le due configurazioni (baseline e testo arricchito) si riproducono cambiando una sola variabile d'ambiente.
- Ogni esecuzione della valutazione dice con quale configurazione della collezione è stata ottenuta.

**Non-Goals:**
- Arricchire la domanda: la query resta quella originale, con `search_query: `.
- Metriche oltre Hit@k e MRR@k nel confronto, o dipendenze nuove per calcolarle.
- Cambiare il contratto 1 (`docs/contratti.md`) o lo schema MCP.

## Decisions

### D1. Filtro `contiene_tabella`: argomento per nome, fuori dallo schema MCP
- La firma diventa `cerca(query, direttiva=None, k=None, *, contiene_tabella=None, config=..., embed=..., client=...)`. I tre parametri concordati restano gli stessi: il futuro strumento MCP non espone il filtro.
- **Validazione**: sono ammessi solo `None`, `True` e `False`. Qualsiasi altro valore restituisce l'errore `filtro_non_valido` prima di calcolare l'embedding.
- **Filtro in Qdrant**: si costruisce una lista di condizioni `must`, che comprende `direttiva` e/o `contiene_tabella`. Se la lista è vuota, `query_filter=None`, cioè la chiamata attuale: per questo il comportamento senza filtri resta identico.
- **CLI**: l'opzione è `--tabella {si,no}` e la stampa leggibile segnala già «— tabella». Il messaggio `nessun_risultato` nomina i filtri attivi.
- Il campo non modifica né punteggio né ordine (spec: «Tabella non significa affidabilità»).
- *Alternativa scartata*: filtrare in Python i risultati già restituiti. Darebbe meno di k passaggi e viola la Lez. 7.
- *Alternativa scartata*: un parametro generico `filtri: dict`. È più flessibile, ma più difficile da validare e da spiegare.

### D2. Indici di payload: una funzione e un'opzione `--solo-indici`
- `_indice_direttiva()` diventa `crea_indici_payload()`, che crea `direttiva` (INTEGER) e `contiene_tabella` (BOOL). È chiamata da `prepara_collezione()`, come oggi.
- **`python -m rag.ingestion --solo-indici`**: verifica che la collezione esista e crea gli indici, senza leggere il PDF, senza embedding e senza upsert. Così la Modifica A si completa sulla collezione della baseline senza ricalcolare nulla.
- La creazione è idempotente: oggi l'indice su `direttiva` si ricrea già a ogni ingestion.
- *Alternativa scartata*: aspettare la reindicizzazione della Modifica B. A non si potrebbe chiudere e verificare da sola.
- **Limite noto**: con `QdrantClient(":memory:")` gli indici non hanno effetto. La loro presenza si verifica sul Qdrant reale con `payload_schema` della collezione; nei test si verifica solo che gli embedding non vengano chiamati e che i punti non cambino.

### D3. Testo arricchito: una funzione pura, usata solo verso l'embedder
- Nuova variabile `EMBEDDING_ARRICCHIMENTO`, con valori `titoli` e `nessuno`. Durante gli esperimenti il default era `nessuno`; dopo la valutazione del §8.3 l'utente ha scelto `titoli` come default del progetto. `nessuno` resta per riprodurre la baseline. Qualsiasi altro valore solleva `ConfigurazioneNonValida`.
- Nuova funzione `testo_per_embedding(chunk, arricchimento) -> str` in `embedding.py`. Con `titoli` restituisce:
  ```
  Direttiva 7. Il sale? Meno è meglio
  Sezione: 1. Abbiamo bisogno del sale?

  <testo originale del chunk>
  ```
  Con `nessuno` restituisce `chunk.testo`, come la baseline.
- `indicizza()` passa a `embed_documenti()` i testi prodotti da questa funzione. Il prefisso si aggiunge lì come oggi, quindi il modello riceve `search_document: Direttiva 7. …`. Il `Chunk`, il payload e `dati/chunk.jsonl` non cambiano.
- **Dimensione**: l'intestazione aggiunge circa 50–150 caratteri a chunk di al massimo circa 1200. Si resta ben sotto il contesto di nomic-embed-text-v1.5, quindi chunking e overlap non si toccano.
- *Alternativa scartata*: salvare il testo arricchito nel payload. Non serve all'agente e rischierebbe che venga restituito al posto del testo originale.
- *Alternativa scartata*: aggiungere anche documento o pagina. È rumore uguale per tutti i chunk. L'esercizio chiede «titolo e capitolo», cioè direttiva e sezione.

### D4. Impronta e metadati: il cambio di arricchimento è un aggiornamento, non un cambio di modello
- **Impronta**: `calcola_impronta()` aggiunge `arricchimento=<valore>`. Con `titoli` tutti i punti hanno una nuova impronta. Gli UUID restano gli stessi, perché dipendono solo dall'ID citabile, quindi l'upsert sovrascrive gli 811 punti e `rimuovi_obsoleti()` ne rimuove 0.
- **Metadati della collezione**: `metadati_attesi()` include `arricchimento`. Il campo **non** entra in `CAMPI_COMPATIBILITA`: modello e spazio vettoriale sono gli stessi e l'upsert completo riscrive ogni punto, quindi bloccare e chiedere `--ricrea` sarebbe una ricreazione inutile.
- **Aggiornamento dei metadati e stato della collezione** (decisione dell'utente: una collezione aggiornata a metà non è utilizzabile):
  - subito prima del primo upsert, `indice.registra_metadati()` scrive con `update_collection(metadata=...)` i metadati completi con `stato: "in_aggiornamento"`;
  - dopo upsert e rimozione degli obsoleti riusciti, li riscrive con la nuova configurazione e `stato: "completa"`.
  
  Se l'ingestion fallisce prima dell'upsert (embedding, LM Studio), la collezione non è toccata. Se fallisce durante l'upsert, resta `in_aggiornamento`: la ricerca restituisce l'errore `collezione_in_aggiornamento`, che chiede di rieseguire l'ingestion, e la valutazione quindi non parte. Rieseguire l'ingestion sana lo stato, perché riscrive tutti i punti. Niente rollback né copie della collezione. Una collezione senza `stato` (baseline) vale `completa`.
- **Compatibilità con la baseline**: una collezione senza la chiave `arricchimento` vale come `nessuno`.
- **Coerenza tra indice e valutazione**: `valutazione.esegui()` legge `arricchimento` dai metadati della collezione e lo confronta con la configurazione. Se differiscono, si ferma con un messaggio che chiede di rieseguire l'ingestion o di correggere la variabile. Intestazione e nome del file riportano il valore, per esempio `..._sezione-1200-200_arr-titoli_k5.md`.
- **La ricerca non controlla l'arricchimento**: il vettore della domanda non ne dipende e il contratto resta invariato.

### D5. Protocollo sperimentale
1. **Controllo preliminare**: `git diff a9114eb -- retrieval/valutazione/domande.json` vuoto. Il riferimento è il JSONL `2026-12-12_1748_…_k5.jsonl` del §7.
2. **Dopo A, senza filtri**: `python -m rag.valutazione --k 5`, poi `python -m rag.confronto <riferimento> <nuovo>`, che deve dichiarare le esecuzioni equivalenti (stesse fonti e posizioni, punteggi entro la tolleranza). A non tocca i vettori, quindi questo è il controllo di non regressione.
3. **Verifica del filtro (A)**, con la CLI, fuori dal dataset:
   - una domanda sulle tabelle, «Quali alimenti contengono sale nascosto?», con `--tabella si`, poi anche con `--direttiva 7`: si attende la Tabella 7.1;
   - la stessa con `--tabella no`.

   Si controlla che ogni risultato rispetti i filtri e si commentano le due query in `docs/retrieval.md`. Il campo non è un giudizio di affidabilità, perché alcune tabelle possono avere `qualita_estrazione` degradata.
4. **B**: `EMBEDDING_ARRICCHIMENTO=titoli python -m rag.ingestion`. Si registrano i conteggi attesi: prima 811, scritti 811, obsoleti rimossi 0, dopo 811, collezione «esistente». Si controlla che gli UUID di `dati/chunk.jsonl` siano gli stessi.
5. **Dopo B**: `python -m rag.valutazione --k 5`, con lo stesso modello, le stesse 10 domande e senza filtri.
6. **Confronto** con `python -m rag.confronto` sui due JSONL, per domanda: posizione e punteggio della fonte attesa, punteggio migliore; poi Hit@5 e MRR@5 calcolati come nel §7.
   - Si classificano le domande in migliorate, peggiorate e invariate.
   - Si commentano alcol, girovita e zuccheri, il chunk «tuttofare» `d10-s28-c2` e i punteggi delle due domande senza risposta.

I risultati vanno in un nuovo §8 di `docs/retrieval.md`. Il §7 resta invariato.

### D6. Confronto automatico tra valutazioni: `rag/confronto.py`
- `python -m rag.confronto A.jsonl B.jsonl [--tolleranza 0.002] [--uscita file.md]` legge due JSONL di `rag.valutazione`, senza servizi e senza dipendenze nuove. È riusabile per i change della Lez. 8, che producono lo stesso JSONL.
- **Per domanda**: posizione e punteggio della fonte attesa in A e B, punteggio migliore, ID dei primi k ed esito:
  - per le domande con risposta, la fonte salita è *migliorata* e quella scesa o persa è *peggiorata*; con la stessa posizione è *invariata*, anche se il punteggio è cambiato (il delta si riporta);
  - per le domande senza risposta, si riportano solo i punteggi migliori.
- **Riepilogo**: Hit@k e MRR@k di A e B, calcolati come nel §7 (1/posizione, 0 se assente), e l'elenco delle domande migliorate, peggiorate e invariate.
- **Equivalenza**, usata dopo A: stessi ID nelle stesse posizioni per ogni domanda e punteggi entro la tolleranza. Timestamp, nomi dei file e durate non si confrontano. Il comando termina con codice 0 in ogni caso; l'esito di equivalenza è stampato.
- Domande non comuni ai due file: errore con l'elenco, senza confronto.
- *Alternativa scartata*: confronto a mano. Non è riproducibile e andrebbe rifatto a ogni change.

### D7. Test strettamente necessari
Tutti con Qdrant `:memory:` ed `EmbedderFinto`, aggiunti ai file esistenti:
- **`test_ricerca.py`**: un chunk con «Tabella 7.1» nel documento di prova; poi questi test:
  - filtro vero e falso;
  - filtro combinato con `direttiva`;
  - combinazione senza risultati;
  - valore non valido senza chiamate all'embedder.
- **`test_embedding.py`**: `testo_per_embedding` con `titoli` e con `nessuno`.
- **`test_ricerca.py`** o **`test_indice.py`**: due ingestion sullo stesso client, prima `nessuno` e poi `titoli`. Si verifica che:
  - la collezione non venga ricreata e gli ID siano gli stessi;
  - i testi ricevuti dall'embedder inizino con il prefisso e contengano i titoli;
  - il `testo` nei passaggi resti l'originale;
  - i metadati riportino `titoli`.
- **`test_indice.py`**: `--solo-indici` non chiama l'embedder e non cambia i punti.
- **`test_configurazione.py`**: valore non valido di `EMBEDDING_ARRICCHIMENTO`.
- **`test_ricerca.py`**: upsert che fallisce a metà → collezione `in_aggiornamento` e ricerca in errore; la riesecuzione ripristina lo stato.
- **`test_valutazione.py`**: confronto con un caso migliorato, uno peggiorato e l'equivalenza entro la tolleranza.

## Risks / Trade-offs

- **[Il testo arricchito può peggiorare alcune domande]** Il titolo della direttiva, per esempio «sale», avvicina alla query tutti i chunk della direttiva, anche quelli generici. → Lo si misura e lo si documenta come risultato, senza ritoccare domande o fonti attese. La baseline resta riproducibile con `nessuno`.
- **[Titoli di sezione generici]** «COME COMPORTARSI» compare in molte direttive e aggiunge poco. → Il titolo della direttiva lo contestualizza; se ne osserva l'effetto su `d10-s28-c2`.
- **[Stato misto se l'upsert fallisce a metà]** → La collezione resta `in_aggiornamento` e la ricerca la rifiuta finché un'ingestion non termina (D4). Non c'è rollback: rieseguire l'ingestion è il ripristino.
- **[Agente durante un'ingestion]** Mentre l'ingestion è in corso, per alcuni secondi la ricerca risponde con un errore. → È un'operazione manuale e rara; l'errore è esplicito.
- **[Metadati: merge o sostituzione]** Non è verificato se `update_collection(metadata=...)` fonda le chiavi o le sostituisca, né se funzioni con `:memory:`. → Si passa sempre il dizionario completo di `metadati_attesi()`, che è corretto in entrambi i casi. Si verifica nel primo task, sul client installato.
- **[Non determinismo di LM Studio]** → Nella baseline due esecuzioni hanno dato JSONL identici. Se dopo A i punteggi differiscono, lo si annota e si ripete.

## Migration Plan

- Variabile nuova con default `titoli`, scelto dopo la valutazione. Una collezione indicizzata con la baseline va reindicizzata con `python -m rag.ingestion`, senza `--ricrea`: finché non lo è, la valutazione segnala la discordanza.
- **Passaggio**: con `EMBEDDING_ARRICCHIMENTO=titoli` si riesegue `python -m rag.ingestion`.
- **Ritorno indietro**: con `nessuno` si riesegue la stessa ingestion, senza `--ricrea`.
- L'indice su `contiene_tabella` resta in entrambi i casi.

## Decisione finale

- **Configurazione scelta** (decisione dell'utente, 13/12/2026): `EMBEDDING_ARRICCHIMENTO=titoli` è il default nel codice e in `.env.example`, sulla base del §8.3 di `docs/retrieval.md`. Hit@5 passa da 62,5% a 75%, MRR@5 da 0,525 a 0,594, e nessuna domanda peggiora per posizione.
- **Riproducibilità**: `nessuno` resta disponibile per riprodurre la baseline.
