# Valutazione del retrieval — 15/12/2026 09:39

- Modalità di ricerca: `base`
- Modello di embedding: `text-embedding-nomic-embed-text-v1.5` (prefissi `search_document:` / `search_query:`)
- Chunking: `sezione`, 1200 caratteri, overlap 200
- Arricchimento del testo indicizzato: `titoli` (uguale a quello registrato nella collezione)
- Collezione: `linee_guida_crea` · top-k = 5 · filtro per direttiva per domanda · soglie sullo score: nessuna (0 e 0)
- **Fonte attesa trovata nei primi 5 in 9 casi su 11**
- Copertura delle domande composte: 1 fonti su 6
- Liste vuote corrette (senza risposta nel corpus): 0 su 8 · errate (con fonte attesa): 0

| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | Primi risultati (id · p.) | Query usate | Durata (ms) | Ripieghi | Osservazioni |
|---|---|---|---|---|---|---|---|---|---|---|
| Qual è la quantità massima di sale che un adulto dovrebbe assumere in una giornata? | dir. 7, p. 101 | 2 | 0.746 | 0.755 | sì | d7-s5-c3 · 105, d7-s2-c3 · 101, d7-s11-c1 · 107 | solo la domanda | 10889 | — | |
| Quanta acqua bisognerebbe bere in un giorno? | dir. 4, p. 61 | 1 | 0.790 | 0.790 | sì | d4-s1-c1 · 61, d4-s5-c5 · 65, d4-s5-c1 · 63 | solo la domanda | 2279 | — | |
| Quante porzioni di frutta e verdura al giorno? | dir. 2, p. 46 | 1 | 0.816 | 0.816 | sì | d2-s7-c2 · 46, d2-s7-c1 · 46, d2-s7-c4 · 46 | solo la domanda | 2312 | — | |
| Quanto vino o birra può bere al massimo una donna per restare a basso rischio? | dir. 8, p. 111 | assente | — | 0.686 | no | d8-s7-c1 · 114, d4-s1-c2 · 61, d8-s3-c5 · 112 | solo la domanda | 2253 | — | |
| Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | assente | — | 0.729 | no | d11-s10-c11 · 194, d10-s28-c2 · 173, d10-s28-c12 · 175 | solo la domanda | 2261 | — | |
| Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | 4 | 0.742 | 0.745 | sì | d6-s4-c1 · 94, d6-s10-c5 · 98, d6-s1-c2 · 91 | solo la domanda | 2277 | — | |
| Una donna incinta quante tazzine di caffè può prendere ogni giorno? | dir. 10, p. 149 | 1 | 0.759 | 0.759 | sì | d10-s4-c9 · 149, d10-s30-c2 · 176, d4-s1-c1 · 61 | solo la domanda | 2265 | — | |
| Ogni quanto dovrebbe mangiare legumi un bambino? | dir. 10, p. 164 | 1 | 0.773 | 0.773 | sì | d10-s17-c2 · 164, d10-s17-c1 · 164, d7-s11-c2 · 107 | solo la domanda | 2268 | — | |
| Qual è la ricetta del tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.698 | — | d5-s4-c14 · 79, d9-s7-c3 · 141, d3-s2-c1 · 51 | solo la domanda | 2291 | — | |
| Quanto costa in media un litro di olio extravergine d'oliva? | nessuna (senza risposta nel corpus) | — | — | 0.719 | — | d5-s4-c5 · 77, d5-s4-c7 · 77, d5-s4-c6 · 77 | solo la domanda | 2272 | — | |
| Conviene portare spesso in tavola fagioli e ceci al posto della carne? E ogni quanto dovrei mangiare pesce? | dir. 3, p. 51 + dir. 5, p. 75, 82 | assente | — | 0.727 | 0 su 2 | d9-s10-c1 · 143, d10-s29-c2 · 176, d10-s9-c1 · 153 | solo la domanda | 2247 | — | |
| Aspetto un bambino: posso concedermi ogni tanto un bicchiere di vino? E come faccio a tagliare lo zucchero che mangio durante il giorno? | dir. 10, p. 145, 148 + dir. 6, p. 91 | assente | — | 0.765 | 0 su 2 | d10-s28-c12 · 175, d10-s17-c1 · 164, d10-s17-c2 · 164 | solo la domanda | 2306 | — | |
| Dopo cena quanto posso lasciare fuori la pentola prima di metterla in frigo? E che frutta conviene comprare per spendere meno? | dir. 12, p. 203, 216 + dir. 2, p. 39 | 1 | 0.728 | 0.728 | 1 su 2 | d12-s13-c11 · 216, d9-s9-c1 · 142, d12-s13-c3 · 214 | solo la domanda | 2250 | — | |
| Cosa dicono le linee guida CREA sulla carne coltivata in laboratorio? | nessuna (senza risposta nel corpus) | — | — | 0.701 | — | d5-s4-c14 · 79, d11-s10-c2 · 192, d10-s32-c3 · 179 | solo la domanda | 2277 | — | |
| Gli insetti commestibili, come la farina di grillo, sono una buona fonte di proteine? | nessuna (senza risposta nel corpus) | — | — | 0.751 | — | d10-s11-c9 · 161, d6-s3-c2 · 94, d10-s34-c2 · 181 | solo la domanda | 2278 | — | |
| Bere kombucha ogni giorno fa bene all'intestino? | nessuna (senza risposta nel corpus) | — | — | 0.707 | — | d4-s13-c1 · 69, d4-s1-c1 · 61, d4-s13-c4 · 70 | solo la domanda | 2254 | — | |
| Quanta spirulina si può prendere al giorno come integratore? | nessuna (senza risposta nel corpus) | — | — | 0.714 | — | d11-s12-c6 · 196, d11-s10-c2 · 192, d11-s12-c3 · 196 | solo la domanda | 2265 | — | |
| Quante microplastiche ingeriamo mangiando pesce? | nessuna (senza risposta nel corpus) | — | — | 0.736 | — | d5-s6-c4 · 81, d8-s11-c8 · 118, d5-s18-c4 · 88 | solo la domanda | 2287 | — | |
| Quante calorie ha un avocado? | nessuna (senza risposta nel corpus) | — | — | 0.659 | — | d10-s9-c13 · 155, d5-s6-c1 · 80, d5-s9-c2 · 83 | solo la domanda | 2518 | — | |
| Stare a digiuno per qualche giorno aiuta a dimagrire? | dir. 11, p. 192, 193 | 1 | 0.758 | 0.758 | sì | d11-s10-c8 · 193, d11-s10-c1 · 192, d11-s10-c7 · 193 | solo la domanda | 2254 | — | |
| Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | 4 | 0.706 | 0.719 | sì | d1-s9-c2 · 28, d1-s8-c1 · 27, d1-s8-c2 · 28 | solo la domanda | 2286 | — | |
| Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | 4 | 0.742 | 0.745 | sì | d6-s4-c1 · 94, d6-s10-c5 · 98, d6-s1-c2 · 91 | solo la domanda | 2288 | — | |
