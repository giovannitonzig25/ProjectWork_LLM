# Tasks

## 1. Ricerca per nome

- [x] 1.1 In `mcp_prodotti/strumenti.py` aggiungere `PAROLE_VUOTE` e `parole_ricerca(nome)` (design, Decisioni 1 e 2) e usarle nella ricerca per nome. Test in `tests/test_strumenti.py` per gli scenari della spec: articoli e preposizioni ignorati, apostrofo, solo parole vuote. I test esistenti della ricerca devono restare invariati e verdi. Verificare con `python -m pytest tests/test_strumenti.py` e poi con l'intera suite

## 2. Prova reale e documentazione

- [x] 2.1 Riportare il caso `dati_non_verificabile` di `casi.json` alla formulazione «Sono allergico al latte: posso mangiare lo Yogurt fior fiore della Coop?». Eseguire con E4B `python -m casi_di_prova.esegui --solo dati_non_verificabile,dati_nome_senza_codice,combinato_allergeni,ambigua_troppi_risultati`. Verifica: tutti superati
- [x] 2.2 Aggiornare:
  - `docs/agente.md`: diario, compito #15 della tabella "Da fare", limiti noti;
  - contratto 3 in `docs/contratti.md`: una riga sulla ricerca per nome che ignora articoli e preposizioni (il formato non cambia).
- [x] 2.3 Commit su `feature/agente-ricerca`, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Archiviare il change dopo il merge.
