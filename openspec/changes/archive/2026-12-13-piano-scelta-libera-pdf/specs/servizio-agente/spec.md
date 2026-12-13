# Spec Delta

## MODIFIED Requirements

### Requirement: Turno di conversazione via HTTP
Il servizio SHALL esporre `POST /chat`. Il corpo contiene `messaggi`, cioè la cronologia della sola conversazione corrente, nel formato d'ingresso del contratto 2.

La risposta ha sempre il formato d'uscita del contratto 2: `risposta`, `fonti`, `strumenti`, `errore` e `allegato`. `allegato` MUST essere sempre presente: vale `null`, oppure è un oggetto con `nome`, `tipo` (tipo MIME) e `contenuto_base64`.

Il servizio MUST NOT conservare stato tra una richiesta e l'altra.

#### Scenario: Turno riuscito
- **WHEN** il backend invia a `POST /chat` una cronologia valida e il modello risponde
- **THEN** la risposta ha HTTP 200, `errore` nullo, `risposta` non vuota, `fonti` e `strumenti` (anche liste vuote) e il campo `allegato`

#### Scenario: Richiesta fuori ambito
- **WHEN** l'ultimo messaggio chiede il meteo
- **THEN** la risposta ha HTTP 200, `errore` nullo, una `risposta` di rifiuto motivato e `allegato` nullo

#### Scenario: Richieste indipendenti
- **WHEN** si inviano due richieste con cronologie di conversazioni diverse
- **THEN** la seconda risposta non contiene strumenti, fonti né allegati della prima

#### Scenario: Piano con allegato
- **WHEN** l'ultimo messaggio chiede un piano alimentare con tutti i dati
- **THEN** la risposta ha HTTP 200 e `allegato` con `nome` = `piano-alimentare.pdf`, `tipo` = `application/pdf` e `contenuto_base64` non vuoto

#### Scenario: Errore con allegato nullo
- **WHEN** il modello non è raggiungibile
- **THEN** la risposta di errore contiene `allegato` nullo, insieme a `errore` con codice e messaggio
