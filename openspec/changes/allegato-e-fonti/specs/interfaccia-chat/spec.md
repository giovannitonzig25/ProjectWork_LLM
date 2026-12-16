## MODIFIED Requirements

### Requirement: Fonti sotto la risposta
Sotto ogni risposta dell'agente che ha fonti, il frontend SHALL elencarle con id, documento (se presente), direttiva con il suo titolo (se presente), sezione e pagina. Le risposte senza fonti MUST NOT mostrare la sezione delle fonti.

#### Scenario: Risposta con una fonte
- **GIVEN** una risposta con la fonte `{"id": "lg-2-1", "documento": "Linee guida CREA 2018", "direttiva": "2", "sezione": "Grassi", "pagina": 31}`
- **WHEN** la conversazione è aperta
- **THEN** sotto la risposta compaiono `lg-2-1`, "Linee guida CREA 2018", la direttiva 2, la sezione "Grassi" e la pagina 31

#### Scenario: Fonte con il titolo della direttiva
- **GIVEN** una risposta con la fonte `{"id": "lg-7-2", "documento": null, "direttiva": 7, "titolo_direttiva": "Il sale? Meno è meglio", "sezione": "Quanto sale", "pagina": 120}`
- **WHEN** la conversazione è aperta
- **THEN** sotto la risposta compare "direttiva 7 · Il sale? Meno è meglio"

## ADDED Requirements

### Requirement: Allegato scaricabile
Sotto ogni risposta dell'agente che ha un `allegato`, il frontend SHALL mostrare un pulsante che scarica il file con il nome e il tipo dell'allegato. Il pulsante MUST essere disattivato durante l'attesa, come gli altri comandi. Se il contenuto non è un base64 valido, al posto del pulsante SHALL comparire un avviso, senza interrompere la pagina.

#### Scenario: Piano alimentare in PDF
- **GIVEN** una risposta con allegato `piano-alimentare.pdf` di tipo `application/pdf`
- **WHEN** la conversazione è aperta
- **THEN** sotto la risposta c'è un pulsante che scarica `piano-alimentare.pdf` con i byte decodificati dal base64

#### Scenario: Risposta senza allegato
- **WHEN** una risposta ha `allegato` uguale a `null`
- **THEN** sotto la risposta non c'è nessun pulsante di download

#### Scenario: Allegato illeggibile
- **GIVEN** una risposta con un allegato il cui contenuto non è base64 valido
- **WHEN** la conversazione è aperta
- **THEN** sotto la risposta compare un avviso al posto del pulsante e il resto della conversazione è visibile
