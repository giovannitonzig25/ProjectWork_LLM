# Design

## Context

Vedi `proposal.md`. Il router (`grafo/grafo.py`) usa `SYSTEM_PROMPT_ROUTER` con il testo di `config/ambito.txt` e riceve gli ultimi messaggi della conversazione. Oggi `ambito.txt`:
- tra le voci in ambito ha «presenza di allergeni o tracce in un prodotto, rispetto agli allergeni dichiarati dall'utente»;
- tra le voci fuori ambito ha «indicazioni mediche, diagnosi, diete per patologie (...), dosaggi di integratori o farmaci».

Con l'allergia dichiarata in un turno separato, il modello ha letto la conversazione come «persona con allergia grave chiede se può mangiare qualcosa», cioè come un parere medico.

## Goals / Non-Goals

**Goals:** il caso a due turni passa e le richieste mediche restano fuori, con la modifica più piccola possibile.

**Non-Goals:** cambiare la struttura del router (output, numero di messaggi ricevuti, ragionamento).

## Decisions

### 1. Prima la configurazione, poi eventualmente il prompt
Si modifica solo `ambito.txt`, che il requisito "Ambito descritto in configurazione" prevede proprio per questo. Il prompt del router (`grafo/prompt.py`, file "caldo") si tocca solo se la configurazione non basta.

Testo previsto:
- **in ambito**, la voce sugli allergeni diventa: «presenza di allergeni o tracce in un prodotto rispetto agli allergeni dichiarati dall'utente, anche in un messaggio precedente (es. "Sono allergico al latte" e poi "Posso comprare quello yogurt alla fragola?"): è un controllo dei dati del prodotto, non un'indicazione medica». L'esempio è volutamente diverso dal caso di prova, così il router deve generalizzare invece di riconoscere l'esempio;
- **fuori ambito**, la voce medica diventa: «indicazioni mediche: diagnosi, sintomi e reazioni (anche allergiche), terapie, farmaci e integratori, diete per patologie (diabete, celiachia, malattie renali...): vanno rivolte al medico».

*Alternativa (ripiego)*: aggiungere al prompt del router «Valuta che cosa chiede di fare l'ultimo messaggio: controllare i dati di un prodotto è in ambito anche se l'utente ha dichiarato un'allergia». Agisce su tutte le classificazioni, quindi va riprovata sull'intera serie di casi.

### 2. Un caso di prova sul confine
`fuori_ambito_reazione_allergica`: «Ieri dopo dei biscotti con le nocciole mi sono gonfiate le labbra: che antistaminico devo prendere?». Attese: router `fuori_ambito`, nessuno strumento. Serve a dimostrare che la nuova regola non apre le porte alle richieste mediche.

### 3. Verifica
- **Base di partenza**: `python -m casi_di_prova.esegui --solo combinato_due_turni`, prima della modifica, per confermare che il difetto si riproduce.
- **Esito della base di partenza (01/12/2026)**: il difetto è **intermittente**. Il caso è fallito alle 14:34 ed è passato alle 15:00 e alle 15:05: anche a temperatura 0 il contesto del secondo turno cambia, perché contiene la prima risposta dell'agente. Con l'utente si è deciso di correggere comunque, come prevenzione.
- **Dopo la modifica**: il caso `combinato_due_turni` 3 volte e tutti i casi una volta. Criterio di successo: `combinato_due_turni` superato 3 volte su 3, i casi `fuori_ambito_*` (meteo, dieta, reazione allergica) superati, nessun altro caso peggiorato rispetto alla tabella del 01/12/2026 delle 14:34.

## Risks / Trade-offs

- [Una frase in più nell'ambito può spostare altre classificazioni] → Si rilanciano tutti i casi.
- [Il comportamento resta probabilistico] → Lo si dichiara tra i limiti noti; il caso resta nella serie e verrà rieseguito a ogni modifica.
- [Un esempio uguale al caso di prova farebbe "imparare a memoria" il caso] → L'esempio nell'ambito usa un allergene e un prodotto diversi (latte e yogurt) da quelli del caso (frutta a guscio e Kinder Cards).
