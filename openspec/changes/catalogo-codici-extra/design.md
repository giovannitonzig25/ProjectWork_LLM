# Design

## Context

Vedi `proposal.md`. In `catalogo/acquisizione.py`:
- `main` termina subito, senza richieste, se `catalogo_completo(conteggi)` è vero e manca `--aggiorna`;
- altrimenti `acquisisci` fa le ricerche per le categorie incomplete, poi scarica **tutti** i codici extra.

I test usano un client HTTP finto (`httpx.MockTransport`) che conta le richieste.

## Goals / Non-Goals

**Goals:** aggiungere un prodotto scelto a mano senza toccare il resto del catalogo, con il minimo di richieste.

**Non-Goals:**
- rimuovere dal catalogo i prodotti tolti da `codici_extra.txt`, che si toglie a mano o con `--aggiorna` su un catalogo nuovo;
- scegliere i prodotti in automatico.

## Decisions

### 1. Una funzione `codici_mancanti(conn, codici_extra)` e un ramo in `main`
- `codici_mancanti` restituisce le coppie `(codice, categoria)` il cui codice non è nel database. Usa la query già esistente `db.per_codice`.
- In `main`, con il catalogo completo e senza `--aggiorna`:
  - se `codici_mancanti` è vuota, si comporta come oggi: messaggio «già presente e completo» e nessuna richiesta;
  - altrimenti scarica solo quei codici, con la stessa logica del ciclo dei codici extra, poi stampa il riepilogo.
- Il ciclo dei codici extra di `acquisisci` diventa una funzione `scarica_codici(conn, client, codici, oggi)`, riusata sia da `acquisisci` sia dal nuovo ramo. Così il codice non si duplica.

*Alternativa scartata*: un'opzione `--solo-extra` da riga di comando. È più esplicita, ma il container non la userebbe, e dimenticarla porterebbe a `--aggiorna`.

### 2. Il prodotto "non verificabile"
- **Criteri**: è in una delle 4 categorie del catalogo, è venduto in Italia, ha un nome, non ha `en:ingredients-completed` negli `states_tags`, e se possibile ha la lista allergeni vuota (il caso più insidioso: «sembra senza allergeni, ma il dato non è completo»).
- **Ricerca**: `GET /api/v2/search` con `states_tags=en:ingredients-to-be-completed`, `countries_tags_en=Italy` e la categoria. È una ricerca a mano, fatta una volta sola, con lo User-Agent del progetto e nel rispetto dei limiti. Se Open Food Facts risponde 503, si riprova più tardi.
- **Come è andata (01/12/2026)**: la ricerca dell'API ha risposto sempre 503, quindi il candidato si è cercato nelle **esportazioni** di Open Food Facts (Spec §4.3), con un file delta giornaliero filtrato per Italia, categoria e stato. Scelto Yogurt fior fiore Coop (`8001120743220`).
- **Commento in `codici_extra.txt`**: il codice viene annotato con nome e motivo.

## Risks / Trade-offs

- [Su Open Food Facts il prodotto può essere completato in futuro, e allora non sarebbe più "non verificabile"] → Il catalogo è un'istantanea salvata una volta. Il caso di prova usa il catalogo locale, quindi resta stabile finché non si rigenera. Lo si annota nel README.
- [Ricerca di Open Food Facts spesso in 503] → Il task della ricerca può slittare. La modifica allo script e i test non ne dipendono.
