# RAG avanzato nell'agente: confronto delle modalità e tracce

Esercizio 3 della Lez. 8 (p. 25): confrontare riscrittura e scomposizione della domanda e reranking sulle stesse domande, prima sullo strumento di ricerca e poi nel turno completo dell'agente.

Il file ha due parti:
1. **Retrieval**: le modalità di `cerca_linee_guida`, il confronto sullo strumento e il costo in un turno completo dell'agente.
2. **Agente**: le tracce dei turni con le diverse modalità. È un segnaposto, da compilare a cura della parte Agente.

I dettagli del Retrieval (decisioni, prove, limiti) sono in `docs/retrieval.md` §10 e §11. Qui c'è solo quello che serve per scegliere la modalità del sistema integrato.

---

## 1. Retrieval

### 1.1 Le modalità
La modalità si sceglie con la variabile `RICERCA_MODALITA` nell'ambiente dell'agente, che la passa al server MCP `linee_guida`. Non dipende dallo strumento: firma e schema di `cerca_linee_guida` sono identici in tutte le modalità.

| Modalità | Cosa fa | Chiamate al modello per ricerca |
|---|---|---|
| `base` (default) | ricerca vettoriale su Qdrant | 0 |
| `riscrittura` | il modello propone fino a 2 query in più; una ricerca per query e fusione RRF | 1 |
| `reranking` | il modello riordina fino a 10 candidati e tiene solo quelli pertinenti | 1 |
| `entrambe` | riscrittura, fusione, poi reranking | 2 |

Il modello generativo è `google/gemma-4-e4b` su LM Studio, lo stesso dell'agente. Se fallisce, la ricerca usa un **ripiego** dichiarato nella `nota` e l'esito resta `ok`. Il contratto 1 ha solo campi aggiunti: `modalita`, `query_usate`, `punteggio_rrf`.

### 1.2 Come riprodurre il confronto sullo strumento
Da `retrieval/`, con Qdrant e LM Studio avviati:
```bash
RICERCA_SOGLIA_BASSA=0 RICERCA_SOGLIA_ALTA=0 python -m rag.valutazione --k 5 --modalita tutte
# quattro JSONL ..._mod-<modalita>_k5.jsonl e valutazione/risultati/confronto_modalita_<data>.md
python -m rag.confronto A.jsonl B.jsonl C.jsonl D.jsonl   # stesso confronto su file già scritti
```
Le soglie a 0 riproducono le condizioni del 14/12, prima delle soglie. I risultati ufficiali sono `retrieval/valutazione/risultati/2026-12-14_1436_…_mod-*_k5.jsonl` e `confronto_modalita_2026-12-14_1436.md`.

### 1.3 Risultati sullo strumento (14/12/2026)
Le condizioni sono: 811 chunk, arricchimento `titoli`, k = 5, nessun filtro e nessuna soglia. Le domande sono le 10 di `domande.json` e le 3 composte di `domande_composte.json`, con LM Studio su CPU.

| Metrica | base | riscrittura | reranking | entrambe |
|---|---|---|---|---|
| Hit@5 (8 domande semplici) | 75,0% | 75,0% | 75,0% | **100%** |
| MRR@5 | 0,594 | 0,656 | 0,750 | **0,917** |
| Copertura composte (fonti) | 1 su 6 | 1 su 6 | 2 su 6 | 2 su 6 |
| Liste vuote corrette (2 senza risposta) | 0 | 0 | 0 | 0 |
| Latenza media per ricerca | 2,3 s | 20,3 s | 34,3 s | 44,1 s |
| Latenza massima | 2,5 s | 38,1 s | 75,6 s | 91,2 s |
| Ripieghi | 0 | 4 | 1 | 5 |
| Passaggi restituiti (media) | 5 | 5 | 2,8 | 2,6 |

**Migliorati e peggiorati rispetto a `base`** (posizione della fonte attesa):

| Domanda | base | riscrittura | reranking | entrambe |
|---|---|---|---|---|
| sale_massimo | 2 | **1** | **1** | **1** |
| alcol_donna | assente | **4** | assente | **3** |
| girovita_uomo | assente | assente | assente | **1** |
| zuccheri_oms | 4 | *assente* (peggiorata) | **1** | **1** |
| composta_gravidanza_alcol_zuccheri | 0 su 2 | 0 su 2 | **1 su 2** | **1 su 2** |

Le altre domande hanno lo stesso esito in tutte le modalità: acqua, porzioni, caffè in gravidanza e legumi per i bambini sono sempre al 1° posto; la composta legumi e pesce è sempre a 0 su 2 e quella avanzi e frutta a 1 su 2.

In sintesi:
- `entrambe` migliora 5 domande e **non ne peggiora nessuna**;
- solo `entrambe` risolve i due errori di vocabolario, girovita e alcol (`docs/retrieval.md` §10.4);
- il reranker non si è mai astenuto sulle domande senza risposta: per l'astensione servono le soglie (`docs/retrieval.md` §11).

### 1.4 Costo in un turno completo dell'agente (15/12/2026)
Le prove usano il venv dell'agente, dalla cartella `agente/`: `python -m grafo.prova "domanda"`, con `LLM_MODELLO=google/gemma-4-e4b`. Cambia solo `RICERCA_MODALITA`, e il codice dell'agente non è stato modificato. Restano attive le soglie di default, 0,70 e 0,76. LM Studio gira su CPU, con lo stesso modello per l'agente e per la ricerca. Le prove sono una per caso e senza ripetizioni.

