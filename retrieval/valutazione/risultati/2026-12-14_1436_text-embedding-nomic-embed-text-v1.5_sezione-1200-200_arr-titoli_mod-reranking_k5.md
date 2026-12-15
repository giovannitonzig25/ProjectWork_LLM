# Valutazione del retrieval — 14/12/2026 14:36

- Modalità di ricerca: `reranking`
- Modello di embedding: `text-embedding-nomic-embed-text-v1.5` (prefissi `search_document:` / `search_query:`)
- Chunking: `sezione`, 1200 caratteri, overlap 200
- Arricchimento del testo indicizzato: `titoli` (uguale a quello registrato nella collezione)
- Collezione: `linee_guida_crea` · top-k = 5 · nessun filtro per direttiva · nessuna soglia
- **Fonte attesa trovata nei primi 5 in 6 casi su 8**
- Copertura delle domande composte: 2 fonti su 6
- Liste vuote corrette (senza risposta nel corpus): 0 su 2 · errate (con fonte attesa): 0

| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | Primi risultati (id · p.) | Query usate | Durata (ms) | Ripieghi | Osservazioni |
|---|---|---|---|---|---|---|---|---|---|---|
| Qual è la quantità massima di sale che un adulto dovrebbe assumere in una giornata? | dir. 7, p. 101 | 1 | 0.737 | 0.737 | sì | d7-s2-c2 · 101, d7-s2-c3 · 101, d7-s5-c1 · 104 | solo la domanda | 30512 | — | |
| Quanta acqua bisognerebbe bere in un giorno? | dir. 4, p. 61 | 1 | 0.790 | 0.790 | sì | d4-s1-c1 · 61, d4-s5-c3 · 64, d4-s2-c3 · 62 | solo la domanda | 31570 | — | |
| Quante porzioni di frutta e verdura al giorno? | dir. 2, p. 46 | 1 | 0.800 | 0.800 | sì | d2-s7-c4 · 46, d2-s7-c2 · 46, d2-s7-c1 · 46 | solo la domanda | 30637 | — | |
| Quanto vino o birra può bere al massimo una donna per restare a basso rischio? | dir. 8, p. 111 | assente | — | 0.686 | no | d8-s7-c1 · 114, d8-s11-c3 · 117, d8-s14-c3 · 121 | solo la domanda | 34361 | — | |
| Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | assente | — | 0.719 | no | d1-s9-c2 · 28 | solo la domanda | 26160 | — | |
| Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | 1 | 0.742 | 0.742 | sì | d6-s2-c4 · 92, d6-s2-c6 · 93, d6-s1-c4 · 91 | solo la domanda | 31364 | — | |
| Una donna incinta quante tazzine di caffè può prendere ogni giorno? | dir. 10, p. 149 | 1 | 0.759 | 0.759 | sì | d10-s4-c9 · 149, d10-s8-c2 · 153 | solo la domanda | 27878 | — | |
| Ogni quanto dovrebbe mangiare legumi un bambino? | dir. 10, p. 164 | 1 | 0.773 | 0.773 | sì | d10-s17-c2 · 164, d3-s10-c1 · 56, d3-s10-c2 · 56 | solo la domanda | 31235 | — | |
| Qual è la ricetta del tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.698 | — | d5-s4-c14 · 79, d9-s7-c3 · 141, d3-s2-c1 · 51 | solo la domanda | 75578 | reranking | |
| Quanto costa in media un litro di olio extravergine d'oliva? | nessuna (senza risposta nel corpus) | — | — | 0.691 | — | d9-s4-c7 · 127, d10-s28-c12 · 175 | solo la domanda | 28753 | — | |
| Conviene portare spesso in tavola fagioli e ceci al posto della carne? E ogni quanto dovrei mangiare pesce? | dir. 3, p. 51 + dir. 5, p. 75, 82 | assente | — | 0.683 | 0 su 2 | d10-s4-c8 · 148, d9-s9-c5 · 143, d10-s28-c2 · 173 | solo la domanda | 32380 | — | |
| Aspetto un bambino: posso concedermi ogni tanto un bicchiere di vino? E come faccio a tagliare lo zucchero che mangio durante il giorno? | dir. 10, p. 145, 148 + dir. 6, p. 91 | 1 | 0.750 | 0.750 | 1 su 2 | d6-s1-c1 · 91 | solo la domanda | 30362 | — | |
| Dopo cena quanto posso lasciare fuori la pentola prima di metterla in frigo? E che frutta conviene comprare per spendere meno? | dir. 12, p. 203, 216 + dir. 2, p. 39 | 2 | 0.728 | 0.715 | 1 su 2 | d12-s13-c1 · 214, d12-s13-c11 · 216, d9-s9-c1 · 142 | solo la domanda | 35337 | — | |
