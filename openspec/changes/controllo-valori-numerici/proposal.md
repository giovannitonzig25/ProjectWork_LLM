# Proposal

## Why

La Spec §4.5 chiede che valori nutrizionali e allergeni compaiano nella risposta solo se presenti nei risultati degli strumenti. Oggi lo garantisce solo il system prompt: il 01/12 il modello ha scritto «0 g di zuccheri» per una Coca-Cola Zero prendendo il valore dalla memoria (compito #16), e il caso di prova risultava comunque "superato". D22 ha ridotto il problema nel caso `troppi_risultati`, ma un valore inventato **senza altre chiamate** non viene rilevato da nessun controllo del codice (limite noto in `docs/agente.md`, compito #17). Le citazioni hanno già un controllo deterministico a fine turno (D14); i valori numerici no.

## What Changes

- Nuovo controllo deterministico a fine turno, nel nodo `controllo_finale` del grafo, accanto a quello delle citazioni: ogni quantità con unità di misura scritta nella risposta (ad esempio «35 g», «0,445 g», «510 kcal») deve corrispondere a un valore presente nei risultati degli strumenti del turno o nei messaggi precedenti della conversazione, con la tolleranza dovuta all'arrotondamento.
- Se ci sono valori non verificati il testo del modello **resta invariato**: in fondo si aggiunge una nota che li elenca e invita a verificare l'etichetta (come D14 per le citazioni), e l'esito va nel log con una riga dedicata.
- Nei casi di prova il controllo è **sempre attivo**: un valore non verificato rende il caso "non superato", senza dichiararlo in `casi.json`. L'esito si legge dal log, come già avviene per la categoria del router.
- Il contratto 2 (`POST /chat`) **non cambia**: la nota fa parte del campo `risposta`.

Fuori perimetro: lettere del Nutri-Score, esiti degli allergeni («presente», «tracce») e numeri senza unità di misura (ad esempio «5 porzioni»). Restano affidati al system prompt e alla lettura delle risposte.

## Capabilities

### New Capabilities
- `controllo-valori`: verifica deterministica, a fine turno, che le quantità con unità di misura della risposta provengano dai risultati degli strumenti o dalla conversazione; nota per i valori non verificati e riga di log dell'esito.

### Modified Capabilities
- `casi-di-prova`: il requisito "Esito calcolato dal codice" aggiunge un controllo sempre attivo sui valori non verificati, letto dal log del turno.

## Impact

- Codice: nuovo modulo `agente/grafo/valori.py`; `agente/grafo/grafo.py` (nodo `controllo_finale`); `agente/casi_di_prova/esegui.py` e `valuta.py`.
- Test: nuovi test del modulo, test del grafo con modello finto, test dei casi di prova.
- Documentazione: `docs/agente.md` (decisione D23, diario, limiti noti, #17), `agente/README.md`.
- Nessuna nuova dipendenza, nessuna modifica a contratti, prompt, strumenti MCP o configurazione.
- Rischio principale: **falsi positivi** (un valore corretto ma scritto in modo diverso, ad esempio convertito in kJ o arrotondato in modo inatteso), che aggiungerebbero una nota inutile. Si misurano rieseguendo la serie completa dei casi di prova.
