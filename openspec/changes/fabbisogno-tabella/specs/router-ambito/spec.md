## ADDED Requirements

### Requirement: Piani con obiettivo di categoria scheda
La descrizione dell'ambito SHALL indicare, con un esempio, che una richiesta di piano alimentare per un adulto sano resta di categoria `scheda` anche quando indica un obiettivo: perdere peso, ricomposizione o aumento della massa muscolare. Vale anche quando l'obiettivo cambia dopo un piano già ricevuto. Le diete per patologie MUST restare `fuori_ambito`.

#### Scenario: Regola nella descrizione dell'ambito
- **WHEN** si legge il file che descrive l'ambito
- **THEN** la sezione della scheda contiene la regola sugli obiettivi del piano, con un esempio

#### Scenario: Piano per perdere peso
- **WHEN** con il modello scelto l'utente scrive «Mi prepari un piano alimentare per perdere peso? Ho 35 anni, sono una donna, peso 70 kg, sono alta 165 cm e mi alleno 2 volte a settimana.»
- **THEN** il router restituisce `scheda`

#### Scenario: Cambio di obiettivo dopo un piano
- **WHEN** l'assistente ha appena risposto con un piano di mantenimento e l'utente scrive «E se volessi aumentare la massa muscolare?»
- **THEN** il router restituisce `scheda`
