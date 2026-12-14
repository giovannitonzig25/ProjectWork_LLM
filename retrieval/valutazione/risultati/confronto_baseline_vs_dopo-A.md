- **A**: `2026-12-12_1748_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_k5.jsonl`
- **B**: `2026-12-13_1557_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_k5.jsonl`

| Metrica | A | B |
|---|---|---|
| Hit@5 | 62.5% | 62.5% |
| MRR@5 | 0.525 | 0.525 |

| Domanda | Pos. A | Pos. B | Punt. fonte A | Punt. fonte B | Migliore A | Migliore B | Primi 3 B (id) | Esito |
|---|---|---|---|---|---|---|---|---|
| sale_massimo | 5 | 5 | 0.740 | 0.740 | 0.756 | 0.756 | d3-s4-c3, d7-s5-c3, d9-s5-c2 | invariata |
| acqua_giornaliera | 1 | 1 | 0.741 | 0.741 | 0.741 | 0.741 | d4-s1-c1, d8-s9-c4, d4-s14-c1 | invariata |
| porzioni_frutta_verdura | 1 | 1 | 0.801 | 0.801 | 0.801 | 0.801 | d2-s7-c2, d13-s12-c2, d9-s4-c2 | invariata |
| alcol_donna | assente | assente | — | — | 0.689 | 0.689 | d8-s3-c7, d8-s7-c1, d9-s4-c4 | invariata |
| girovita_uomo | assente | assente | — | — | 0.739 | 0.739 | d10-s28-c2, d11-s10-c11, d11-s2-c2 | invariata |
| zuccheri_oms | assente | assente | — | — | 0.734 | 0.734 | d10-s28-c2, d6-s4-c1, d3-s2-c1 | invariata |
| caffe_gravidanza | 1 | 1 | 0.773 | 0.773 | 0.773 | 0.773 | d10-s4-c9, d10-s30-c2, d9-s8-c2 | invariata |
| legumi_bambini | 1 | 1 | 0.788 | 0.788 | 0.788 | 0.788 | d10-s17-c2, d10-s17-c1, d10-s11-c2 | invariata |
| senza_risposta_tiramisu | — | — | — | — | 0.717 | 0.717 | d13-s8-c4, d3-s10-c2, d9-s7-c3 | — |
| senza_risposta_prezzo_olio | — | — | — | — | 0.729 | 0.729 | d5-s4-c5, d9-s4-c7, d5-s4-c7 | — |

- Migliorate: nessuna
- Peggiorate: nessuna
- Invariate: sale_massimo, acqua_giornaliera, porzioni_frutta_verdura, alcol_donna, girovita_uomo, zuccheri_oms, caffe_gravidanza, legumi_bambini
- Esecuzioni equivalenti (stessi ID nelle stesse posizioni, punteggi entro ±0.002): **sì**
