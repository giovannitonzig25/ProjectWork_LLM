# Design

## Context

Perché e cosa: vedi `proposal.md`. Requisiti: `specs/ciclo-agente` e `specs/strumenti-prodotti`.

Stato attuale rilevante:
- `grafo/prompt.py`, `SYSTEM_PROMPT_AGENTE`:
  - la sezione "Uso degli strumenti" elenca gli strumenti da usare, ma non dice come ottenere il codice a barre;
  - la sezione "Dialogo" contiene «Se la richiesta è ambigua (ad esempio non è chiaro di quale prodotto si parla), chiedi un chiarimento invece di indovinare.».
- `mcp_prodotti/server.py`: la descrizione di `verifica_allergeni` elenca gli allergeni validi e gli esiti, ma non dice dove trovare il codice.
- Ricerche reali nel catalogo:
  - «baiocchi»: 3 prodotti, esito `ok`;
  - «Baiocchi Mulino Bianco», «kinder cards» e «oreo»: 1 prodotto ciascuna;
  - «yogurt»: `troppi_risultati` (7, oltre `CATALOGO_MAX_RISULTATI` = 5).
- Nel grafo, più `tool_calls` nello stesso messaggio del modello vengono eseguite in **un solo passo** del nodo strumenti (`nodo_strumenti` le scorre tutte). Il limite `MAX_PASSI` = 5 conta i passi, non le chiamate.
- Il test `tests/test_prompt.py` cerca nel prompt un frammento di testo per ogni regola della spec.

## Goals / Non-Goals

**Goals:**
- Il modello concatena `cerca_prodotto` → `verifica_allergeni` quando il prodotto è nominato senza codice, senza chiedere il codice all'utente.
- I casi "richiesta ambigua" e "troppe corrispondenze" continuano a chiedere un chiarimento.
- Il prompt si allunga il meno possibile: ogni token in più si paga in tempo su CPU.

