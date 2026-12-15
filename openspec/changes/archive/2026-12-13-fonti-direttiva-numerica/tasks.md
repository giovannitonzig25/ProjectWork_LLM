## 1. Codice e test

- [x] 1.1 Test (prima del codice): strumento finto `cerca_linee_guida` con il formato di `feature/rag`; `POST /chat` con una citazione `[d7-s1-c1]` risponde 200 con `direttiva` 7 e `titolo_direttiva`
- [x] 1.2 Test in `test_citazioni.py`: le fonti includono `titolo_direttiva`, `null` se manca
- [x] 1.3 `api/schemi.py`: `Fonte.direttiva: int | str | None`, nuovo `titolo_direttiva: str | None`
- [x] 1.4 `grafo/citazioni.py`: le fonti copiano `titolo_direttiva`; `grafo/prova.py` lo stampa
- [x] 1.5 Suite completa verde

## 2. Documentazione

- [x] 2.1 Contratto 2 in `docs/contratti.md` (campo `fonti`) e copia nel `README.md`
- [x] 2.2 `docs/agente.md`: decisione, voce del diario, riga della tabella Da fare; handoff
- [x] 2.3 `openspec validate fonti-direttiva-numerica --strict`
