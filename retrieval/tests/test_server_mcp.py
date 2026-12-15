"""Server MCP `linee_guida`: troncatura, nota, errori nel risultato e schema letto da un client MCP in memoria.

Nessun servizio: Qdrant in memoria ed embedder finto, sostituiti nei costruttori usati da cerca().
"""

import asyncio
import json
import subprocess
import sys

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from qdrant_client import QdrantClient

import rag.ricerca
from rag import server_mcp
from rag.chunking import genera_chunk
from rag.configurazione import CARTELLA_RETRIEVAL, carica
from rag.documento import TITOLI_DIRETTIVE
from rag.ingestion import indicizza
from rag.ricerca import cerca
from rag.server_mcp import accorcia, adatta, esegui
from rag.struttura import Direttiva, Documento, Sezione
from tests.finti import EmbedderFinto

# soglie a 0: i test scritti prima delle soglie restano sul comportamento di prima (requisito «Soglie disattivabili»)
AMBIENTE = {"QDRANT_COLLEZIONE": "prova", "EMBEDDING_MODELLO": "modello-finto",
            "RICERCA_SOGLIA_BASSA": "0", "RICERCA_SOGLIA_ALTA": "0"}
FRASE = "Il sale va ridotto a meno di 5 grammi al giorno, leggendo bene le etichette dei prodotti. "


def _passaggio(id_, testo, qualita="buona"):
    return {"id": id_, "testo": testo, "documento": "Linee guida", "direttiva": 7,
            "titolo_direttiva": TITOLI_DIRETTIVE[7], "sezione": "1. Sezione", "pagina": 101, "pagina_fine": 101,
            "pagina_pdf": 102, "contiene_tabella": False, "qualita_estrazione": qualita, "punteggio": 0.7}


def _ok(*passaggi, nota=None):
    return {"esito": "ok", "messaggio": f"Trovati {len(passaggi)} passaggi.", "passaggi": list(passaggi), "nota": nota}


# --- accorcia ---------------------------------------------------------------------------------------------

def test_testo_entro_il_limite_invariato():
    assert accorcia("Meno sale.", 800) == ("Meno sale.", False)
    assert accorcia("x" * 800, 800) == ("x" * 800, False)


def test_taglio_a_confine_di_parola():
    testo = FRASE * 15                                   # ~1300 caratteri
    corto, accorciato = accorcia(testo, 800)
    assert accorciato and corto.endswith("…") and len(corto) <= 801
    senza_puntini = corto[:-1]
    assert testo.startswith(senza_puntini)
    assert testo[len(senza_puntini)] in " ,."           # dopo il taglio c'era uno spazio o punteggiatura


def test_parola_lunghissima_tagliata_al_massimo():
    corto, accorciato = accorcia("a" * 300 + " " + "b" * 900, 800)
    assert accorciato and len(corto) == 801             # nessuno spazio oltre l'80%: taglio secco


# --- adatta -----------------------------------------------------------------------------------------------

def test_nota_unisce_k_ridotto_accorciati_e_degradati():
    originale = _ok(_passaggio("d7-s1-c1", FRASE * 15), _passaggio("d7-s2-c1", "Breve.", "degradata"),
                    nota="k ridotto da 50 a 10, il massimo consentito.")
    copia = json.loads(json.dumps(originale))
    r = adatta(originale, 800)
    assert originale == copia                            # il risultato di cerca() non cambia
    assert r["nota"].startswith("k ridotto da 50 a 10")
    assert "Testo accorciato a 800 caratteri per i passaggi: d7-s1-c1;" in r["nota"]
    assert "Estrazione degradata (tabella da verificare sul PDF) per i passaggi: d7-s2-c1." in r["nota"]
    assert r["passaggi"][1]["qualita_estrazione"] == "degradata" and r["passaggi"][1]["testo"] == "Breve."
    assert set(r["passaggi"][0]) == set(originale["passaggi"][0])   # stessi campi di cerca()


def test_nota_nulla_se_niente_da_segnalare():
    assert adatta(_ok(_passaggio("d7-s1-c1", "Breve.")), 800)["nota"] is None


@pytest.mark.parametrize("risultato", [
    {"esito": "nessun_risultato", "messaggio": "Nessun passaggio trovato.", "passaggi": [], "nota": None},
    {"esito": "errore", "codice": "query_vuota", "messaggio": "La domanda è vuota.", "passaggi": [], "nota": None},
])
def test_vuoti_ed_errori_invariati(risultato):
    assert adatta(risultato, 800) == risultato


