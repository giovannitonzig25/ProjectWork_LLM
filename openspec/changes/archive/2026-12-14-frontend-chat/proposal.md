# Proposal

## Why

Il backend delle conversazioni è pronto (change `backend-chat`), ma manca l'interfaccia web richiesta dalla Spec §5.1: una pagina con l'elenco delle conversazioni a sinistra e la conversazione selezionata a destra, usabile da chi non conosce il progetto (Lez. 6 step 8). È il secondo passo della parte Applicazione. Il compose (tappa 3) ha bisogno sia del backend sia del frontend.

## What Changes

- Nuovo **frontend Streamlit** in `app/frontend/`, che comunica **solo** con il backend tramite il suo indirizzo configurato:
  - barra laterale: pulsante "Nuova conversazione", elenco delle conversazioni dalla più recente con quella aperta evidenziata, pulsante per eliminare una conversazione;
  - area della conversazione: messaggi in ordine cronologico, utente e agente distinguibili, risposte in Markdown, fonti sotto la risposta che le cita, riquadro espandibile con gli strumenti usati, messaggi di errore evidenziati;
  - campo di testo con invio anche tramite il tasto Invio. Se nessuna conversazione è aperta, il primo messaggio ne crea una.
- **Attesa della risposta**: indicatore di attesa e **tutti i comandi disattivati** finché il turno dell'agente non finisce (fino a circa 10 minuti).
- **Errori comprensibili**: se il backend o il database non rispondono compare un avviso e l'interfaccia resta utilizzabile. Gli errori dell'agente compaiono nella conversazione come messaggi di errore.
- **Configurazione fuori dal codice**: indirizzo del backend e timeout da variabili d'ambiente.
- **Test senza browser e senza backend**: chiamate HTTP con `httpx.MockTransport`, pagina con lo strumento di test di Streamlit (`AppTest`).

## Capabilities

### New Capabilities
- `interfaccia-chat`: l'interfaccia web della chat. Comprende elenco, creazione, apertura ed eliminazione delle conversazioni, visualizzazione dei messaggi (Markdown, fonti, strumenti, errori), invio con attesa bloccante e gestione degli errori di comunicazione con il backend.

### Modified Capabilities
(nessuna)

## Impact

- **Codice nuovo**: `app/frontend/` (pagina Streamlit, client del backend, configurazione, test), `app/frontend/requirements.txt`.
- **Configurazione**: nuove variabili in `.env.example` (indirizzo del backend, timeout verso il backend).
- **Dipendenze**: `streamlit` (nuova: il frontend è a tecnologia libera, Spec §1.1 e Lez. 6; da comunicare al gruppo), `httpx` e `pytest` alle stesse versioni del backend.
- **Contratti**: il frontend usa l'API del backend così come documentata in OpenAPI (change `backend-chat`). Nessuna modifica ai contratti del gruppo.
- **Altre parti**: nessuna modifica al codice di Agente, Retrieval o backend.
- **Fuori perimetro** (tappe successive o facoltativo): Dockerfile del frontend e `docker-compose.yml` (tappa 3), streaming della risposta e rinomina delle conversazioni (Spec §5.3), tema grafico personalizzato.
