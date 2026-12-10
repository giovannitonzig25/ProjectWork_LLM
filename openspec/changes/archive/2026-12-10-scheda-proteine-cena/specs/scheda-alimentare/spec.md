# Spec Delta

## ADDED Requirements

### Requirement: Cena con due fonti di cereali
La cena SHALL comprendere, oltre a una fonte proteica, verdura, frutta e olio, due alimenti del gruppo dei cereali diversi tra loro e da quelli già usati nella giornata quando la tabella lo consente, così che le kcal non coperte da una fonte proteica magra al massimo della porzione abbiano un altro alimento a cui andare.

#### Scenario: Pesce magro al massimo
- **WHEN** la fonte proteica della cena è un pesce magro che raggiunge la porzione massima
- **THEN** la cena contiene due cereali diversi e le sue kcal effettive restano entro il 5% della quota del pasto
