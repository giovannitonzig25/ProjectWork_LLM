# Proposal

## Why

Il catalogo reale ha 60 prodotti e nessuno ha dati sugli allergeni "non verificabili". L'esito `non verificabile`, che la specifica chiede di gestire (Spec §4.4, "dati allergeni mancanti"), quindi non si vede mai sui dati reali e non si può mostrare in un caso di prova.

Per aggiungere un prodotto scelto a mano bisogna oggi rilanciare lo script con `--aggiorna`. Così però si riscaricano tutte le categorie, e le ricerche di Open Food Facts possono restituire prodotti diversi: cambierebbero anche i prodotti già usati nei casi di prova (Baiocchi, Kinder Cards, Oreo).

## What Changes

- Lo script di acquisizione, anche quando il catalogo è già completo, scarica i codici di `codici_extra.txt` **che mancano nel database**, con una sola richiesta per prodotto e nessuna ricerca per categoria. Se non manca nulla, continua a non inviare richieste.
- Si aggiunge a `codici_extra.txt` un prodotto reale con gli ingredienti non completati su Open Food Facts, nella categoria biscotti o in un'altra categoria del catalogo. Il suo `verifica_allergeni` dà quindi `non verificabile`. Il codice si individua con una ricerca su Open Food Facts quando il servizio risponde: il 01/12/2026 la ricerca restituiva HTTP 503.
- `agente/README.md` riporta il prodotto tra quelli utili ai casi di prova e il comando per aggiungere un codice extra senza `--aggiorna`.

## Capabilities

### New Capabilities
Nessuna.

### Modified Capabilities
- `catalogo-prodotti`: il requisito "Acquisizione una tantum e ripetibile" ammette, con il catalogo completo, il download dei soli codici extra mancanti.

## Impact

- **Codice**: `agente/catalogo/acquisizione.py` (funzioni `main` e `acquisisci`), `agente/catalogo/codici_extra.txt`, test in `agente/tests/test_acquisizione.py`.
- **Rete**: da una a poche richieste "prodotto" (limite 15 al minuto), solo quando un codice extra manca. Il primo avvio del container si comporta allo stesso modo.
- **Contratti**: nessuna modifica. Lo schema del catalogo (contratto 3) resta invariato.
- **Altre parti**: nessuna.
