# Proposal

## Why

Provando il sistema integrato dall'interfaccia (15/12/2026), il fabbisogno del piano alimentare è risultato troppo alto. Per un uomo di 30 anni, 95 kg e 176 cm, che si allena 4 volte a settimana, il piano dava 3315 kcal: massa grassa stimata al 17%, Katch-McArdle e moltiplicatore 1,6. La tabella di riferimento scelta dal gruppo (`docs/tabella_fabbisogno_calorico_completo.md`) dà 2600–2800 kcal. Il piano inoltre era solo di mantenimento e partiva senza chiedere l'obiettivo. Alberto ha deciso che il fabbisogno segue la tabella, comprese le correzioni per età, stile di vita e obiettivo, e che l'agente chiede i dati che mancano prima di comporre il piano.

## What Changes

- **BREAKING (strumento MCP interno)**: `calcola_fabbisogno` non usa più Mifflin-St Jeor, Katch-McArdle e i LAF LARN. Il fabbisogno si calcola in tre passi:
  1. valore centrale della cella della tabella per sesso, fascia di peso e fascia di altezza, con la correzione per età;
  2. correzione per lo stile di vita;
  3. correzione per l'obiettivo.

  I parametri diventano `peso_kg`, `altezza_cm`, `eta`, `sesso`, `allenamenti_settimana`, `lavoro_fisico`, `obiettivo`. Spariscono `attivita`, `si_allena` e i campi della massa grassa.
- Il **livello di attività** (sedentario, leggermente attivo, moderatamente attivo, molto attivo, estremamente attivo) lo decide il codice da due dati che il modello estrae: allenamenti a settimana e lavoro fisicamente impegnativo (sì/no, «no» se non detto).
- **Obiettivi**: mantenimento, perdere peso (riga «Dimagrimento / Definizione»), ricomposizione corporea, aumento della massa muscolare. La ripartizione dei macronutrienti segue la tabella per ogni obiettivo. Il dimagrimento rapido e l'aumento di peso rapido restano **fuori**.
- **Domande prima del piano**: età, sesso, peso, altezza, allenamenti a settimana e obiettivo diventano obbligatori. Se ne manca uno, il codice risponde con un solo messaggio fisso che elenca quelli mancanti, con la riga facoltativa sul lavoro fisico e quella sulle allergie. Sparisce l'invito sulla massa grassa.
- **Massa grassa messa da parte**: non si estrae e non si usa, né nel calcolo né nelle esclusioni. Resta un'estensione futura (piano più specifico nelle quantità e nell'obiettivo).
- **Rinvio al medico**:
  - BMI sotto 17 o da 35 in su;
  - celle «—» della tabella;
  - combinazioni senza senso: sottopeso che vuole perdere peso; aumento della massa o ricomposizione senza allenamento; aumento della massa con BMI da 30 in su.

  Restano i rinvii per età, patologie, gravidanza e allattamento. Con BMI fuori da 18,5–25, il piano contiene l'invito a sentire un medico.
- **Fuori tabella**: per peso o altezza sotto la prima fascia si usa la fascia più vicina, con un avviso nel piano. Le righe aperte («oltre 95 kg», «oltre 85 kg») usano il valore indicato, con un avviso che è un minimo.
- Piano, PDF e avvertenza non dicono più «mantenimento del peso» fisso: indicano l'obiettivo, il livello di attività e la fonte (la tabella).
- Il router tratta come `scheda` anche le richieste di piano per perdere peso, per la massa o con un obiettivo cambiato dopo un piano, per adulti sani.

## Capabilities

### New Capabilities
<!-- nessuna -->

### Modified Capabilities
- `strumenti-scheda`: il calcolo del fabbisogno passa alla tabella, con livello di attività, obiettivo e macronutrienti per obiettivo; nuove esclusioni; via la composizione corporea e la quota fissa delle proteine.
- `scheda-alimentare`: nuovi dati estratti (allenamenti, lavoro fisico, obiettivo), nuovo messaggio dei dati mancanti, rinvio con i nuovi motivi, avvertenza e piano con l'obiettivo, via la composizione corporea nel piano.
- `router-ambito`: piani con obiettivo (perdere peso, massa, ricomposizione) e cambio di obiettivo restano `scheda`.

## Impact

- **Codice**: `agente/mcp_scheda/calcolo.py`, `agente/mcp_scheda/server.py` (firma e descrizione dello strumento), `agente/grafo/scheda.py` (profilo, domande, testi del fabbisogno), `agente/grafo/prompt.py` (avvertenza), `agente/grafo/piano_pdf.py` (riquadro del fabbisogno), `agente/config/ambito.txt`.
- **Configurazione**: nuovo file `agente/config/fabbisogno.json` con la tabella, le correzioni, le soglie di BMI e la ripartizione per obiettivo. Da `config/ripartizione.json` si tolgono i parametri non più usati (LAF, Katch-McArdle, composizione).
- **Test**: `agente/tests/` del calcolo, della scheda e del server; casi di prova del piano in `agente/casi_di_prova/casi.json` (aggiunta dell'obiettivo, casi nuovi per la domanda, per un obiettivo e per un rinvio).
- **Documentazione**: `docs/agente.md` (decisione D33, che sostituisce D29 e la parte di D27 sulla composizione corporea), `agente/README.md`, README principale. La tabella `docs/tabella_fabbisogno_calorico_completo.md` entra nel repository come fonte.
- **Contratti**: il contratto 2 (applicazione ⇄ agente) non cambia. La proposta D29 (`feature/agente-obiettivi`) è assorbita da questo change: va avvisato il compagno che doveva svilupparla.
- **Nessuna libreria nuova.**
