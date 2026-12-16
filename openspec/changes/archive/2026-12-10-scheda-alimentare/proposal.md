# Proposal

## Why

I requisiti minimi della parte Agente sono completi (245 test, 11 casi di prova superati su 11 eseguibili), e si vuole aggiungere una funzione oltre la specifica: una **bozza di scheda alimentare giornaliera per un adulto sano**, costruita dai dati personali dichiarati in chat (età, sesso, peso, altezza, attività, allergeni) e dai dati del progetto. La Spec §4.5 vieta solo indicazioni mediche, diagnosi e **diete per patologie**: una scheda di mantenimento per un adulto sano è ammessa, purché i casi a rischio vengano rinviati al medico.

Oggi la funzione manca del tutto e non si può ottenere con il ciclo libero dell'agente: con il modello scelto (Gemma 4 E4B, contesto 8192, CPU) servirebbero 12–15 chiamate agli strumenti contro un `MAX_PASSI` di 5, si supererebbero il contesto e il `TURNO_TIMEOUT`, e un modello da 4B non concatena in modo affidabile così tante chiamate.

## What Changes

- **Router a tre categorie**: oltre a `in_ambito` e `fuori_ambito`, il router riconosce `scheda` (richiesta di una scheda o di un piano alimentare personale). Le diete per patologie restano `fuori_ambito`.
- **Nuovo ramo `scheda` del grafo**, una **procedura fissa eseguita dal codice**, non guidata dal modello:
  1. il modello estrae i dati personali dalla cronologia con output strutturato;
  2. il codice decide se mancano dati (e li chiede con un testo fisso) o se il caso va rinviato al medico (minore età, gravidanza o allattamento, BMI fuori dall'intervallo ammesso, patologie dichiarate);
  3. il codice chiama gli strumenti in ordine fisso: fabbisogno, alimenti generici, prodotti del catalogo con verifica degli allergeni e linee guida se disponibili;
  4. il modello scrive la scheda in Markdown a partire da una bozza JSON già calcolata;
  5. il controllo finale applica i controlli esistenti di citazioni (D14) e valori (D23) e aggiunge un'avvertenza fissa.
- **Seguito deterministico**: se l'ultimo messaggio dell'assistente è la richiesta fissa dei dati mancanti, il turno successivo entra nel ramo `scheda` senza passare dal router.
- **Nuovo server MCP `scheda`** (stdio, nel container dell'agente) con due strumenti:
  - `calcola_fabbisogno`: Mifflin-St Jeor per il dispendio a riposo, livelli di attività LARN, macronutrienti e ripartizione nei pasti, esclusioni per età o BMI;
  - `cerca_alimento`: legge una tabella di alimenti generici con i valori delle Tabelle di composizione CREA.
- **Strumenti separati per ramo**: il ciclo dell'assistente continua a ricevere solo gli strumenti di oggi. Prompt, ciclo e strumenti dell'assistente restano invariati.
- **Tre nuovi casi di prova**, nelle tipologie esistenti: scheda completa in un turno, scheda con dati in due turni, scheda con una patologia dichiarata.
- Il contratto 2 (`POST /chat`) **non cambia**: la scheda arriva nel campo `risposta`; gli strumenti del ramo compaiono in `strumenti`.

Fuori perimetro:
- obiettivi diversi dal mantenimento del peso (dimagrimento, aumento di massa);
- piani su più giorni;
- ricette;
- la modifica del catalogo dei prodotti (contratto 3) e del server `prodotti`.

## Capabilities

### New Capabilities
- `scheda-alimentare`: ramo del grafo che raccoglie i dati personali dalla conversazione, applica le esclusioni con rinvio al medico, compone in modo deterministico la scheda di un giorno e la fa redigere al modello con i controlli finali e l'avvertenza.
- `strumenti-scheda`: server MCP `scheda` con `calcola_fabbisogno` e `cerca_alimento`, la tabella degli alimenti generici e i parametri di calcolo in configurazione.

### Modified Capabilities
- `router-ambito`: la classificazione passa da due a tre categorie (`scheda` in più), con il seguito deterministico per i dati chiesti al turno precedente. Le diete per patologie restano fuori ambito.
- `ciclo-agente`: gli strumenti dei server MCP si dividono tra il ciclo dell'assistente e il ramo `scheda` secondo un elenco in configurazione, così che il modello dell'assistente non riceva gli strumenti della scheda.

## Impact

- **Codice**:
  - nuovi: `agente/mcp_scheda/` (server, calcoli, tabella) e `agente/grafo/scheda.py`;
  - modificati: `agente/grafo/grafo.py` (router, ramo, divisione degli strumenti), `agente/grafo/configurazione.py`, `agente/grafo/prompt.py` (solo testi nuovi del ramo).
- **Configurazione**:
  - `agente/config/ambito.txt`, `agente/config/mcp_server.json`;
  - nuovi `agente/config/alimenti.json` e `agente/config/ripartizione.json`;
  - nuove variabili in `.env.example`.
- **Dati**: la tabella degli alimenti contiene valori presi dalle Tabelle di composizione degli alimenti CREA. I valori li inserisce e verifica a mano l'utente, non vengono generati.
- **Test e prove**:
  - nuovi test (calcoli, tabella, server, ramo, router) con LLM e strumenti finti;
  - 3 casi nuovi in `casi_di_prova/casi.json`;
  - ripetizione della serie completa dei casi, perché il router cambia.
- **Documentazione**:
  - `docs/agente.md` (decisione D25, diario, #19);
  - `agente/README.md`;
  - `docs/contratti.md` (nuovi strumenti, solo come informazione; il contratto 2 non cambia), da comunicare al gruppo.
- **Nessuna nuova dipendenza.** Il `Dockerfile` copia già tutta `agente/`.
- **Rischi**:
  - il router a tre categorie può peggiorare la classificazione dei casi esistenti: si misura con la serie completa e si corregge `ambito.txt` prima di andare avanti;
  - la redazione della scheda è un testo lungo, quindi il tempo del turno va misurato rispetto a `TURNO_TIMEOUT`.
