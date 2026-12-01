# Design

## Context

In `mcp_prodotti/strumenti.py` la ricerca per nome fa `parole = normalizza(nome).split()`, poi tiene i prodotti in cui ogni parola è **sottostringa** di `normalizza(nome + " " + marca)`. `normalizza` toglie gli accenti e mette tutto in minuscolo; non toglie l'apostrofo.

## Goals / Non-Goals

**Goals:** le formulazioni naturali con articoli e preposizioni trovano gli stessi prodotti della forma "pulita".

**Non-Goals:** ricerca approssimata (errori di battitura, sinonimi, ordinamento per pertinenza) e plurali o singolari, come «biscotto» al posto di «biscotti».

## Decisions

### 1. Un insieme fisso di parole vuote nel codice
`PAROLE_VUOTE` è una costante in `strumenti.py` con:
- articoli: il, lo, la, i, gli, le, l, un, uno, una;
- preposizioni semplici: di, a, da, in, con, su, per, tra, fra;
- preposizioni articolate di «di», «a», «da», «in» e «su» (del, dello, della, dei, degli, delle, dell, al, allo, …);
- congiunzioni: e, ed, o.

È un elenco della lingua, non una soglia o una configurazione di ambiente, quindi resta nel codice, documentato e testato.

*Alternativa scartata*: corrispondenza "almeno N parole su M". È meno prevedibile, può restituire prodotti sbagliati e si spiega peggio.

### 2. Preparazione delle parole
`parole_ricerca(nome)`:
1. normalizza il testo;
2. sostituisce l'apostrofo (`'` e `’`) con uno spazio;
3. divide in parole;
4. toglie le parole vuote;
5. se non resta nulla, restituisce le parole del punto 3.

Il resto della ricerca non cambia: sottostringa nel nome o nella marca.

### 3. Verifica
- **Test unitari** sul catalogo di prova (gli scenari della spec), più i test esistenti della ricerca, che non devono cambiare.
- **Prova reale**: si rieseguono con E4B i casi che passano dalla ricerca per nome (`dati_non_verificabile` nella forma con «della», `dati_nome_senza_codice`, `combinato_allergeni`, `ambigua_troppi_risultati`). La serie completa non serve, perché la modifica tocca solo la ricerca per nome.

## Risks / Trade-offs

- [Una parola vuota che fa parte del nome, come «Cuor **di** mela»] → Togliendola, le altre parole bastano comunque a trovare il prodotto: «cuor» e «mela» sono sottostringhe. La ricerca diventa solo un po' più larga.
- [Una ricerca più larga può dare più spesso `troppi_risultati`] → È il comportamento già previsto (si chiede di precisare). I casi di prova lo controllano.
