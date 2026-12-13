# Design

## Context

Il ramo `scheda` (D25, D26) funziona in quattro passi:
- `estrai_profilo` estrae un `ProfiloUtente` strutturato e `controlla_profilo` lo verifica;
- `componi_scheda` chiama gli strumenti in ordine fisso;
- `redigi` fa scrivere al modello l'introduzione dal `riepilogo(bozza)` e aggiunge `tabelle_markdown(bozza)`;
- `controllo_finale` verifica citazioni (D14) e valori (D23) e aggiunge l'avvertenza.

La bozza entra nello stato come `ToolMessage`. È il riferimento dei valori: un numero «N g/kcal» della risposta deve comparire lì o nei risultati degli strumenti.

Pezzi già pronti da riusare:
- in `grafo/scheda.py`: `volte_settimanali`, `livello_piu_vicino`, `calendario`, `_ripartisci`, `_ammessi_catalogo`, `candidati_tabella`, `nomina`;
- in `config/ripartizione.json`: la Tabella 9.1 con gli abbinamenti.

`calcola_fabbisogno` (`mcp_scheda/calcolo.py`) usa sempre Mifflin-St Jeor ed esclude con BMI ≥ 30. Il contratto 2 restituisce `risposta`, `fonti`, `strumenti`, `errore`. `/chat` restituisce il dizionario di `esegui_turno` così com'è.

Il PDF della dietista, tenuto fuori da Git in `docs/materiali/`, è il modello di impaginazione (vedi proposal.md).

## Goals / Non-Goals

**Goals:**
- un solo modello del piano (`bozza["piano"]`) da cui nascono sia il Markdown sia il PDF;
- tutti i numeri del piano calcolati dal codice e verificabili dal controllo dei valori, senza falsi positivi;
- il PDF isolato: un suo guasto non toglie il piano in chat.

