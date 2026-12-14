# Confronto delle modalità di retrieval — 14/12/2026 14:36

Comando: `python -m rag.valutazione --k 5 --modalita tutte`

- **base**: `2026-12-14_1436_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-base_k5.jsonl`
- **riscrittura**: `2026-12-14_1436_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-riscrittura_k5.jsonl`
- **reranking**: `2026-12-14_1436_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-reranking_k5.jsonl`
- **entrambe**: `2026-12-14_1436_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-entrambe_k5.jsonl`

| Metrica | base | riscrittura | reranking | entrambe |
|---|---|---|---|---|
| Hit@5 | 75.0% | 75.0% | 75.0% | 100.0% |
| MRR@5 | 0.594 | 0.656 | 0.750 | 0.917 |
| Copertura composte (fonti) | 1 su 6 | 1 su 6 | 2 su 6 | 2 su 6 |
| Liste vuote corrette | 0 su 2 | 0 su 2 | 0 su 2 | 0 su 2 |
| Liste vuote errate | 0 | 0 | 0 | 0 |
| Chiamate al modello | 0 | 13 | 13 | 26 |
| Latenza media (ms) | 2287 | 20267 | 34317 | 44064 |
| Latenza massima (ms) | 2523 | 38063 | 75578 | 91158 |
| Ripieghi | 0 | riscrittura 4 | reranking 1 | riscrittura 4, reranking 1 |

Posizione della fonte attesa (composte: fonti coperte; «vuota»: nessun passaggio restituito)

| Domanda | base | riscrittura | reranking | entrambe |
|---|---|---|---|---|
| sale_massimo | 2 | 1 | 1 | 1 |
| acqua_giornaliera | 1 | 1 | 1 | 1 |
| porzioni_frutta_verdura | 1 | 1 | 1 | 1 |
| alcol_donna | assente | 4 | assente | 3 |
| girovita_uomo | assente | assente | assente | 1 |
| zuccheri_oms | 4 | assente | 1 | 1 |
| caffe_gravidanza | 1 | 1 | 1 | 1 |
| legumi_bambini | 1 | 1 | 1 | 1 |
| senza_risposta_tiramisu | — | — | — | — |
| senza_risposta_prezzo_olio | — | — | — | — |
| composta_legumi_pesce | 0 su 2 | 0 su 2 | 0 su 2 | 0 su 2 |
| composta_gravidanza_alcol_zuccheri | 0 su 2 | 0 su 2 | 1 su 2 | 1 su 2 |
| composta_avanzi_frutta | 1 su 2 | 1 su 2 | 1 su 2 | 1 su 2 |

Rispetto a **base**:

- **riscrittura** — migliorate: sale_massimo, alcol_donna; peggiorate: zuccheri_oms
- **reranking** — migliorate: sale_massimo, zuccheri_oms, composta_gravidanza_alcol_zuccheri; peggiorate: nessuna
- **entrambe** — migliorate: sale_massimo, alcol_donna, girovita_uomo, zuccheri_oms, composta_gravidanza_alcol_zuccheri; peggiorate: nessuna
