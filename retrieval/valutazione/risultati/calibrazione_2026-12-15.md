# Calibrazione delle soglie sullo score

Comando: `python -m rag.calibrazione 2026-12-15_0939_text-embedding-nomic-embed-text-v1.5_sezione-1200-200_arr-titoli_mod-base_k5.jsonl`

- Domande con risposta: 14 (10 fonti attese trovate nei primi k) · senza risposta: 8
- Criterio (design D6): bassa = il valore più alto che non perde fonti trovate; alta = il più basso sopra il punteggio migliore di ogni domanda senza risposta, almeno uguale alla bassa.
- Vincolo della bassa: soglie_girovita_uomo_filtro (fonte a 0.706) · vincolo della alta: soglie_senza_risposta_insetti (migliore 0.751)

**Coppia scelta: soglia bassa 0.70, soglia alta 0.76**

## Soglia bassa

| Soglia bassa | Fonti perse | Liste vuote corrette | Liste vuote con risposta nel corpus |
|---|---|---|---|
| 0.67 | 0 | 1 su 8 | 0 |
| 0.68 | 0 | 1 su 8 | 0 |
| 0.69 | 0 | 1 su 8 | 1 |
| **0.70** | 0 | 2 su 8 | 1 |
| 0.71 | 1 | 4 su 8 | 1 |
| 0.72 | 1 | 6 su 8 | 2 |
| 0.73 | 2 | 6 su 8 | 5 |

## Soglia alta (fonti trovate con la soglia bassa 0.70)

| Soglia alta | Domande senza risposta con passaggi `alta` | Fonti attese `alta` | Fonti attese `media` |
|---|---|---|---|
| 0.73 | 2 | 8 | 2 |
| 0.74 | 1 | 8 | 2 |
| 0.75 | 1 | 5 | 5 |
| **0.76** | 0 | 3 | 7 |
| 0.77 | 0 | 3 | 7 |
| 0.78 | 0 | 2 | 8 |
| 0.79 | 0 | 2 | 8 |
