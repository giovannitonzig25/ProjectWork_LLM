# Tasks

## 1. Base di partenza

- [x] 1.1 Prima di qualsiasi modifica, lanciare con E4B `python -m casi_di_prova.esegui --solo combinato_due_turni`. Verifica: il caso è "non superato", con il router fuori ambito. Se passa, ripeterlo una volta; se passa anche la seconda volta, fermarsi e riparlarne con l'utente. *Esito: passato 2 volte su 2 (fallito solo alle 14:34): difetto intermittente; l'utente ha deciso di correggere comunque.*

## 2. Ambito e caso di prova

- [x] 2.1 Aggiornare `agente/config/ambito.txt` con le due voci del design (Decisione 1). In `tests/test_router.py` aggiungere un test che legge il file e verifica la regola sugli allergeni dichiarati («anche in un messaggio precedente», «non un'indicazione medica») e l'elenco delle richieste mediche («sintomi e reazioni»). Verificare con `python -m pytest tests/test_router.py`
- [x] 2.2 Aggiungere a `casi_di_prova/casi.json` il caso `fuori_ambito_reazione_allergica` (Decisione 2). Verificare con `python -m pytest tests/test_casi_di_prova.py`, che carica il file e ne controlla la validità, e poi con l'intera suite

## 3. Prove e documentazione

- [x] 3.1 Lanciare con E4B `--solo combinato_due_turni` 3 volte e poi tutti i casi (`python -m casi_di_prova.esegui`). Verifica: criterio di successo del design (Decisione 3). Se `combinato_due_turni` non passa, fermarsi e proporre all'utente l'alternativa nel prompt del router
- [x] 3.2 Aggiornare `docs/agente.md`:
  - voce di diario con il confronto prima e dopo;
  - decisione numerata;
  - compito #14 della tabella "Da fare";
  - limiti noti.
- [x] 3.3 Commit su `feature/agente-router`, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Archiviare il change dopo il merge.