**Non-Goals:**
- Cambiare il comportamento degli strumenti o il contratto 3 (l'alternativa C resta un ripiego).
- Esempi completi di dialogo nel prompt (alternativa D).
- Cambiare il router o il suo prompt.
- Garantire l'esito al 100%: con un modello locale la procedura nel prompt **aumenta la probabilità** che la catena di strumenti venga eseguita. Il risultato si misura nelle prove.

## Decisions

### 1. Procedura in "Uso degli strumenti", come elenco di passi brevi
Testo previsto (definitivo dopo le prove, con al massimo ritocchi di forma):

```
- Se l'utente nomina un prodotto senza codice a barre, NON chiedergli il codice e non
  inventarlo: cercalo tu con `cerca_prodotto` usando il nome, poi usa il `codice_a_barre`
  trovato con `verifica_allergeni`, nello stesso turno.
- Se `cerca_prodotto` trova più prodotti (esito `ok`), usa gli strumenti su ciascuno e
  riporta il risultato prodotto per prodotto; puoi chiamare `verifica_allergeni` per tutti
  i prodotti nello stesso passo. Solo con `troppi_risultati` mostra i candidati e chiedi
  di scegliere.
```

Il prompt rivolge le istruzioni al modello in seconda persona e con verbi all'imperativo, come il resto del testo. Il "NON" maiuscolo segnala il punto in cui il modello sbaglia oggi.

*Alternative*:
- una sola frase generica («usa `cerca_prodotto` per trovare il codice»): più corta, ma non copre il caso con più risultati, che sarebbe tornato a chiedere all'utente;
- un esempio completo con domanda e chiamate: più efficace con i modelli piccoli, ma costa molti token in un contesto di 8192 e il modello rischia di copiarlo alla lettera (Non-Goal).

### 2. Chiamate nello stesso passo per non sforare `MAX_PASSI`
Con «baiocchi oppure oreo», chiamando gli strumenti uno alla volta servirebbero fino a 6 passi: 2 ricerche più 4 verifiche, oltre il limite di 5. Il prompt suggerisce allora di chiamare `verifica_allergeni` per tutti i prodotti nello stesso passo, che il grafo già supporta. Se le prove mostrano comunque il limite raggiunto, si alza `MAX_PASSI` nel `.env` (configurazione, nessun codice) e lo si annota nel diario.

*Alternativa*: alzare subito il default di `MAX_PASSI`. È stata scartata per ora: il limite serve proprio a fermare i cicli, e prima si misura.

### 3. Definizione stretta di "ambigua" nella sezione "Dialogo"
La regola attuale diventa:

```
- Chiedi un chiarimento solo se la richiesta è davvero ambigua: nessun prodotto è
  identificabile dalla conversazione (ad esempio «Questo yogurt va bene?») oppure la
  ricerca restituisce `troppi_risultati`. Un prodotto indicato per nome, anche senza
  codice a barre, non è ambiguo: cercalo.
```

La regola esistente su `troppi_risultati` («mostra i candidati e chiedi di scegliere») si unisce a questa, per non ripetersi. Il requisito "Regole del system prompt su sicurezza e dialogo" resta soddisfatto: la regola sul chiarimento c'è ancora, ma è più precisa.

### 4. Una frase nella descrizione di `verifica_allergeni`
In `DESCRIZIONE_VERIFICA` si aggiunge, dopo la prima riga:

```
Serve il codice a barre: se l'utente nomina il prodotto senza codice, ricavalo prima con
`cerca_prodotto` (per nome); non chiederlo all'utente.
```

Il modello legge la descrizione proprio quando compila gli argomenti (Lez. 5). Così l'indicazione vale anche se un domani cambiasse il system prompt. La descrizione è testo del server MCP: cambia ciò che il client riceve, non il formato dei risultati (contratto 3 invariato).

### 5. Verifica con il modello reale, prima e dopo
- **Prima della modifica**: si riproduce il difetto con 3 domande, lanciate con `python -m grafo.prova`, che stampa strumenti e risposta. Si registrano strumenti chiamati, esito e tempo.
  1. «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi?» (3 risultati)
  2. «Le Kinder Cards contengono latte?» (1 risultato)
  3. «Sono allergico alla frutta a guscio: posso mangiare i Baiocchi o gli Oreo?» (più ricerche, rischio di superare il limite di passi)
- **Dopo la modifica**: le stesse 3 domande, più i 7 casi della gara con `gara_modelli.py` (fuori dal repository, vedi l'handoff), per controllare che le altre categorie non peggiorino: dati, combinato, vuoto, ambiguo, troppi, fuori ambito ×2.
- Criterio di successo:
  - domande 1–3: catena `cerca_prodotto` → `verifica_allergeni` senza chiedere il codice, almeno su 2 domande su 3 e in particolare sulla 1, che è lo scenario della spec;
  - 7 casi della gara: nessun peggioramento rispetto al 7/7 di D17.
  - Se il criterio non è raggiunto, ci si ferma e si valuta l'alternativa C con l'utente.

## Risks / Trade-offs

- [Più testo nel prompt rende ogni chiamata un po' più lenta su CPU] → Circa 6 righe in più, misurate con i tempi delle prove.
- [Il modello potrebbe smettere di chiedere chiarimenti anche quando servono, cioè «questo yogurt»] → La definizione indica esplicitamente quel caso. Il caso "ambiguo" della gara lo verifica.
- [Con 3 prodotti trovati, la risposta si allunga] → È il comportamento scelto (verificare tutti). La risposta resta in elenco o tabella.
- [Comportamento ancora instabile con temperatura 0 e formulazioni diverse] → Si prova con 3 formulazioni diverse. Il limite residuo va nei limiti noti per il rapporto di valutazione.
- [`prompt.py` è un file "caldo"] → Modifica concordata con il responsabile della parte e casi di prova rifatti, come chiede la regola.