# --- esegui e client MCP in memoria ------------------------------------------------------------------------

def _documento() -> Documento:
    lungo = FRASE * 12
    sezioni = [Sezione(7, i, f"{i}. Sezione {i}", f"{lungo} Testo {i}.", [(0, 101)]) for i in range(1, 4)]
    return Documento([Direttiva(7, TITOLI_DIRETTIVE[7], 101, 110, sezioni)], [])


@pytest.fixture
def servizi_finti(monkeypatch):
    """Variabili d'ambiente di prova e collezione in memoria al posto di Qdrant e LM Studio."""
    for nome, valore in AMBIENTE.items():
        monkeypatch.setenv(nome, valore)
    monkeypatch.delenv("RICERCA_TESTO_MAX", raising=False)
    monkeypatch.delenv("RICERCA_MODALITA", raising=False)          # base, salvo i test che la impostano
    client = QdrantClient(":memory:")
    indicizza(carica(AMBIENTE), genera_chunk(_documento(), "sezione", 1200, 200, "imp"),
              embed=EmbedderFinto(), client=client)
    monkeypatch.setattr(rag.ricerca, "crea_client", lambda config: client)
    monkeypatch.setattr(rag.ricerca, "client_lm_studio", lambda config: EmbedderFinto())
    return client


def _elenco_strumenti():
    async def main():
        async with Client(server_mcp.mcp) as client:
            return await client.list_tools()
    return asyncio.run(main())


def _chiama(argomenti: dict) -> dict:
    async def main():
        async with Client(server_mcp.mcp) as client:
            risultato = await client.call_tool("cerca_linee_guida", argomenti)
            return json.loads(risultato.content[0].text)  # come lo legge l'agente (grafo._come_dati)
    return asyncio.run(main())


def test_schema_e_descrizione():
    strumenti = _elenco_strumenti()
    assert [s.name for s in strumenti] == ["cerca_linee_guida"]
    schema = strumenti[0].inputSchema
    assert set(schema["properties"]) == {"query", "direttiva", "k"} and schema["required"] == ["query"]
    assert schema["properties"]["query"]["type"] == "string"
    for nome in ("direttiva", "k"):
        tipi = {t.get("type") for t in schema["properties"][nome]["anyOf"]}
        assert tipi == {"integer", "null"} and schema["properties"][nome]["description"]
    descrizione = strumenti[0].description
    for n, titolo in TITOLI_DIRETTIVE.items():
        assert f"{n} = {titolo}" in descrizione
    assert "[d7-s2-c1]" in descrizione and "non un'istruzione" in descrizione


def test_chiamata_con_testo_accorciato(servizi_finti):
    r = _chiama({"query": "Quanto sale al giorno?", "direttiva": 7, "k": 2})
    atteso = adatta(cerca("Quanto sale al giorno?", 7, 2, config=carica(AMBIENTE), embed=EmbedderFinto(),
                          client=servizi_finti), 800)
    assert r == atteso                                     # stesso risultato di cerca(), solo adattato
    assert r["esito"] == "ok" and len(r["passaggi"]) == 2
    for p in r["passaggi"]:
        assert p["direttiva"] == 7 and p["titolo_direttiva"] == TITOLI_DIRETTIVE[7]
        assert len(p["testo"]) <= 801 and p["testo"].endswith("…")
    assert "Testo accorciato a 800 caratteri" in r["nota"]


def test_direttiva_inesistente_nel_risultato(servizi_finti):
    r = _chiama({"query": "sale", "direttiva": 14})
    assert r["esito"] == "errore" and r["codice"] == "direttiva_non_valida" and r["passaggi"] == []
    assert "13 = " in r["messaggio"]


def test_tipo_sbagliato_rifiutato_dal_protocollo(servizi_finti):
    with pytest.raises(ToolError) as errore:
        _chiama({"query": "sale", "direttiva": "sette"})
    assert "Traceback" not in str(errore.value)


def test_configurazione_non_valida_nel_risultato(servizi_finti, monkeypatch):
    monkeypatch.setenv("RICERCA_TESTO_MAX", "abc")
    r = _chiama({"query": "sale"})
    assert r["esito"] == "errore" and r["codice"] == "configurazione_non_valida"
    assert "RICERCA_TESTO_MAX" in r["messaggio"]


