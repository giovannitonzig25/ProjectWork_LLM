# Spec Delta

## MODIFIED Requirements

### Requirement: Acquisizione una tantum e ripetibile
Lo script SHALL salvare il catalogo in un file di database locale escluso da Git. Se il catalogo esistente è già completo e contiene tutti i codici extra, lo script MUST terminare senza inviare richieste, salvo richiesta esplicita di aggiornamento. Se è completo ma mancano codici extra, MUST scaricare solo quei prodotti, senza ricerche per categoria. Un aggiornamento MUST NOT duplicare prodotti.

#### Scenario: Catalogo già presente
- **WHEN** lo script viene avviato, il catalogo soddisfa già il contenuto minimo e contiene tutti i codici extra
- **THEN** termina dicendo che il catalogo è già presente e non invia richieste a Open Food Facts

#### Scenario: Codice extra mancante
- **WHEN** il catalogo è completo e `codici_extra.txt` contiene un codice assente dal database
- **THEN** lo script invia una sola richiesta "prodotto" per quel codice, nessuna ricerca per categoria, e lo aggiunge al catalogo lasciando invariati gli altri prodotti

#### Scenario: Aggiornamento esplicito
- **WHEN** lo script viene avviato con l'opzione di aggiornamento su un catalogo esistente
- **THEN** a fine esecuzione ogni codice a barre compare una sola volta nel catalogo
