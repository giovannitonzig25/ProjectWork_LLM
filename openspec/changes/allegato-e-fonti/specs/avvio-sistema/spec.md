## ADDED Requirements

### Requirement: Ricerca nelle linee guida dal container dell'agente
Il servizio `agente` SHALL raggiungere Qdrant come `http://qdrant:6333` e il modello di embedding di LM Studio sull'host tramite `host.docker.internal`, con indirizzi fissati nel compose che prevalgono sul `.env`. L'agente SHALL partire dopo il servizio `qdrant`. Il README SHALL descrivere il popolamento della collezione, da eseguire una volta dall'host verso la porta 6333.

#### Scenario: Indirizzi della ricerca nel container
- **GIVEN** un `.env` con `QDRANT_URL` ed `EMBEDDING_BASE_URL` verso `localhost`, per l'ingestion dall'host
- **WHEN** si avvia il sistema con il compose
- **THEN** nel container dell'agente `QDRANT_URL` vale `http://qdrant:6333` ed `EMBEDDING_BASE_URL` vale `http://host.docker.internal:1234/v1`

#### Scenario: Collezione popolata una volta
- **GIVEN** il README seguito su una macchina nuova, con l'ingestion eseguita dall'host
- **WHEN** si eseguono `docker compose down` e poi `docker compose up`
- **THEN** la collezione è ancora in Qdrant e non serve ripetere l'ingestion
