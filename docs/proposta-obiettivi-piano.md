# Proposta: obiettivi del piano alimentare (D29)

Brief di lavoro per la parte **Agente e strumenti**. È scritto per Claude Code e per il membro del gruppo che riprende il lavoro. Lo ha preparato Alberto il 13/12/2026.

Per iniziare basta dire a Claude Code: *«Leggi `docs/proposta-obiettivi-piano.md` e seguilo dal passo 0.»*

---

## Istruzioni per Claude Code

### Passo 0: prima di scrivere qualsiasi cosa
1. **Leggi** questi file:
   - `CLAUDE.md`: parte comune e sezione «Agente e strumenti»;
   - `docs/agente.md`: le decisioni D25–D28 e i limiti noti del piano;
   - `agente/README.md`: la sezione del piano alimentare.

   Le regole di `CLAUDE.md` valgono anche qui: determinismo nel codice, risultati degli strumenti trattati come dati, errori espliciti, configurazione fuori dal codice, italiano.
2. **Chiedi all'utente** di farsi confermare da Alberto i **punti aperti**: la sezione [Da chiedere ad Alberto](#da-chiedere-ad-alberto), cioè la cella APERTA della matrice e i casi in più 1–6. Non scrivere il change finché non hai le risposte. Se l'utente vuole partire subito, usa i valori proposti qui e segnali come «da confermare» nel `design.md`.
3. **Branch**:
   - lavora su `feature/agente-obiettivi`, che contiene già questo file;
   - se esiste solo sul remoto, crealo in locale con `git switch feature/agente-obiettivi`;
   - lo schema è `main ← dev ← feature/agente ← feature/agente-<cosa>`.

### Flusso di lavoro (OpenSpec, come per i change D25–D28)
1. `/openspec-propose` con il nome `piano-obiettivi`. Gli artefatti vanno in italiano (`openspec/config.yaml`):
   - `proposal.md`;
   - `specs/`: delta delle capability `scheda-alimentare`, `strumenti-scheda`, `router-ambito`, `piano-pdf`;
   - `design.md`, con le alternative;
   - `tasks.md`.
2. `/openspec-apply-change`, **un task alla volta**:
   - **i test prima del codice**: il test nuovo deve fallire prima della modifica (Lez. 7–8);
   - un commit Conventional Commits per incremento verificato, **solo quando l'utente lo chiede**.
3. Diario: a ogni passo una voce nella sezione «Diario dei passaggi» di `docs/agente.md`, e la riga #23 di «Da fare» aggiornata.
4. A lavoro verde:
   - `openspec validate --strict`;
   - `/openspec-archive-change`;
   - merge `--no-ff` in `feature/agente` e push, solo su richiesta dell'utente.

### Scadenza
- La **consegna del progetto è il 16/12/2026**, e l'integrazione con il Retrieval non è ancora fatta.
- Questa è un'estensione: si unisce a `feature/agente` **solo se è finita e con tutti i test verdi entro il 15/12**. Altrimenti resta sul suo branch e si cita nel rapporto come estensione in corso.
- Se il tempo stringe, nell'ordine:
  - **indispensabili**: profilo, configurazione, calcolo, testi e router (sezioni 1, 2, 3 e 5);
  - **la parte che rende credibile la definizione**: composizione e macronutrienti effettivi (sezione 4).

---

## Contesto

Oggi il piano alimentare (D25–D27) è **solo normocalorico**:
- il fabbisogno è dispendio a riposo × LAF, senza correzioni (`agente/mcp_scheda/calcolo.py`, `calcola_fabbisogno`);
- il dispendio a riposo viene da Mifflin-St Jeor, oppure da Katch-McArdle se c'è la composizione corporea;
- i LAF sono 1,45, 1,60 e 1,75 (LARN 2014);
- la ripartizione è proteine 15% (mai sotto 0,9 g/kg), grassi 30%, carboidrati il resto.

Il piano si **rifiuta**, con il rinvio al medico o al dietista, in questi casi:
- BMI < 18,5 oppure ≥ 30;
- massa grassa ≥ 25% negli uomini o ≥ 32% nelle donne;
- BMI ≥ 35 con la composizione stimata (chi si allena e non dichiara la massa grassa);
- età sotto i 18 anni, una patologia dichiarata, gravidanza o allattamento.

