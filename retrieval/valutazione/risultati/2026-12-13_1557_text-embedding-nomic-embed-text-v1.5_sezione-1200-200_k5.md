# Valutazione del retrieval — 13/12/2026 15:57

- Modello di embedding: `text-embedding-nomic-embed-text-v1.5` (prefissi `search_document:` / `search_query:`)
- Chunking: `sezione`, 1200 caratteri, overlap 200
- Collezione: `linee_guida_crea` · top-k = 5 · nessun filtro per direttiva · nessuna soglia
- **Fonte attesa trovata nei primi 5 in 5 casi su 8**

| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | Primi risultati (id · p.) | Osservazioni |
|---|---|---|---|---|---|---|---|
| Qual è la quantità massima di sale che un adulto dovrebbe assumere in una giornata? | dir. 7, p. 101 | 5 | 0.740 | 0.756 | sì | d3-s4-c3 · 52, d7-s5-c3 · 105, d9-s5-c2 · 128 | |
| Quanta acqua bisognerebbe bere in un giorno? | dir. 4, p. 61 | 1 | 0.741 | 0.741 | sì | d4-s1-c1 · 61, d8-s9-c4 · 116, d4-s14-c1 · 70 | |
| Quante porzioni di frutta e verdura al giorno? | dir. 2, p. 46 | 1 | 0.801 | 0.801 | sì | d2-s7-c2 · 46, d13-s12-c2 · 229, d9-s4-c2 · 126 | |
| Quanto vino o birra può bere al massimo una donna per restare a basso rischio? | dir. 8, p. 111 | assente | — | 0.689 | no | d8-s3-c7 · 113, d8-s7-c1 · 114, d9-s4-c4 · 127 | |
| Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | assente | — | 0.739 | no | d10-s28-c2 · 173, d11-s10-c11 · 194, d11-s2-c2 · 184 | |
| Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | assente | — | 0.734 | no | d10-s28-c2 · 173, d6-s4-c1 · 94, d3-s2-c1 · 51 | |
| Una donna incinta quante tazzine di caffè può prendere ogni giorno? | dir. 10, p. 149 | 1 | 0.773 | 0.773 | sì | d10-s4-c9 · 149, d10-s30-c2 · 176, d9-s8-c2 · 142 | |
| Ogni quanto dovrebbe mangiare legumi un bambino? | dir. 10, p. 164 | 1 | 0.788 | 0.788 | sì | d10-s17-c2 · 164, d10-s17-c1 · 164, d10-s11-c2 · 159 | |
| Qual è la ricetta del tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.717 | — | d13-s8-c4 · 227, d3-s10-c2 · 56, d9-s7-c3 · 141 | |
| Quanto costa in media un litro di olio extravergine d'oliva? | nessuna (senza risposta nel corpus) | — | — | 0.729 | — | d5-s4-c5 · 77, d9-s4-c7 · 127, d5-s4-c7 · 77 | |
