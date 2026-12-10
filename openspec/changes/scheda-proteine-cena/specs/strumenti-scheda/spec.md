# Spec Delta

## ADDED Requirements

### Requirement: Proteine come quota dell'energia
`calcola_fabbisogno` SHALL calcolare i grammi di proteine come la quota configurata dell'energia (4 kcal per grammo), senza scendere sotto il minimo configurato in grammi per kg di peso. Con i parametri predefiniti, per un adulto sano i carboidrati, calcolati per differenza, MUST restare nell'intervallo configurato.

#### Scenario: Quota dell'energia
- **WHEN** si chiama con 70 kg, 175 cm, 28 anni, sesso `m`, attività `moderata`
- **THEN** le proteine valgono il 15% del fabbisogno diviso 4, arrotondato al grammo, e nessun avviso segnala i carboidrati fuori intervallo

#### Scenario: Minimo per kg
- **WHEN** la quota dell'energia darebbe meno grammi del minimo per kg
- **THEN** le proteine valgono il minimo per kg moltiplicato per il peso
