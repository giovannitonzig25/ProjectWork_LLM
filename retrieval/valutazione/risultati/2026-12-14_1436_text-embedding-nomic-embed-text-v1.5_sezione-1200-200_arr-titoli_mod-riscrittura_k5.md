# Valutazione del retrieval — 14/12/2026 14:36

- Modalità di ricerca: `riscrittura`
- Modello di embedding: `text-embedding-nomic-embed-text-v1.5` (prefissi `search_document:` / `search_query:`)
- Chunking: `sezione`, 1200 caratteri, overlap 200
- Arricchimento del testo indicizzato: `titoli` (uguale a quello registrato nella collezione)
- Collezione: `linee_guida_crea` · top-k = 5 · nessun filtro per direttiva · nessuna soglia
- **Fonte attesa trovata nei primi 5 in 6 casi su 8**
- Copertura delle domande composte: 1 fonti su 6
- Liste vuote corrette (senza risposta nel corpus): 0 su 2 · errate (con fonte attesa): 0

| Domanda | Fonte attesa | Posizione | Punteggio fonte | Punteggio migliore | Nei primi k | Primi risultati (id · p.) | Query usate | Durata (ms) | Ripieghi | Osservazioni |
|---|---|---|---|---|---|---|---|---|---|---|
| Qual è la quantità massima di sale che un adulto dovrebbe assumere in una giornata? | dir. 7, p. 101 | 1 | 0.734 | 0.734 | sì | d7-s2-c1 · 101, d7-s2-c2 · 101, d7-s2-c3 · 101 | apporto giornaliero sale | 10697 | — | |
| Quanta acqua bisognerebbe bere in un giorno? | dir. 4, p. 61 | 1 | 0.790 | 0.790 | sì | d4-s1-c1 · 61, d4-s5-c5 · 65, d4-s5-c1 · 63 | bere acqua quantità giornaliera<br>idratazione consigliata linee guida | 13415 | — | |
| Quante porzioni di frutta e verdura al giorno? | dir. 2, p. 46 | 1 | 0.807 | 0.807 | sì | d2-s7-c1 · 46, d2-s1-c2 · 39, d2-s1-c1 · 39 | porzioni frutta verdura<br>quantità frutta verdura | 13651 | — | |
| Quanto vino o birra può bere al massimo una donna per restare a basso rischio? | dir. 8, p. 111 | 4 | 0.850 | 0.817 | sì | d8-s11-c3 · 117, d8-s3-c5 · 112, d8-s7-c1 · 114 | bevande alcoliche quantità donne<br>vino birra consumo femminile | 13337 | — | |
| Da quale misura del giro vita un uomo deve iniziare a preoccuparsi? | dir. 1, p. 26 | assente | — | 0.713 | no | d7-s2-c3 · 101, d1-s8-c1 · 27, d10-s28-c2 · 173 | giro vita uomini<br>misura girovita rischio | 12750 | — | |
| Che tetto fissa l'Organizzazione Mondiale della Sanità per gli zuccheri liberi? | dir. 6, p. 92 | assente | — | 0.743 | no | d6-s10-c5 · 98, d6-s4-c1 · 94, d6-s1-c2 · 91 | zuccheri liberi Organizzazione Mondiale della Sanità<br>limite zuccheri bevande | 14285 | — | |
| Una donna incinta quante tazzine di caffè può prendere ogni giorno? | dir. 10, p. 149 | 1 | 0.759 | 0.759 | sì | d10-s4-c9 · 149, d10-s30-c2 · 176, d4-s1-c1 · 61 | solo la domanda | 36447 | riscrittura | |
| Ogni quanto dovrebbe mangiare legumi un bambino? | dir. 10, p. 164 | 1 | 0.773 | 0.773 | sì | d10-s17-c2 · 164, d10-s17-c1 · 164, d7-s11-c2 · 107 | legumi bambini quantità<br>apporto proteico bambini | 12909 | — | |
| Qual è la ricetta del tiramisù? | nessuna (senza risposta nel corpus) | — | — | 0.698 | — | d5-s4-c14 · 79, d9-s7-c3 · 141, d3-s2-c1 · 51 | solo la domanda | 36627 | riscrittura | |
| Quanto costa in media un litro di olio extravergine d'oliva? | nessuna (senza risposta nel corpus) | — | — | 0.719 | — | d5-s4-c5 · 77, d5-s4-c7 · 77, d5-s4-c6 · 77 | solo la domanda | 38063 | riscrittura | |
| Conviene portare spesso in tavola fagioli e ceci al posto della carne? E ogni quanto dovrei mangiare pesce? | dir. 3, p. 51 + dir. 5, p. 75, 82 | assente | — | 0.678 | 0 su 2 | d8-s14-c3 · 121, d9-s9-c1 · 142, d13-s2-c3 · 224 | sostituire carne legumi<br>consumo pesce frequenza | 13347 | — | |
| Aspetto un bambino: posso concedermi ogni tanto un bicchiere di vino? E come faccio a tagliare lo zucchero che mangio durante il giorno? | dir. 10, p. 145, 148 + dir. 6, p. 91 | assente | — | 0.765 | 0 su 2 | d10-s28-c12 · 175, d10-s17-c1 · 164, d10-s17-c2 · 164 | solo la domanda | 35981 | riscrittura | |
| Dopo cena quanto posso lasciare fuori la pentola prima di metterla in frigo? E che frutta conviene comprare per spendere meno? | dir. 12, p. 203, 216 + dir. 2, p. 39 | 3 | 0.728 | 0.751 | 1 su 2 | d12-s13-c1 · 214, d12-s12-c8 · 213, d12-s13-c11 · 216 | conservazione alimenti dopo cottura<br>scelta frutta economica | 11967 | — | |
