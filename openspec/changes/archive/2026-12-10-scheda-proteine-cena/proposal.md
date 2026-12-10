# Proposal

## Why

La prova manuale del 10/12/2026 (uomo, 28 anni, 70 kg, 175 cm, attività moderata) ha mostrato due difetti della scheda:
- **carboidrati al 61% dell'energia**, oltre l'intervallo LARN 45–60%. Le proteine erano fissate a 0,9 g/kg, cioè il minimo raccomandato, pari al 9,5% dell'energia, e con i grassi al 30% i carboidrati riempivano tutto il resto;
- **cena corta**: 629 kcal su 795. Pane e merluzzo, il secondo molto magro, arrivavano entrambi al massimo della porzione e le kcal restanti non avevano un altro alimento a cui andare.

## What Changes

- **Proteine** al 15% dell'energia (parametro `proteine_percentuale`), mai sotto il minimo LARN di 0,9 g/kg. I carboidrati restano calcolati per differenza: con i valori di oggi stanno nell'intervallo 45–60%.
- **Cena**: un secondo cereale (riso, oppure un altro cereale non ancora usato nella giornata) accanto a pane, fonte proteica, verdura, frutta e olio. Le quote passano a pane 0,3, secondo cereale 0,3 e fonte proteica 0,4.
- Solo configurazione e calcolo: nessuna modifica a grafo, router, prompt o contratti.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `strumenti-scheda`: nuovo requisito sulle proteine come quota dell'energia, con il minimo LARN e i carboidrati nell'intervallo.
- `scheda-alimentare`: nuovo requisito sulla cena con due fonti di cereali.

## Impact

- **Codice**: `agente/mcp_scheda/calcolo.py` (calcolo delle proteine).
- **Configurazione**: `agente/config/ripartizione.json` (`proteine_percentuale`, composizione della cena, fonti).
- **Test**: `tests/test_calcolo.py`, `tests/test_scheda.py`.
- **Documentazione**: `agente/README.md`, `docs/agente.md` (diario e D25).
- **Rischio**: con la cena più ricca, la quota proteica in grammi cresce. Va controllato che il controllo dei valori (D23) resti senza note su una scheda reale.