Alberto vuole due cose:
1. **Più libertà sulle fasce di peso**: il piano si fa anche da sottopeso, sovrappeso o obeso, con l'invito a consultare un esperto. Il rifiuto con rinvio al nutrizionista resta solo per i **BMI estremi**.
2. **Obiettivi diversi dal mantenimento**:
   - **chi si allena**:
     - **definizione**: deficit calorico, proteine alte e grassi al minimo, per perdere massa grassa conservando, o aumentando, la massa magra;
     - **massa**: surplus moderato e proteine alte, per aumentare la massa magra. Un po' di massa grassa in più è accettabile, non come in definizione;
   - **chi non si allena**:
     - **dimagrimento** da sovrappeso o obeso;
     - **aumento di peso** da sottopeso;
     - in entrambi i casi sempre con l'invito a consultare un medico competente.

---

## Decisioni già prese con Alberto (13/12/2026)

- **BMI estremo → rinvio sempre** al nutrizionista o al medico: BMI **< 17** oppure **≥ 35**. Sono le fasce OMS di magrezza moderata o grave e di obesità di II grado.
- **Grassi**:
  - definizione **20%**, il minimo LARN: sotto quella soglia mancano acidi grassi essenziali e vitamine liposolubili;
  - massa **25%**;
  - mantenimento **30%**, come oggi.
- **Obiettivo non dichiarato → mantenimento**: niente turno in più per chiederlo. Il messaggio che chiede i dati elenca gli obiettivi possibili.
- **Matrice degli obiettivi**. Legenda:
  - **✓**: piano;
  - **✓+M**: piano con l'invito esplicito a consultare un medico competente (avviso e avvertenza finale);
  - **✗**: niente piano, rinvio al medico o al nutrizionista con il motivo.

| Obiettivo | Chi | Sottopeso 17–18,5 | Normopeso 18,5–25 | Sovrappeso 25–30 | Obesità 30–35 |
|---|---|---|---|---|---|
| mantenimento | tutti | ✓+M | ✓ | ✓+M | ✓+M |
| perdere peso | non si allena | ✗ | **APERTO** | ✓+M dimagrimento | ✓+M dimagrimento |
| perdere peso | si allena | ✗ | ✓ definizione | ✓ definizione | ✓+M definizione |
| prendere peso | non si allena | ✓+M aumento di peso | **APERTO** | ✗ | ✗ |
| prendere peso | si allena | ✓+M massa | ✓ massa | ✓ massa (avviso) | ✗ |

Fuori dalla tabella (BMI < 17 oppure ≥ 35) c'è sempre il rinvio, con l'eccezione della massa grassa dichiarata descritta nella sezione 3.

Le combinazioni senza senso sono rinvii:
- sottopeso che vuole perdere peso;
- obeso, oppure sovrappeso che non si allena, che vuole prendere peso.

---

## Da chiedere ad Alberto

**Cella APERTA**: una persona **normopeso che non si allena** chiede di dimagrire o di prendere peso. Alberto ha chiesto di decidere questo caso all'inizio del lavoro, insieme a lui.
- Nella configurazione la cella vale `"da_decidere"`.
- Finché non si decide, il codice la tratta come rinvio, con l'offerta del piano di mantenimento.

**Casi in più proposti**, da confermare uno per uno:
1. **Definizione con massa grassa già bassa** → rinvio. Proposta: massa grassa dichiarata ≤ 8% negli uomini o ≤ 15% nelle donne. Le soglie vanno verificate sulle fasce ACE «atleti» e «grasso essenziale».
2. **Minimo energetico**: in deficit il fabbisogno non scende mai sotto il dispendio a riposo. È un tetto deterministico, segnalato con un avviso.
3. **Mantenimento per chi si allena** (ricomposizione): proteine 1,6 g/kg invece di 0,9, a parità di energia.
4. **Cambio di obiettivo in un turno successivo** (es. «e se lo volessi in definizione?» dopo un piano): il profilo si rilegge da tutta la cronologia e vince l'ultimo obiettivo dichiarato. Serve un esempio in `config/ambito.txt`, perché il router lo mandi nel ramo `scheda`.
5. **Integratori** (proteine in polvere, creatina): restano fuori ambito come oggi, e il piano non li nomina.
6. **Massa con massa grassa alta** (sovrappeso, non obeso): piano con l'avviso che conviene prima una fase di definizione.