| Domanda | Modalità | Turno | Ricerca | Passi del modello (scelta strumento + risposta) | Passaggi | Citazioni verificate |
|---|---|---|---|---|---|---|
| porzioni di frutta e verdura (filtro dir. 2) | `base` | 295 s | 3,4 s | 31 s + 144 s | 5, tutti `alta` | 3 |
| porzioni di frutta e verdura (filtro dir. 2) | `entrambe` | 246 s | 40,1 s (riscrittura 8,9 s, reranking 28,6 s) | 22 s + 118 s | 5 | 4 |
| legumi al posto della carne e pesce | `base` | 297 s | 2,6 s | 54 s + 153 s | 5 | 4 |
| legumi al posto della carne e pesce | `entrambe` | 330 s | 38,1 s (riscrittura 9,3 s, reranking 26,2 s) | 53 s + 156 s | 4, 18 candidati esclusi dalla soglia | 3 |

La prova `base` sulle porzioni è quella del §11.6 di `docs/retrieval.md`. Le tracce complete sono le righe `rag.ricerca` e `citazioni` del log dell'agente.

**Tempo**:
- con `entrambe` la ricerca passa da circa 3 s a circa 40 s, quanto la media dello strumento (44 s, §1.3);
- sul turno pesa meno di quanto sembri, perché i due passi del modello dell'agente durano 140–210 s e oscillano di ±25 s tra una prova e l'altra. Sulle porzioni il turno con `entrambe` è stato addirittura più corto;
- con una ricerca per turno il costo aggiunto è circa **+35 s, cioè +10–15%**;
- l'agente ha fatto **una sola ricerca** in tutti e quattro i turni, anche sulla domanda composta, passando la domanda intera. La scomposizione l'ha fatta solo la riscrittura di `entrambe` («sostituire carne legumi», «frequenza consumo pesce»).

**Qualità della risposta**:
- *Porzioni*: con `entrambe` entra `d2-s7-c4`, con la ripartizione «2 porzioni di verdura e 3 di frutta». La risposta è più completa e ha 4 citazioni verificate invece di 3.
- *Legumi e pesce*: nessuna delle due modalità trova le fonti attese della domanda: dir. 3 p. 51 e dir. 5 pp. 75 e 82, cioè «pesce almeno 2-3 volte a settimana», come già nel §1.3.
  - In `base` la risposta afferma che le linee guida «**non specificano una frequenza**» per il pesce. È falso: è un'astensione sbagliata, dovuta ai passaggi mancanti.
  - In `entrambe` entra `d13-s2-c3`, che dice «sostituire spesso la carne con pesce…» e cita gli omega-3. La risposta non dà una frequenza, ma non afferma nulla di falso.
- *Affidabilità `media`* (soglie, `docs/retrieval.md` §11): nel turno con `entrambe` la nota dello strumento segnala `d13-s2-c3` e `d3-s11-c3` come `media`, e **l'agente lo riporta nella risposta** («hanno un'affidabilità media, quindi è sempre consigliabile verificare…»).
  - È la prima volta che si osserva il comportamento dell'agente davanti a passaggi da verificare.
  - Rifacendo la stessa ricerca, il reranker tiene 5 passaggi invece di 4, aggiungendo `d3-s15-c1`, anch'esso `media`. L'esito del reranker non è ripetibile in modo garantito (`docs/retrieval.md` §10.5).

**Limiti della misura**:
- 2 domande, una prova ciascuna, su CPU;
- nessun turno con più di una ricerca. Con due ricerche `entrambe` aggiunge circa 80 s, e fino a circa 180 s con le latenze massime del §1.3 (91 s);
- i timeout dell'agente sono `TURNO_TIMEOUT`=600 s e `AGENTE_TIMEOUT`=620 s nel backend. Un turno lento con due ricerche in `entrambe` si avvicina a questi limiti.

### 1.5 Proposta per il sistema integrato
- **Compose e verifica dell'avvio: `RICERCA_MODALITA=base`.** La latenza è prevedibile e lontana dai timeout. È anche la condizione in cui sono state calibrate le soglie (`docs/retrieval.md` §11.7).
- **`entrambe` per la dimostrazione e per i casi in cui la qualità conta più del tempo**, cambiando solo il `.env`: il costo è di circa 35 s per ricerca, e su queste prove la risposta è migliorata senza peggiorare.
- Prima di adottare `entrambe` come default servirebbe:
  - una serie di casi di prova dell'agente nelle due modalità (§2);
  - la calibrazione delle soglie sui punteggi di `entrambe`, che sono diversi da quelli di `base`.
- La scelta finale si fa con la parte Agente.

---

## 2. Agente: tracce dei turni per modalità

_Segnaposto, da compilare a cura della parte Agente._

Contenuto previsto:
- le tracce, cioè domanda, strumenti chiamati con argomenti, esito e durata, risposta, citazioni verificate, degli stessi casi di prova con `RICERCA_MODALITA=base` ed `entrambe`;
- le differenze osservate nella risposta: fonti citate, astensioni, richieste di chiarimento;
- la scelta finale della modalità per il compose.
