- **A**: `2026-12-12_1748_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_k5.jsonl`
- **B**: `2026-12-13_1608_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_k5.jsonl`

| Metrica | A | B |
|---|---|---|
| Hit@5 | 62.5% | 75.0% |
| MRR@5 | 0.525 | 0.594 |

| Domanda | Pos. A | Pos. B | Punt. fonte A | Punt. fonte B | Migliore A | Migliore B | Primi 3 B (id) | Esito |
|---|---|---|---|---|---|---|---|---|
| sale_massimo | 5 | 2 | 0.740 | 0.746 | 0.756 | 0.755 | d7-s5-c3, d7-s2-c3, d7-s11-c1 | migliorata |
| acqua_giornaliera | 1 | 1 | 0.741 | 0.790 | 0.741 | 0.790 | d4-s1-c1, d4-s5-c5, d4-s5-c1 | invariata |
| porzioni_frutta_verdura | 1 | 1 | 0.801 | 0.816 | 0.801 | 0.816 | d2-s7-c2, d2-s7-c1, d2-s7-c4 | invariata |
| alcol_donna | assente | assente | — | — | 0.689 | 0.686 | d8-s7-c1, d4-s1-c2, d8-s3-c5 | invariata |
| girovita_uomo | assente | assente | — | — | 0.739 | 0.729 | d11-s10-c11, d10-s28-c2, d10-s28-c12 | invariata |
| zuccheri_oms | assente | 4 | — | 0.742 | 0.734 | 0.745 | d6-s4-c1, d6-s10-c5, d6-s1-c2 | migliorata |
| caffe_gravidanza | 1 | 1 | 0.773 | 0.759 | 0.773 | 0.759 | d10-s4-c9, d10-s30-c2, d4-s1-c1 | invariata |
| legumi_bambini | 1 | 1 | 0.788 | 0.773 | 0.788 | 0.773 | d10-s17-c2, d10-s17-c1, d7-s11-c2 | invariata |
| senza_risposta_tiramisu | — | — | — | — | 0.717 | 0.698 | d5-s4-c14, d9-s7-c3, d3-s2-c1 | — |
| senza_risposta_prezzo_olio | — | — | — | — | 0.729 | 0.719 | d5-s4-c5, d5-s4-c7, d5-s4-c6 | — |

- Migliorate: sale_massimo, zuccheri_oms
- Peggiorate: nessuna
- Invariate: acqua_giornaliera, porzioni_frutta_verdura, alcol_donna, girovita_uomo, caffe_gravidanza, legumi_bambini
- Esecuzioni equivalenti (stessi ID nelle stesse posizioni, punteggi entro ±0.002): **no**