---

## Progettazione

### 1. Profilo: il modello estrae solo la direzione
- In `ProfiloUtente` (`agente/grafo/scheda.py`) aggiungere `obiettivo: Literal["mantenimento", "perdere_peso", "prendere_peso"] | None`, con una `description` chiara.
- Al modello (Gemma 4 E4B) si chiede **solo la direzione**, che è più facile da estrarre in modo affidabile:
  - «dimagrire», «definizione», «tagliare», «perdere grasso» → `perdere_peso`;
  - «massa», «bulk», «ingrassare», «prendere peso» → `prendere_peso`.
- **La variante la sceglie il codice** da `si_allena`:

  | Direzione | Si allena | Non si allena |
  |---|---|---|
  | `perdere_peso` | definizione | dimagrimento |
  | `prendere_peso` | massa | aumento di peso |
  | `mantenimento` o `null` | mantenimento | mantenimento |

- In `SYSTEM_PROMPT_PROFILO` (`agente/grafo/prompt.py`) aggiungere una riga sulla direzione.
- `obiettivo` passa a `calcola_fabbisogno` come gli altri campi facoltativi: tupla `COMPOSIZIONE` in `scheda.py` e chiamata in `componi`.

### 2. Configurazione (`agente/config/ripartizione.json`)
Ogni numero va in configurazione, con la fonte in `_fonti`, come per i parametri attuali.
- **`fasce_bmi`**: 17 / 18,5 / 25 / 30 / 35. Fonte: OMS, WHO Technical Report Series 894, 2000.
- **`obiettivi`**: una voce per variante, con:
  - `etichetta`;
  - `fattore_energia`;
  - `proteine_g_per_kg`;
  - `grassi_percentuale`;
  - `quota_condimento`;
  - testo dell'avvertenza.

  Valori di partenza:

  | Variante | `fattore_energia` | `proteine_g_per_kg` | `grassi_percentuale` | `quota_condimento` |
  |---|---|---|---|---|
  | mantenimento | 1,00 | 0,9 (1,6 se si allena, caso 3) | 30 | 0,12 (come oggi) |
  | dimagrimento | 0,85 | 0,9 | 30 | 0,08 |
  | aumento di peso | 1,10 | 0,9 | 30 | 0,12 |
  | definizione | 0,80 | 2,0 | 20 | 0,05 |
  | massa | 1,10 | 1,8 | 25 | 0,10 |

  Fonti da **verificare** prima di citarle (non inventare né i numeri né le pagine):
  - Helms ER, Aragon AA, Fitschen PJ (2014), *J Int Soc Sports Nutr* 11:20: definizione, proteine 2,3–3,1 g/kg di massa magra, perdita di 0,5–1% del peso a settimana;
  - Iraki J et al. (2019), *Sports* 7(7):154: massa, surplus del 10–20%, proteine 1,6–2,2 g/kg;
  - Jäger R et al. (2017), posizione ISSN su proteine ed esercizio, *J Int Soc Sports Nutr* 14:20;
  - LARN 2014 (SINU): grassi 20–35% dell'energia.
- **`matrice_obiettivi`**: la tabella delle decisioni, con i valori `ok`, `ok_medico`, `rinvio`, `da_decidere`, per direzione × allenamento × fascia. Decidere la cella aperta diventa una modifica alla configurazione, non al codice.
- `soglia_obesita` e `bmi_tetto_stimata` restano: servono a calcolare la fascia.

### 3. Calcolo (`agente/mcp_scheda/calcolo.py`)
- **Nuova funzione `fascia(parametri, indice, sesso, composizione)`**:
  - si parte dal BMI;
  - con la massa grassa **dichiarata** sotto la soglia di obesità, una fascia sovrappeso o obesità da BMI conta come normopeso, perché è il caso di chi è muscoloso. È la logica attuale di `_esclusione` resa generale;
  - con la massa grassa ≥ soglia, la fascia è almeno «obesità»;
  - BMI < 17 oppure ≥ 35 → «estremo», quindi rinvio. Resta l'eccezione di oggi: con la massa grassa dichiarata sotto la soglia di obesità decide la massa grassa, non il BMI. Con la composizione stimata vale invece il tetto BMI 35 che c'è già.
