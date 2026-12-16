# Valutazione del retrieval — 14/12/2026 14:23

- Modalità di ricerca: `base`
- Modello di embedding: `text-embedding-nomic-embed-text-v1.5` (prefissi `search_document:` / `search_query:`)
- Chunking: `sezione`, 1200 caratteri, overlap 200
- Arricchimento del testo indicizzato: `titoli` (uguale a quello registrato nella collezione)
- Collezione: `linee_guida_crea` · top-k = 5 · nessun filtro per direttiva · nessuna soglia
- **Fonte attesa trovata nei primi 5 in 6 casi su 8**
- Liste vuote corrette (senza risposta nel corpus): 0 su 2 · errate (con fonte attesa): 0

| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | Primi risultati (id · p.) | Query usate | Durata (ms) | Ripieghi | Osservazioni |
|---|---|---|---|---|---|---|---|---|---|---|
| Qual è la quantità massima di sale che un adulto dovrebbe assumere in una giornata? | dir. 7, p. 101 | 2 | 0.746 | 0.755 | sì | d7-s5-c3 · 105, d7-s2-c3 · 101, d7-s11-c1 · 107 | solo la domanda | 2866 | — | |
| Quanta acqua bisognerebbe bere in un giorno? | dir. 4, p. 61 | 1 | 0.790 | 0.790 | sì | d4-s1-c1 · 61, d4-s5-c5 · 65, d4-s5-c1 · 63 | solo la domanda | 2162 | — | |
| Quante porzioni di frutta e verdura al giorno? | dir. 2, p. 46 | 1 | 0.816 | 0.816 | sì | d2-s7-c2 · 46, d2-s7-c1 · 46, d2-s7-c4 · 46 | solo la domanda | 2169 | — | |
| Quanto vino o birra può bere al massimo una donna per restare a basso rischio? | dir. 8, p. 111 | assente | — | 0.686 | no | d8-s7-c1 · 114, d4-s1-c2 · 61, d8-s3-c5 · 112 | solo la domanda | 2178 | — | |
| Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | assente | — | 0.729 | no | d11-s10-c11 · 194, d10-s28-c2 · 173, d10-s28-c12 · 175 | solo la domanda | 2209 | — | |
| Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | 4 | 0.742 | 0.745 | sì | d6-s4-c1 · 94, d6-s10-c5 · 98, d6-s1-c2 · 91 | solo la domanda | 2173 | — | |
| Una donna incinta quante tazzine di caffè può prendere ogni giorno? | dir. 10, p. 149 | 1 | 0.759 | 0.759 | sì | d10-s4-c9 · 149, d10-s30-c2 · 176, d4-s1-c1 · 61 | solo la domanda | 2151 | — | |
| Ogni quanto dovrebbe mangiare legumi un bambino? | dir. 10, p. 164 | 1 | 0.773 | 0.773 | sì | d10-s17-c2 · 164, d10-s17-c1 · 164, d7-s11-c2 · 107 | solo la domanda | 2179 | — | |
| Qual è la ricetta del tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.698 | — | d5-s4-c14 · 79, d9-s7-c3 · 141, d3-s2-c1 · 51 | solo la domanda | 2197 | — | |
| Quanto costa in media un litro di olio extravergine d'oliva? | nessuna (senza risposta nel corpus) | — | — | 0.719 | — | d5-s4-c5 · 77, d5-s4-c7 · 77, d5-s4-c6 · 77 | solo la domanda | 2177 | — | |
