# ProjectWork_LLM — Traccia C

Istruzioni condivise per Claude Code, valide per tutto il gruppo. Le regole delle singole sezioni stanno nel `CLAUDE.md` della cartella corrispondente; Claude le legge quando lavora su file di quella cartella.

## Progetto
- Progetto finale del corso ITS sugli LLM, **traccia C**: assistente agentico per la spesa e l'alimentazione.
- Fonti: **Linee guida per una sana alimentazione CREA 2018** (documenti, recuperati con RAG) + **catalogo locale di prodotti Open Food Facts** (dati strutturati, consultati con strumenti).
- Consegna: **16 dicembre 2026**.
- Specifica ufficiale: `materiali/PF_ARTI_Assistente_agentico_con_recupero_doc.pdf` (i casi di prova richiesti sono al §6.2).

## Materiali del corso
`materiali/` è nel `.gitignore` perché il repository è pubblico. Ognuno ci copia in locale:
- `materiali/PF_ARTI_Assistente_agentico_con_recupero_doc.pdf`
- `materiali/SlideLezioni/LLM_Lez_1..8.pdf`

Quando una scelta tecnica segue una lezione, citala come "Lez. N p.X".

## Gruppo e cartelle
| Cartella | Sezione | Contenuto |
|---|---|---|
| `agente/` | Agente e strumenti | grafo LangGraph, system prompt, server MCP dei prodotti, catalogo Open Food Facts |
| `retrieval/` | Documenti e retrieval | ingestione delle linee guida CREA, Qdrant, ricerca dei passaggi |
| `app/` | Applicazione | backend FastAPI, PostgreSQL delle conversazioni, frontend |
| `docs/` | tutti | contratti di interfaccia, design doc |

- Ogni cartella ha un proprietario. Il quarto membro fa da **jolly** e può lavorare in tutte le cartelle.
- Non si modificano le cartelle degli altri senza essersi accordati con il proprietario. La regola vale anche per il jolly.
- Le funzionalità extra oltre ai requisiti minimi non sono ancora decise: per ora non c'è una cartella dedicata.

## Stack (deciso: quello del corso)
- **Agente**: LangGraph con grafo esplicito e limite di passi (Lez. 4).
- **Strumenti**: LangChain `@tool`, `bind_tools`, `ToolMessage` (Lez. 5).
- **MCP**: server con `fastmcp`, client con `langchain-mcp-adapters`, trasporto **stdio**; i server MCP girano nel container dell'agente (Lez. 5, 6, 8).
- **Vector DB**: Qdrant, servizio compose sulla porta 6333 con volume (Lez. 7).
- **Conversazioni**: PostgreSQL. **Backend**: FastAPI. **Frontend**: libero (Lez. 6).
- **LLM**: LM Studio sull'host, `http://host.docker.internal:1234/v1`.
  - chat: `qwen3.5-4b` oppure `google/gemma-4-e2b`
  - embedding: `text-embedding-nomic-embed-text-v1.5` (768 dimensioni)

Non introdurre librerie o servizi fuori da questo stack senza accordarsi col gruppo: ogni parte deve poter essere spiegata alla lavagna.

## Architettura (Lez. 6)
```
frontend → backend (FastAPI) → agente (HTTP, stateless) → server MCP (stdio)
               │                    │
          PostgreSQL           Qdrant, catalogo prodotti, LM Studio
```
- Il backend salva le conversazioni e invia all'agente la cronologia completa a ogni richiesta.
- L'agente non conserva stato tra una richiesta e l'altra.

## Contratti di interfaccia
L'unica fonte è **`docs/contratti.md`**: non copiare i contratti altrove.
- Chi cambia un contratto aggiorna quel file con un merge su `dev` e avvisa il gruppo **prima** di cambiare il codice che lo usa.

## Git
- Branch: `main` (consegna) ← `dev` (integrazione) ← `feature/<sezione>-<cosa>` (es. `feature/agente-grafo`).
- Si lavora sempre su un branch feature e si fa merge su `dev`. Il merge su `main` si fa solo per le versioni stabili.
- Non fare commit di: `materiali/`, file `.env`, chiavi, database locali, `CLAUDE.local.md`.

## Come lavorare con Claude in questo progetto
- Rispondere e scrivere la documentazione **in italiano**; il codice e gli identificatori possono essere in inglese o in italiano, ma in modo coerente all'interno della stessa sezione.
- **Prima il design, poi il codice**: le design doc vanno in `docs/superpowers/specs/AAAA-MM-GG-<tema>-design.md`.
- Preferire i pattern visti a lezione rispetto a soluzioni più sofisticate.
- Non inventare API delle librerie: se non sei sicuro, verificalo nelle slide o nella documentazione ufficiale.
- Le preferenze personali vanno in `CLAUDE.local.md` (ignorato da git), non in questo file.

## Comandi
Da completare quando esistono il `docker-compose.yml` e i test (avvio, test, lint).