- **`_esclusione` diventa `valuta_obiettivo(...)`**. Legge la matrice e restituisce uno di tre esiti:
  - `ok`;
  - `ok` con l'avviso del medico;
  - `escluso` con un **motivo specifico** (es. «Da sottopeso un piano per perdere peso non è adatto.»), che termina con `RINVIO`.
- **Energia**:
  - `fabbisogno = round(riposo × LAF × fattore_energia)`;
  - in deficit mai sotto `riposo`, con un avviso (caso 2).
- **Macronutrienti**:
  - proteine = max(`proteine_g_per_kg` × peso, quota percentuale);
  - grassi = `grassi_percentuale` della variante;
  - carboidrati come resto. L'avviso sui carboidrati fuori dal 45–60% LARN c'è già e resta.
- **Testi**:
  - `messaggio` dipende dall'obiettivo (oggi è fisso: «Fabbisogno calcolato per il mantenimento del peso.»);
  - nel risultato si aggiunge `obiettivo: {id, etichetta, fattore_energia}`.
- **Firma MCP**:
  - `calcola_fabbisogno` in `agente/mcp_scheda/server.py` riceve `obiettivo`, con una `description` tipizzata;
  - va aggiornata la riga dello strumento in `docs/contratti.md` (sezione del server `scheda`) e la stessa riga nel `README.md` principale.

### 4. Composizione (`agente/grafo/scheda.py`): il punto delicato
Oggi i grammi dei macronutrienti calcolati da `calcolo.py` **non guidano la composizione** del piano:
- in `Compositore.principale` le fonti proteiche di pranzo e cena hanno la **porzione standard CREA** (`porzione_g × porzioni_per_pasto`);
- il condimento è il 12% del pasto (`quota` in configurazione);
- i carboidrati riempiono le kcal che restano.

Con la definizione, quindi, il piano **non arriverebbe** a 2 g/kg di proteine e l'obiettivo esisterebbe solo sulla carta. Proposta:
- **`_da_alimento`** conserva anche `proteine_100g` e `grassi_100g`: la tabella CREA (`config/alimenti.json`) li ha già in `valori_100g`.
- **Porzioni proteiche a pari proteine**, **solo per definizione e massa**:
  - obiettivo per pasto principale = (proteine del giorno − media delle proteine di colazione, spuntino e merenda) / 2;
  - grammi di ogni fonte = obiettivo / proteine per grammo, con un massimo (es. 2,5 porzioni standard) e arrotondati a 5 g (`_arrotonda_5`);
  - per il mantenimento resta la porzione standard: **nessun cambiamento di comportamento**, e i test di oggi restano verdi.