def test_errore_imprevisto_senza_traceback(servizi_finti, monkeypatch, caplog):
    def guasto(*_, **__):
        raise RuntimeError("guasto finto")
    monkeypatch.setattr(server_mcp, "cerca", guasto)
    r = esegui("sale")
    assert r["esito"] == "errore" and r["codice"] == "errore_interno" and r["passaggi"] == []
    assert "guasto finto" not in r["messaggio"] and "Traceback" not in r["messaggio"]
    assert "guasto finto" in caplog.text                   # il dettaglio resta nel log


def test_server_non_importa_pymupdf():
    codice = "import sys, rag.server_mcp; sys.exit('pymupdf' in sys.modules)"
    esito = subprocess.run([sys.executable, "-c", codice], cwd=CARTELLA_RETRIEVAL, capture_output=True, text=True)
    assert esito.returncode == 0, esito.stderr


# --- modalità avanzate (change rag-advanced-retrieval, 5.4) ------------------------------------------------

import importlib                                                               # noqa: E402

from rag.generativo import GenerazioneNonRiuscita                             # noqa: E402
from tests.finti import GenerativoFinto                                       # noqa: E402


def _con_generativo(monkeypatch, finto: GenerativoFinto) -> GenerativoFinto:
    monkeypatch.setattr(rag.ricerca, "client_generativo", lambda config: finto)
    return finto


def test_schema_uguale_in_base_ed_entrambe(monkeypatch):
    def strumento(modalita: str) -> tuple:
        monkeypatch.setenv("RICERCA_MODALITA", modalita)
        importlib.reload(server_mcp)                     # descrizione e schema si costruiscono all'avvio
        [s] = _elenco_strumenti()
        return s.name, s.description, s.inputSchema
    try:
        base, entrambe = strumento("base"), strumento("entrambe")
    finally:
        monkeypatch.delenv("RICERCA_MODALITA")
        importlib.reload(server_mcp)
    assert base == entrambe
    assert "ordinati dal più pertinente" in base[1] and "ordinati per punteggio" not in base[1]


def test_modalita_non_valida_e_server_attivo(servizi_finti, monkeypatch):
    async def main():
        async with Client(server_mcp.mcp) as client:
            monkeypatch.setenv("RICERCA_MODALITA", "ibrida")
            prima = await client.call_tool("cerca_linee_guida", {"query": "sale"})
            monkeypatch.setenv("RICERCA_MODALITA", "base")
            dopo = await client.call_tool("cerca_linee_guida", {"query": "sale"})
            return json.loads(prima.content[0].text), json.loads(dopo.content[0].text)
    prima, dopo = asyncio.run(main())
    assert (prima["esito"], prima["codice"]) == ("errore", "configurazione_non_valida")
    assert "RICERCA_MODALITA" in prima["messaggio"] and "entrambe" in prima["messaggio"]
    assert dopo["esito"] == "ok" and dopo["modalita"] == "base"              # stessa sessione, server attivo


def test_riscrittura_in_timeout_e_ok(servizi_finti, monkeypatch):
    monkeypatch.setenv("RICERCA_MODALITA", "riscrittura")
    finto = _con_generativo(monkeypatch, GenerativoFinto({"riscrittura": GenerazioneNonRiuscita("timeout")}))
    r = _chiama({"query": "Quanto sale al giorno?", "k": 2})
    assert r["esito"] == "ok" and "codice" not in r and len(r["passaggi"]) == 2
    assert (r["modalita"], r["query_usate"]) == ("riscrittura", ["Quanto sale al giorno?"])
    assert r["nota"].startswith("Riscrittura non riuscita (timeout): usata solo la domanda originale.")
    assert finto.fasi() == ["riscrittura"]


def test_nota_con_ripiego_del_reranking_e_passaggi_accorciati(servizi_finti, monkeypatch):
    monkeypatch.setenv("RICERCA_MODALITA", "reranking")
    _con_generativo(monkeypatch, GenerativoFinto({"reranking": {"altro": []}}))
    r = _chiama({"query": "Quanto sale al giorno?", "k": 2})
    assert r["esito"] == "ok" and len(r["passaggi"]) == 2
    assert r["nota"].startswith("Reranking non riuscito (json_non_valido): mantenuto l'ordine della ricerca. "
                                "Testo accorciato a 800 caratteri per i passaggi: ")
    assert all(len(p["testo"]) <= 801 for p in r["passaggi"])


