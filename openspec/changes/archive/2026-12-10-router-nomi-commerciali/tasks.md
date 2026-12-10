# Tasks

## 1. Base di partenza

- [x] 1.1 Prima di qualsiasi modifica, ripetere con E4B `python -m casi_di_prova.esegui --solo combinato_due_turni`. *Esito (10/12/2026): fallito alle 15:54 nella serie completa (router `fuori_ambito`, «oggetto non identificabile come prodotto alimentare del catalogo»); superato 3/3 alle 16:36, 16:42, 16:48. Difetto intermittente, 1 volta su 4; l'utente ha deciso di correggere come prevenzione.*

## 2. Ambito

- [x] 2.1 Creare il branch `feature/agente-router-nomi` da `feature/agente`. Aggiungere a `agente/config/ambito.txt` la voce del design (decisione 1). In `tests/test_router.py` aggiungere il test della decisione 2. Verifica: `python -m pytest tests/test_router.py`, poi l'intera suite

## 3. Prove e documentazione

- [x] 3.1 Lanciare con E4B `--solo combinato_due_turni` 4 volte (con `sleep 61` tra le esecuzioni), poi la serie completa `python -m casi_di_prova.esegui`. Verifica: criterio di successo del design (decisione 3). Se `combinato_due_turni` fallisce, fermarsi e proporre all'utente il ripiego nel prompt del router
- [x] 3.2 Aggiornare `docs/agente.md`. Verifica: `git diff docs/agente.md` mostra tutte queste voci:
  - decisione D24;
  - voce di diario con base di partenza e risultati;
  - compito #18 chiuso;
  - limiti noti.
- [x] 3.3 Commit su `feature/agente-router-nomi`, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Archiviare il change dopo il merge.
- Aggiornare `docs/HANDOFF.md`.