**Non-Goals:**
- proteine maggiorate per chi si allena: restano al minimo LARN o al 15% dell'energia;
- piani dimagranti o per l'aumento di massa: resta solo il mantenimento;
- personalizzazione grafica del PDF (temi, logo dell'utente);
- download del PDF nell'interfaccia: lo fa la parte Applicazione.

## Decisions

### 1. Modello intermedio del piano e due renderer
`componi` produce `bozza["piano"]`:
- `pasti`, una lista di sezioni. Ogni sezione ha `tipo` (`alternative`, `a_scelta` oppure `principale`), `nome`, `energia_kcal` della quota e, a seconda del tipo, `alternative` (lista di righe), `opzioni` (righe) oppure `carboidrati`, `proteine` e `condimento`;
- `settimana_tipo`;
- `consigli`.

Una riga è `{alimento, grammi, prodotto?, stato}`.

Da questo modello partono due renderer: `markdown_piano(bozza)` in `scheda.py` e `crea_pdf(bozza, introduzione, data)` in `grafo/piano_pdf.py`.

*Alternativa scartata*: generare il PDF dal Markdown. fpdf2 non interpreta titoli ed elenchi Markdown, e chat e PDF potrebbero divergere.

### 2. Alternative e opzioni da modelli in configurazione
In `ripartizione.json`, `composizione` diventa:
- `colazione.alternative`: da 5 a 6 modelli. Ogni modello è una lista di componenti con `quota`, `nomi`/`gruppi` o `catalogo`, e massimi;
- `spuntino.opzioni` e `merenda.opzioni`: componenti singoli scalati sulla quota;
- `principale`: carboidrati, condimento e verdura.

Ogni modello si compone con `_ripartisci`, che c'è già. Un'alternativa con un componente senza alimenti ammessi, per esempio per un'allergia, viene **scartata**, non sostituita. Un'opzione che supera la porzione massima configurata viene scartata. Se restano meno di tre alternative di colazione, si aggiunge un avviso.

*Alternativa scartata*: i sostituti di D26. Rendono illeggibili le alternative, e uno yogurt sostituito da frutta non è più «l'alternativa n. 2».

### 3. Pasto principale unico, carboidrati equivalenti
La quota del pasto principale è la media delle kcal di pranzo e cena di `calcola_fabbisogno`. Il risultato dello strumento non cambia.

Calcolo:
- kcal_proteine = somma, sui 14 pasti della settimana tipo, delle kcal delle fonti del pasto, divisa per 14. La fonte di un tipo vale la porzione standard × `porzioni_per_pasto`, con le kcal medie degli alimenti ammessi di quel tipo;
- kcal_carboidrati = quota − kcal_proteine − condimento − verdura nominale. La verdura nominale è la media delle kcal di una porzione delle verdure ammesse.

Per ogni carboidrato ammesso: grammi = kcal_carboidrati ÷ kcal per 100 g × 100, arrotondati a 5 g. Si scarta un carboidrato che supera `max_porzioni` × la sua porzione. Gli alimenti con gli stessi grammi stanno su una riga («100 g pasta di semola o riso brillato»).

Nella bozza vanno solo valori già arrotondati.

### 4. Settimana tipo dal calendario esistente; uova a pasti
`volte_settimanali` dà le porzioni per tipo, con le ridistribuzioni per allergia. Per i tipi con `porzioni_per_pasto` > 1 (le uova), si passa a `calendario` il numero di **pasti** = ceil(volte ÷ 2). Il massimo è di 4 uova a settimana: Linee guida p. 75, «Puoi consumare 2-4 uova a settimana».

Con la colonna 2000 i pasti sono 14 esatti. Con la 1500 sono 11, e 3 pasti restano senza fonte proteica: nella tabella compaiono come «cereali e verdure», con una nota che spiega che lo prevede la Tabella 9.1. Con la 2500 sono 16, e 2 pasti hanno due fonti, scelte con gli abbinamenti (legumi + tonno, uova + formaggi).

Nel pasto principale le volte di ogni tipo sono quelle della settimana tipo.

### 5. Consigli dalla configurazione, con la pagina in chiaro
I consigli sono frasi brevi trascritte dai riquadri «Come comportarsi» delle Linee guida CREA 2018, sul PDF locale (pagina stampata = pagina del PDF − 1):
- p. 39: frutta e verdura;
- p. 51: cereali integrali e legumi;
- p. 61: acqua, 1,5–2 litri;
- p. 75: grassi e olio extravergine;
- p. 91: dolci da spalmare;
- p. 101: sale;
- p. 125: varietà e prima colazione.

A queste si aggiungono le regole del piano. Ogni consiglio ha `testo`, `fonte` (o `null` per le regole) ed `evidenza` (true se va evidenziato nel PDF).

Niente `[id]`, che D14 segnerebbe come citazione sconosciuta. Niente grammi o kcal, che D23 cercherebbe nei riferimenti.

### 6. Una quantità per riga, test di invariante
`markdown_piano` scrive ogni quantità all'inizio di una riga di elenco e mette le intestazioni su righe senza numeri.

Un test compone il piano per sei profili (fabbisogno vicino a 1500, 2000 e 2500; allergia al latte; allergia ai fagioli; donna) con strumenti finti che usano le tabelle vere. Su ognuno verifica che `valori.controlla(markdown, [bozza_json])` non trovi sconosciuti.

### 7. Composizione corporea in `calcola_fabbisogno`
Nuovi parametri facoltativi: `si_allena`, `massa_grassa_percentuale`, `massa_grassa_kg`, `massa_magra_kg`.

Nuova sezione `composizione_corporea` in `ripartizione.json`:
- `default_percentuale` {m: 17, f: 24};
- `soglia_obesita` {m: 25, f: 32};
- `bmi_tetto_stimata`: 35;
- `intervallo_percentuale`: [3, 60];
- le fonti:
  - fasce ACE, «fitness» e «obese», riportate dal calcolatore ACE e da più fonti secondarie;
  - Katch-McArdle, McArdle W. 2006, *Essentials of exercise physiology*, 3ª ed., p. 266;
  - OMS, obesità di II grado da BMI 35.

Ordine dei controlli: validazione, età, BMI minimo, poi la regola del peso eccessivo secondo l'origine della composizione (spec «Esclusioni nel calcolo»).

`ProfiloUtente` riceve gli stessi campi e `componi` li passa allo strumento.

*Alternativa scartata*: chiedere sempre la massa grassa sopra BMI 30. È più prudente, ma richiede un turno in più. L'utente ha scelto il default con il tetto.

### 8. PDF con fpdf2, nodo dopo il controllo finale
`grafo/piano_pdf.py` usa fpdf2 con i font di base (Helvetica, Latin-1) e una tabella di sostituzione: ’‘ → ', “” → ", – — → -, … → ..., ⚠ → (!), ≈ → circa, · → -. Un carattere Latin-1 sconosciuto diventa «?».

Impaginazione:
- copertina con triangoli verdi disegnati con `polygon`;
- pagina dei consigli con `set_fill_color` giallo sui consigli `evidenza`;
- pasti con titoli maiuscoli verdi e «Alternativa n. X» sottolineata;
- tabella della settimana tipo;
- piè di pagina con `footer()`.

`set_creation_date(data)` rende i metadati riproducibili.

Nel grafo:
- nuovo nodo `allega_pdf`, raggiunto da `controllo_finale` con un arco condizionale se c'è la `bozza`, altrimenti END;
- `redigi` salva `introduzione` nello stato;
- `controllo_finale` salva `note`, cioè il testo aggiunto dal controllo dei valori, se c'è;
- `allega_pdf` crea `allegato` = {nome, tipo, contenuto_base64}. Ogni eccezione diventa un warning nel log e `allegato` = None.

`turno.py` aggiunge `allegato` in `_esegui` e `risultato_errore`; `api/schemi.py` aggiunge il modello `Allegato`.

*Alternative scartate*:
- reportlab: API più ampia, più da spiegare alla lavagna;
- weasyprint (HTML → PDF): dipendenze di sistema (Pango) nell'immagine slim;
- un font TTF incluso: file binario e licenza in più, e l'italiano sta già in Latin-1.

### 9. Allegato nel contratto 2, mai nei log
`allegato` è sempre presente: null oppure un oggetto. Il backend lo ignora finché non lo usa, perché i suoi modelli pydantic ignorano i campi extra.

Per l'Applicazione: il campo va salvato in una colonna `bytea` o in una tabella a parte, non nel jsonb del messaggio, con `ALTER TABLE … ADD COLUMN IF NOT EXISTS`. Il download si fa con `st.download_button`.

Nei log e nel JSONL dei casi di prova va solo `{nome, dimensione}`. `esegui.py` salva il PDF come `<data>_<modello>_<caso>.pdf`.

## Risks / Trade-offs

- [I grammi vicino a una parola di nutriente danno ⚠ falsi] → una quantità per riga e il test di invariante su sei profili (decisione 6).
- [fpdf2 è fuori dallo stack del corso] → dipendenza pura Python con Pillow, da verificare nell'immagine `python:3.14-slim`. Il gruppo va avvisato. Il PDF è opzionale: se il gruppo non lo accetta, si toglie il nodo e il piano in chat resta.
- [Default della massa grassa sbagliato per una persona obesa che si allena] → tetto BMI 35, avviso nel piano, rinvio al medico oltre il tetto.
- [Fasce ACE non verificabili sulla pagina ufficiale, perché le mostra uno script] → sono riportate concordi da più fonti. Il rapporto lo dice, e il valore sta in configurazione.
- [La risposta del piano finisce nella cronologia dei turni successivi] → il formato nuovo è più corto. La lunghezza si misura con un test (sotto i 6000 caratteri).
- [Tempo] → l'ordine dei task mette prima i dati e il piano in chat, poi il PDF.

## Migration Plan

- Branch `feature/agente-piano-pdf` da `feature/agente`, con un commit per ogni incremento verificato.
- Ricostruire l'immagine dell'agente dopo `requirements.txt`.
- Contratto 2 aggiornato in `docs/contratti.md`, con un messaggio per il proprietario di `app/`.
- Rollback: tag `prima-piano-pdf` sul commit di partenza. Il campo `allegato` è compatibile all'indietro, quindi un backend non aggiornato non si rompe.

## Open Questions

- Numero esatto di alternative di colazione e di opzioni per spuntino e merenda: si calibra guardando il piano reale (5–6 e 4–6).