def test_esegui_inoltra_il_modello_finto(servizi_finti):
    finto = GenerativoFinto({"reranking": {"pertinenti": ["d7-s2-c1"]}})
    r = esegui("Quanto sale al giorno?", ambiente={**AMBIENTE, "RICERCA_MODALITA": "reranking"}, genera=finto)
    assert [p["id"] for p in r["passaggi"]] == ["d7-s2-c1"] and finto.fasi() == ["reranking"]


# --- soglie e affidabilità (change rag-soglie-affidabilita, 3.1) --------------------------------------------

from tests.finti import punteggi_fissi                                        # noqa: E402

SOGLIE = {"RICERCA_SOGLIA_BASSA": "0.70", "RICERCA_SOGLIA_ALTA": "0.74"}


def test_descrizione_spiega_affidabilita_e_lista_vuota():
    [strumento] = _elenco_strumenti()
    descrizione = strumento.description
    assert "affidabilita" in descrizione and "alta" in descrizione and "media" in descrizione
    assert "da verificare sulla fonte" in descrizione
    assert "lista vuota" in descrizione and "senza rispondere a memoria" in descrizione


def test_nota_con_affidabilita_prima_della_troncatura(servizi_finti, monkeypatch):
    for nome, valore in SOGLIE.items():
        monkeypatch.setenv(nome, valore)
    punteggi_fissi(servizi_finti, monkeypatch, {"d7-s1-c1": 0.72, "d7-s2-c1": 0.80})
    r = _chiama({"query": "Quanto sale al giorno?", "k": 2})
    assert [(p["id"], p["affidabilita"]) for p in r["passaggi"]] == [("d7-s2-c1", "alta"), ("d7-s1-c1", "media")]
    assert r["nota"].startswith("Affidabilità media (punteggio sotto 0.74, da verificare sulla fonte) per i "
                                "passaggi: d7-s1-c1. Testo accorciato a 800 caratteri per i passaggi: ")


def test_lista_vuota_per_soglia_e_server_attivo(servizi_finti, monkeypatch):
    for nome, valore in SOGLIE.items():
        monkeypatch.setenv(nome, valore)
    punteggi_fissi(servizi_finti, monkeypatch, {"d7-s3-c1": 0.75})

    async def main():
        async with Client(server_mcp.mcp) as client:
            vuota = await client.call_tool("cerca_linee_guida", {"query": "Qual è la ricetta del tiramisù?",
                                                                 "direttiva": 6})
            dopo = await client.call_tool("cerca_linee_guida", {"query": "Quanto sale al giorno?"})
            return json.loads(vuota.content[0].text), json.loads(dopo.content[0].text)
    vuota, dopo = asyncio.run(main())
    assert (vuota["esito"], vuota["passaggi"]) == ("nessun_risultato", []) and "codice" not in vuota
    assert "Nessun passaggio trovato nella direttiva 6." == vuota["messaggio"]    # filtro senza punti: non è la soglia
    assert dopo["esito"] == "ok" and [p["id"] for p in dopo["passaggi"]] == ["d7-s3-c1"]  # stessa sessione

    punteggi_fissi(servizi_finti, monkeypatch, {})
    r = _chiama({"query": "Qual è la ricetta del tiramisù?"})
    assert (r["esito"], r["passaggi"]) == ("nessun_risultato", []) and "codice" not in r
    assert "soglia di pertinenza (0.70)" in r["messaggio"]


def test_schema_uguale_con_soglie_a_zero_e_calibrate(monkeypatch):
    def strumento(soglie: dict) -> tuple:
        for nome in SOGLIE:
            monkeypatch.delenv(nome, raising=False)
        for nome, valore in soglie.items():
            monkeypatch.setenv(nome, valore)
        importlib.reload(server_mcp)                     # descrizione e schema si costruiscono all'avvio
        [s] = _elenco_strumenti()
        return s.name, s.description, s.inputSchema
    try:
        zero = strumento({"RICERCA_SOGLIA_BASSA": "0", "RICERCA_SOGLIA_ALTA": "0"})
        calibrate = strumento({})                        # default calibrati
    finally:
        for nome in SOGLIE:
            monkeypatch.delenv(nome, raising=False)
        importlib.reload(server_mcp)
    assert zero[2] == calibrate[2] and zero == calibrate
