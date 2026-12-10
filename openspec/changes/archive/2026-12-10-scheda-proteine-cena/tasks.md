# Tasks

## 1. Proteine

- [x] 1.1 Aggiungere `proteine_percentuale` (15) a `config/ripartizione.json`, con la fonte, e calcolare le proteine in `mcp_scheda/calcolo.py` come il massimo tra la quota dell'energia e il minimo per kg. Verifica: in `tests/test_calcolo.py` gli scenari "Quota dell'energia" e "Minimo per kg"; `test_ripartizione_coerente` aggiornato.

## 2. Cena

- [x] 2.1 Aggiungere il secondo cereale alla cena in `config/ripartizione.json` (quote 0,3 / 0,3 / 0,4). Verifica: un test in `tests/test_scheda.py` con un pesce magro al massimo controlla due cereali diversi a cena e le kcal entro il 5% della quota.

## 3. Verifica e documentazione

- [x] 3.1 Tutti i test verdi (`python -m pytest`) e prova con i dati reali (catalogo, tabella CREA, modello finto) sui profili della prova manuale e dei casi di prova: carboidrati nell'intervallo, cena entro il 5%.
- [x] 3.2 Aggiornare `agente/README.md` e `docs/agente.md` (diario, D25). Verifica: lettura.
