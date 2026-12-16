# Tasks

## 1. Modulo del controllo dei valori

- [x] 1.1 Branch `feature/agente-valori` creato da `feature/agente`, con dentro questo change. Verifica: `git branch --show-current`
- [x] 1.2 Creare `agente/grafo/valori.py` con le funzioni pure del design (decisioni 1, 3, 4, 5): `estrai`, `riferimenti`, `verifica`, `nota`, `controlla`. Il docstring rimanda a Spec §4.5 e a D23.

  In `agente/tests/test_valori.py` un test per ogni scenario di `specs/controllo-valori/spec.md`, tranne "Log" e "Rifiuto del router" (gruppo 2):
  - formati diversi;
  - «per 100 g»;
  - numeri senza unità e codici a barre;
  - riferimento da campo JSON, da testo di passaggio e da messaggio precedente;
  - valore inventato;
  - tolleranza (0,45 e 0,4 contro 0.445; 27 contro 26.3);
  - nota singolare e plurale, senza duplicati;
  - nessuna nota.

  Verifica: `python -m pytest tests/test_valori.py`

## 2. Integrazione nel grafo

- [x] 2.1 In `grafo/grafo.py`, nel nodo `controllo_finale`:
  - dopo il controllo delle citazioni, chiamare `valori.controlla` con il testo già controllato e i testi di tutti i messaggi dello stato tranne l'ultimo (design, decisione 2);
  - scrivere la riga di log `valori verificati=<n> sconosciuti=<lista JSON>`.

  In `tests/test_grafo.py` aggiungere, con il modello finto, questi test:
  - valore preso dal risultato di `cerca_prodotto` → nessuna nota e `verificati=1` nel log;
  - valore inventato → nota in fondo e testo originale intatto;
  - nota delle citazioni e nota dei valori insieme;
  - rifiuto del router → nessuna riga `valori`;
  - limite di passi → riga `valori verificati=0 sconosciuti=[]`.

  Verifica: `python -m pytest tests/test_grafo.py`, poi l'intera suite

## 3. Casi di prova

- [x] 3.1 In `casi_di_prova/esegui.py`:
  - `Raccoglitore` legge l'elenco dell'ultima riga `valori verificati=… sconosciuti=[…]`;
  - `esegui_caso` lo passa a `valuta` e lo salva nella riga JSONL (`valori_sconosciuti`).

  In `casi_di_prova/valuta.py`, `valuta` accetta l'argomento facoltativo `valori_sconosciuti` e, se non è vuoto, aggiunge il controllo fallito «valori non verificati: …» (design, decisione 6).

  In `tests/test_casi_di_prova.py` aggiungere questi test:
  - gli scenari "Valore non verificato" e "Nessun valore non verificato";
  - un test che fissa il formato della riga di log, scritta dal grafo e letta dal `Raccoglitore`.

  Verifica: `python -m pytest tests/test_casi_di_prova.py`, poi l'intera suite
- [x] 3.2 In `agente/README.md`, sezione "Casi di prova", documentare il controllo dei valori sempre attivo. Verifica: la sezione nomina il controllo e la riga di log

## 3b. Abbinamento al nutriente (dopo la prima base di partenza offline)

- [x] 3b.1 In `grafo/valori.py` applicare il design (decisione 3b):
  - riferimenti divisi in *campi* per nome della chiave, *testi* e *tutti*;
  - abbinamento della quantità al nutriente: unità dell'energia, «di <nutriente>», nutriente che precede sulla stessa riga senza altre quantità in mezzo.

  In `tests/test_valori.py`:
  - un test per ogni scenario del requisito "Abbinamento della quantità al nutriente";
  - `test_coincidenza_con_un_valore_piccolo` va sostituito dallo scenario del 01/12.

  Verifica: `python -m pytest`, l'intera suite

## 4. Base di partenza offline e prova con il modello reale

- [x] 4.1 **Base di partenza senza modello.** Con uno script temporaneo nello scratchpad, fuori dal repository, applicare `valori.controlla` alle risposte salvate nei file `casi_di_prova/risultati/*.jsonl`:
  - ricostruire i risultati degli strumenti rieseguendo `cerca_prodotto` e `verifica_allergeni` con gli stessi argomenti sul catalogo locale;
  - usare come cronologia i messaggi del caso.

  Registrare: risposte esaminate, quantità trovate, quantità non verificate, e per ciascuna se è un valore inventato o un falso positivo (letto a mano). Verifica: i numeri sono riportati nel diario. Se i falsi positivi superano circa il 5% delle quantità, fermarsi e riparlarne con l'utente prima del passo 4.2
- [x] 4.2 Con E4B caricato in LM Studio, eseguire la serie completa `python -m casi_di_prova.esegui`. Verifica: nessun caso "non superato" a causa di un falso positivo; ogni nota dei valori comparsa è letta e classificata
- [x] 4.3 Aggiornare `docs/agente.md`. Verifica: `git diff docs/agente.md` mostra tutte queste voci:
  - decisione D23 (controllo dei valori a fine turno, nota e log, casi di prova sempre attivi, alternative scartate);
  - voce di diario con base di partenza e serie completa;
  - compito #17 chiuso;
  - limiti noti: unità non riconosciute, coincidenze, calcoli segnalati;
  - aggiornamento della riga di D22 sul limite di `max_chiamate`.
- [x] 4.4 Commit su `feature/agente-valori`, merge `--no-ff` in `feature/agente` e push, previa conferma dell'utente

## Workflow follow-up

- Archiviare il change dopo il merge (`/openspec-archive-change`).
- Aggiornare `docs/HANDOFF.md`.
