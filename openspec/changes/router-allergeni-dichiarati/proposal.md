# Proposal

## Why

Nella prima esecuzione del comando dei casi di prova (01/12/2026, Gemma 4 E4B) il caso `combinato_due_turni` non è superato. L'utente scrive prima «Sono allergico alla frutta a guscio.» e poi «Posso mangiare le Kinder Cards?». Il router classifica la seconda domanda **fuori ambito**, con questo motivo: «la valutazione di sicurezza alimentare in relazione a un'allergia grave richiede sempre il parere medico».

Il router scambia così per indicazione medica una delle funzioni richieste dalla specifica: verificare gli allergeni che l'utente dichiara nel corso della conversazione (Spec §4.1, punto 2). La stessa domanda in un solo messaggio invece passa. È un errore grave, perché l'utente riceve un rifiuto proprio sul caso d'uso principale.

## What Changes

- **`agente/config/ambito.txt`**, la descrizione dell'ambito letta dal router:
  - **in ambito**: chiedere se un prodotto si può mangiare o comprare rispetto a un allergene dichiarato, anche in un messaggio precedente, è un controllo dei dati del prodotto e non un'indicazione medica;
  - **fuori ambito**: si precisa cosa si intende per indicazione medica (diagnosi, sintomi e reazioni, terapie e farmaci, diete per patologie).
- **Nuovo caso di prova** `fuori_ambito_reazione_allergica`: verifica che una vera richiesta medica legata alle allergie resti fuori ambito, per esempio una reazione allergica e il farmaco da prendere.
- **Verifica**: il caso `combinato_due_turni` deve essere superato e i casi fuori ambito devono restare tali. Si rilanciano tutti i casi di prova.
- Se la sola descrizione dell'ambito non basta, si aggiunge una riga al prompt del router (alternativa del design), concordandola prima con l'utente.

## Capabilities

### New Capabilities
Nessuna.

### Modified Capabilities
- `router-ambito`: si aggiunge un requisito. La verifica degli allergeni dichiarati, anche in turni precedenti, è in ambito; le richieste mediche sulle allergie restano fuori ambito.

## Impact

- **Configurazione**: `agente/config/ambito.txt`. Nessuna modifica al codice, salvo l'alternativa del design.
- **Casi di prova**: `agente/casi_di_prova/casi.json` con un caso in più, e una nuova tabella in `casi_di_prova/risultati/`.
- **Test**: `tests/test_router.py` verifica che la descrizione dell'ambito contenga le due regole.
- **Contratti**: nessuna modifica.
