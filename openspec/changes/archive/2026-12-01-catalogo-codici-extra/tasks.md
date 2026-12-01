# Tasks

## 1. Script di acquisizione

- [x] 1.1 In `catalogo/acquisizione.py` estrarre `scarica_codici(conn, client, codici, oggi)` dal ciclo dei codici extra, aggiungere `codici_mancanti(conn, codici_extra)` e il ramo di `main` per il catalogo completo con codici extra mancanti (design, Decisione 1). Verificare con nuovi test in `tests/test_acquisizione.py`, usando il client HTTP finto:
  - catalogo completo con un codice extra mancante: 1 sola richiesta "prodotto" e 0 ricerche, prodotto aggiunto, altri prodotti invariati;
  - catalogo completo con tutti i codici extra presenti: 0 richieste.
- [x] 1.2 Eseguire `python -m pytest` da `agente/` e verificare che passino tutti i test, compresi quelli esistenti dell'acquisizione

## 2. Prodotto "non verificabile"

- [x] 2.1 Cercare su Open Food Facts un prodotto con i criteri del design (Decisione 2), con lo User-Agent del progetto e al massimo qualche richiesta. Aggiungerlo a `codici_extra.txt` con un commento (nome e motivo), al posto della nota "DA FARE". Poi lanciare `python -m catalogo.acquisizione`. Verifica: lo script fa 1 sola richiesta, il riepilogo conta 1 prodotto con dati allergeni non verificabili, e `verifica_allergeni` su quel codice restituisce `non verificabile` con `allergeni_verificabili: false`
- [x] 2.2 Aggiornare `agente/README.md`:
  - aggiungere il prodotto all'elenco dei prodotti utili ai casi di prova;
  - spiegare che un codice aggiunto a `codici_extra.txt` si scarica con il solo `python -m catalogo.acquisizione`, senza `--aggiorna`;
  - correggere il commento in testa a `codici_extra.txt`.

## 3. Documentazione e chiusura

- [x] 3.1 Aggiornare `docs/agente.md`: voce di diario, compito #7 della tabella "Da fare" e la sezione "Prodotti utili ai casi di prova"
- [x] 3.2 Commit su `feature/agente-catalogo-extra`, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Archiviare il change dopo il merge.