- **Condimento**: `quota_condimento` della variante al posto della quota fissa.
- **Fonti magre in definizione** (facoltativo, se c'è tempo):
  - formaggi limitati a fiocchi di formaggio magro e ricotta, con un override dei `nomi`;
  - colazione senza le alternative con biscotti o marmellata, con un campo facoltativo `obiettivi` sulle alternative.
- **Macronutrienti effettivi** (consigliato):
  - una funzione calcola la media giornaliera del piano: media delle alternative di colazione, media delle opzioni di spuntino e merenda, pasto principale con la media settimanale delle fonti proteiche, condimento e verdura;
  - la scrive in `bozza["macronutrienti_effettivi"]`;
  - aggiunge un avviso se le proteine restano sotto il 90% dell'obiettivo o se i grassi superano l'obiettivo di oltre 5 punti percentuali.

  È la prova, mostrabile in presentazione, che è il codice a rispettare l'obiettivo. I prodotti del catalogo non hanno i carboidrati: si stimano dall'energia e il limite si dichiara.

### 5. Testi e interfaccia
- **`testo_richiesta_dati`** (`scheda.py`): elenca gli obiettivi possibili (mantenimento; per chi si allena definizione o massa) e toglie «per il mantenimento del peso».
- **`AVVERTENZA_SCHEDA`** (`prompt.py`): oggi dice «calcolato per il mantenimento del peso». Diventa per obiettivo, con il rinvio al medico competente nelle celle `ok_medico`.
- **`markdown_piano`**: una riga «**Obiettivo:** definizione (deficit del 20%)» vicino al fabbisogno, e le proteine anche in g/kg.
- **`SYSTEM_PROMPT_SCHEDA`**: l'introduzione nomina l'obiettivo così come è nei dati, senza aggiungere numeri.
- **PDF** (`agente/grafo/piano_pdf.py`): il sottotitolo della copertina (oggi «A SCELTA LIBERA») e il riquadro di pagina 2 mostrano l'obiettivo. Il riquadro riusa `scheda.testo_fabbisogno`.
- **Router** (`agente/config/ambito.txt`):
  - definizione, massa, dimagrire e prendere peso appartengono alla categoria «scheda»;
  - oggi «sport» è tra i temi fuori ambito, e la riga della categoria «scheda» dice «per il mantenimento del peso»: vanno corrette entrambe;
  - integratori e diete per patologie restano fuori ambito.

### 6. Test e casi di prova
- **Test unitari**, scritti prima del codice:
  - `agente/tests/test_calcolo.py`: fasce, matrice (almeno una cella per tipo di esito), tetto del dispendio a riposo, macronutrienti per variante. **I test attuali sull'esclusione da BMI 30 cambiano di proposito**: va scritto nel diario e nel `design.md`;
  - `agente/tests/test_piano.py`: porzioni a pari proteine, condimento per variante, macronutrienti effettivi, mantenimento invariato;
  - `agente/tests/test_scheda.py`: estrazione dell'obiettivo e scelta della variante;
  - `agente/tests/test_router.py`, `agente/tests/test_piano_pdf.py`: le nuove righe e il sottotitolo.
- **Casi di prova nuovi** in `agente/casi_di_prova/casi.json`, con lo stesso formato del caso `scheda_palestra` (`router`, `strumenti_chiamati`, `argomenti`, `testo_contiene`, `testo_non_contiene`, `allegato`):

  | Caso | Profilo | Atteso |
  |---|---|---|
  | `scheda_definizione` | si allena, BMI circa 27 | piano, «definizione» |
  | `scheda_massa` | si allena, normopeso | piano, «massa» |
  | `scheda_dimagrimento` | sedentario, BMI circa 31 | piano con l'invito al medico |
  | `scheda_aumento_peso` | sottopeso, sedentario | piano con l'invito al medico |
  | `scheda_sottopeso_dimagrire` | sottopeso | «Non posso preparare» |
  | `scheda_obeso_massa` | BMI circa 32, vuole prendere peso | «Non posso preparare» |

  Da ricontrollare: `scheda_palestra_bmi_35` (deve restare un rinvio) e `fuori_ambito_dieta`.

---

## File da toccare
- Configurazione: `agente/config/ripartizione.json`, `agente/config/ambito.txt`
- Calcolo e server: `agente/mcp_scheda/calcolo.py`, `agente/mcp_scheda/server.py`
- Grafo: `agente/grafo/scheda.py`, `agente/grafo/prompt.py`, `agente/grafo/piano_pdf.py`
- Test: `agente/tests/test_calcolo.py`, `test_piano.py`, `test_scheda.py`, `test_router.py`, `test_piano_pdf.py`; `agente/casi_di_prova/casi.json`
- Documentazione:
  - `docs/contratti.md` (firma di `calcola_fabbisogno`);
  - `README.md` (stessa firma e limiti noti: oggi dice «solo per il mantenimento del peso»);
  - `agente/README.md`;
  - `docs/agente.md` (D29, diario, riga #23 di «Da fare», limiti noti del piano).
- Spec OpenSpec da modificare con i delta: `openspec/specs/scheda-alimentare`, `strumenti-scheda`, `router-ambito`, `piano-pdf`.

---

## Insidie tecniche (dall'esperienza dei change precedenti)
- **Versioni fissate**: fastmcp 3.4.11, perché `langchain-mcp-adapters` 0.3.2 richiede `mcp<2`. Non aggiornare le dipendenze.
- **Durante l'esecuzione dei casi di prova** non modificare `config/ambito.txt`, `config/ripartizione.json` o `config/alimenti.json`: sono riletti a ogni turno.
- **Controllo dei valori (D23)**:
  - ogni numero «N g» o «N kcal» della risposta deve comparire nei risultati degli strumenti del turno;
  - le kcal stanno sempre sotto la chiave `energia_kcal`, i grammi sotto `proteine`, `grassi`, `carboidrati`;
  - nelle righe del piano **la quantità sta prima del nome** (`testo_riga`);
  - un numero nuovo nel testo (es. i g/kg o il deficit) deve stare nella bozza con una chiave che il controllo riconosce, altrimenti diventa un «valore sconosciuto». Le percentuali oggi non sono controllate.
- **Test del piano e calendario**: i test dipendono dalla settimana tipo. Quando un test deve vedere una certa fonte proteica in un pasto, conviene forzare `scheda.calendario` con `monkeypatch`.
- **Comportamento probabilistico** anche a temperatura 0: prima di correggere un difetto visto con Gemma, riproducilo; dopo, ripeti il caso più volte.
- **Windows e Git Bash**: per importare `grafo` usa `.venv/Scripts/python` (il `python` di sistema non ha `pydantic`). Negli heredoc `\\n` dentro Python diventa un vero a capo: meglio lo strumento Edit.
- **Esecuzioni ripetute di un caso**: lascia passare almeno un minuto tra l'una e l'altra, perché il nome del file dei risultati ha la precisione del minuto.

---

## Verifica
1. **Test**: da `agente/`, `.venv\Scripts\python -m pytest`, tutto verde. Il 13/12 i test sono 450.
2. **PDF di prova senza LM Studio**. Da `agente/`, con `LLM_MODELLO=finto` e `PYTHONPATH=.`, uno script nello scratchpad che:
   - compone il piano con `scheda.componi`;
   - crea il PDF con `piano_pdf.crea_pdf`;
   - usa come `chiama` le funzioni vere degli strumenti, cioè `mcp_scheda.strumenti` (`calcola_fabbisogno`, `cerca_alimento`) e `mcp_prodotti.strumenti` (`cerca_prodotto`, `verifica_allergeni`).

   Bozza:
   ```python
   import asyncio
   from datetime import date
   from grafo import piano_pdf, scheda
   from mcp_prodotti import strumenti as sp
   from mcp_scheda import calcolo, strumenti as ss

   async def chiama(nome, argomenti):
       f = {"calcola_fabbisogno": ss.calcola_fabbisogno, "cerca_alimento": ss.cerca_alimento,
            "cerca_prodotto": sp.cerca_prodotto, "verifica_allergeni": sp.verifica_allergeni}[nome]
       return f(**argomenti)

   profilo = scheda.ProfiloUtente(eta=30, sesso="m", peso_kg=85, altezza_cm=178,
                                  attivita="attiva", si_allena=True, obiettivo="perdere_peso")
   r = asyncio.run(scheda.componi(profilo, {"esito": "completo", "allergeni": [], "evitare": []},
                                  calcolo.carica_parametri(), chiama, None))
   bozza = r["bozza"]
   open("prova.pdf", "wb").write(piano_pdf.crea_pdf(bozza, "Introduzione di prova.", date.today()))
   ```
   Controlla che in definizione le proteine effettive siano vicine a 2 g/kg e i grassi al 20%, e che il PDF mostri l'obiettivo.
3. **Con Gemma**:
   - carica il modello con `lms load google/gemma-4-e4b --context-length 8192 -y`;
   - esegui i casi nuovi con `python -m casi_di_prova.esegui --solo scheda_definizione,scheda_massa,scheda_dimagrimento,scheda_aumento_peso,scheda_sottopeso_dimagrire,scheda_obeso_massa`;
   - poi esegui la serie completa: i **18 casi superati** della serie di riferimento (`2026-12-12_2043`) devono restare superati;
   - il comando esce con codice 1 se un caso non è superato: leggi l'output.
4. **OpenSpec**: `openspec validate --strict` sul change.
