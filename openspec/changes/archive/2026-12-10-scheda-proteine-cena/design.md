# Design

## Context

Il calcolo dei macronutrienti è in `mcp_scheda/calcolo.py`: proteine = `proteine_g_per_kg` × peso, grassi = `grassi_percentuale` dell'energia, carboidrati per differenza, con un avviso fuori dall'intervallo 45–60%. La composizione dei pasti è in `config/ripartizione.json`. `Compositore._ripartisci` divide le kcal tra i componenti a quota e passa le kcal avanzate agli alimenti che non hanno ancora raggiunto la porzione massima.

Motivazione: `proposal.md`.

## Goals / Non-Goals

**Goals:** carboidrati dentro l'intervallo LARN per i profili tipici; cena vicina alla quota, senza porzioni irrealistiche.

**Non-Goals:** modificare le percentuali dei pasti o i livelli di attività; obiettivi diversi dal mantenimento del peso.

## Decisions

### 1. Proteine come percentuale dell'energia, con il minimo per kg
`proteine = max(round(proteine_g_per_kg × peso), round(fabbisogno × proteine_percentuale / 100 / 4))`. Con 2654 kcal si ottengono 100 g invece di 63, e i carboidrati scendono dal 61% al 55%. Il minimo per kg protegge le persone pesanti con fabbisogno basso.
- *Alternativa scartata*: grassi al 35%. Avrebbe spostato l'eccesso sui grassi, al limite LARN, lasciando comunque le proteine al minimo.
- *Alternativa scartata*: proteine a 1,2–1,5 g/kg. È un valore da sportivi, non un riferimento LARN per adulti sani.

### 2. Secondo cereale a cena
Il componente `{nomi: ["riso"], gruppi: ["cereali"], quota: 0.3, max_porzioni: 1.5}` usa il meccanismo che già evita gli alimenti usati in giornata. Con il pesce magro al massimo, le kcal avanzate vanno a pane e riso.
- *Alternativa scartata*: alzare il limite del pesce a 3 porzioni. Si arriverebbe a 450 g di merluzzo, una porzione irrealistica.
- *Alternativa scartata*: più olio. Concentrerebbe le kcal nei grassi.

## Risks / Trade-offs

- [Con allergia al glutine due cereali su tre diventano riso] → È accettabile: il riso è senza glutine e la varietà della giornata resta.
- [La percentuale di proteine al 15% è un valore indicativo, non un LARN] → È indicata nelle `fonti` come valore indicativo; il minimo resta quello LARN.
