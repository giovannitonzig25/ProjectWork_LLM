"""Script di acquisizione con httpx.MockTransport e orologio finto: niente rete, niente attese."""

import httpx
import pytest

from catalogo import acquisizione, db


class OrologioFinto:
    """Il tempo avanza solo quando lo script 'dorme'."""

    def __init__(self):
        self.adesso = 0.0
        self.attese: list[float] = []

    def __call__(self) -> float:
        return self.adesso

    def dormi(self, secondi: float) -> None:
        self.attese.append(secondi)
        self.adesso += secondi


def _prodotto_off(codice, nome="Prodotto", completati=True, **extra):
    base = {
        "code": codice,
        "product_name": nome,
        "brands": "Marca Uno, Marca Due",
        "nutriscore_grade": "c",
        "nutriments": {"energy-kcal_100g": 400, "fat_100g": 10, "sugars_100g": 20,
                       "salt_100g": 0.5, "proteins_100g": 8},
        "allergens_tags": ["en:gluten"],
        "traces_tags": ["en:nuts"],
        "states_tags": ["en:ingredients-completed"] if completati else ["en:ingredients-to-be-completed"],
    }
    base.update(extra)
    return base


class FintoOFF:
    """Simula Open Food Facts: 15 prodotti per categoria, registra le richieste ricevute."""

    def __init__(self, orologio, errori_iniziali=0, stato_errore=503):
        self.orologio = orologio
        self.richieste: list[tuple[float, httpx.Request]] = []
        self.errori_iniziali = errori_iniziali
        self.stato_errore = stato_errore
        self.prodotti: dict[str, dict] = {}  # risposte dell'endpoint "prodotto" per codice

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.richieste.append((self.orologio(), request))
        if self.errori_iniziali:
            self.errori_iniziali -= 1
            return httpx.Response(self.stato_errore, text="<html>Page temporarily unavailable</html>")
        if request.url.path == "/api/v2/search":
            categoria = request.url.params["categories_tags_en"]
            pagina = int(request.url.params["page"])
            base = 8000000000000 + list(acquisizione.CATEGORIE_OFF.values()).index(categoria) * 1000
            prodotti = [_prodotto_off(str(base + i), f"{categoria} {i}") for i in range(15)] if pagina == 1 else []
            return httpx.Response(200, json={"count": len(prodotti), "page": pagina, "products": prodotti})
        codice = request.url.path.rsplit("/", 1)[-1]
        if codice in self.prodotti:
            return httpx.Response(200, json={"code": codice, "status": 1, "product": self.prodotti[codice]})
        return httpx.Response(200, json={"code": "0", "status": 0, "status_verbose": "product not found"})

    def http(self):
        return httpx.Client(base_url="https://off.test", transport=httpx.MockTransport(self))


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOGO_DB_PATH", str(tmp_path / "catalogo.db"))
    monkeypatch.setenv("OFF_USER_AGENT", "ProvaTest/0.1 (test)")
    monkeypatch.setenv("OFF_MARGINE_SECONDI", "1")
    monkeypatch.setenv("OFF_MAX_TENTATIVI", "3")
    monkeypatch.setenv("CATALOGO_PRODOTTI_PER_CATEGORIA", "15")
    monkeypatch.setattr(acquisizione, "CODICI_EXTRA", tmp_path / "codici_extra.txt")
    return tmp_path


def _lancia(orologio, finto, argv=()):
    return acquisizione.main(list(argv), http=finto.http(), orologio=orologio, dormi=orologio.dormi)


# --- User-Agent e limiti ---------------------------------------------------

def test_user_agent_assente_nessuna_richiesta(ambiente, monkeypatch, capsys):
    monkeypatch.delenv("OFF_USER_AGENT")
    orologio = OrologioFinto()
    finto = FintoOFF(orologio)
    assert _lancia(orologio, finto) == 2
    assert finto.richieste == []
    assert "OFF_USER_AGENT" in capsys.readouterr().err


def test_user_agent_inviato(ambiente):
    orologio = OrologioFinto()
    finto = FintoOFF(orologio)
    _lancia(orologio, finto)
    assert all(r.headers["User-Agent"] == "ProvaTest/0.1 (test)" for _, r in finto.richieste)


def test_ricerche_distanziate_almeno_6_secondi(ambiente):
    orologio = OrologioFinto()
    finto = FintoOFF(orologio)
    _lancia(orologio, finto)
    istanti = [t for t, r in finto.richieste if r.url.path == "/api/v2/search"]
    assert len(istanti) == 4
    assert all(b - a >= 6 for a, b in zip(istanti, istanti[1:]))


def test_limitatore_prodotti_4_secondi():
    orologio = OrologioFinto()
    limitatore = acquisizione.Limitatore(margine=0, orologio=orologio, dormi=orologio.dormi)
    limitatore.attendi("prodotto")
    limitatore.attendi("prodotto")
    assert orologio.adesso == pytest.approx(4)


@pytest.mark.parametrize("stato", [429, 503])
def test_limite_superato_poi_riprova(ambiente, stato):
    orologio = OrologioFinto()
    finto = FintoOFF(orologio, errori_iniziali=1, stato_errore=stato)
    assert _lancia(orologio, finto) == 0
    assert finto.richieste[1][0] - finto.richieste[0][0] >= 12  # attesa crescente


def test_limite_superato_troppe_volte(ambiente, capsys):
    orologio = OrologioFinto()
    finto = FintoOFF(orologio, errori_iniziali=99)
    assert _lancia(orologio, finto) == 1
    assert len(finto.richieste) == 3  # OFF_MAX_TENTATIVI
    errore = capsys.readouterr().err
    assert "non risponde" in errore and "riprovare" in errore


# --- conversione dei campi -------------------------------------------------

def test_conversione_campi():
    riga = acquisizione.converti(_prodotto_off("8001234567890", "Biscotti"), "biscotti", "2026-11-30")
    assert riga["marca"] == "Marca Uno"
    assert riga["energia_kcal"] == 400.0
    assert riga["allergeni_verificabili"] is True
    assert riga["traces_tags"] == ["en:nuts"]


def test_conversione_preferisce_nome_italiano():
    off = _prodotto_off("8001234567890", "Cookies", product_name_it="Biscotti")
    assert acquisizione.converti(off, "biscotti", "x")["nome"] == "Biscotti"
    off = _prodotto_off("8001234567890", "Cookies", product_name_it="")
    assert acquisizione.converti(off, "biscotti", "x")["nome"] == "Cookies"


def test_conversione_valori_mancanti_restano_null():
    off = _prodotto_off("8001234567890", nutriments={"energy-kcal_100g": 400},
                        nutriscore_grade="unknown")
    riga = acquisizione.converti(off, "biscotti", "x")
    assert riga["zuccheri"] is None and riga["nutriscore"] is None


def test_ingredienti_non_completati_non_verificabile():
    off = _prodotto_off("8001234567890", completati=False, allergens_tags=[])
    assert acquisizione.converti(off, "biscotti", "x")["allergeni_verificabili"] is False


@pytest.mark.parametrize("off", [{"code": "", "product_name": "X"}, {"code": "800123", "product_name": ""}])
def test_scarta_senza_codice_o_nome(off):
    assert acquisizione.converti(off, "biscotti", "x") is None


# --- acquisizione una tantum, aggiornamento, riepilogo ----------------------

def test_acquisizione_completa_e_riepilogo(ambiente, capsys):
    orologio = OrologioFinto()
    assert _lancia(orologio, FintoOFF(orologio)) == 0
    conteggi = db.conteggi(db.apri_in_lettura())
    assert conteggi["totale"] == 60
    assert all(n == 15 for n in conteggi["per_categoria"].values())
    uscita = capsys.readouterr().out
    for testo in ("biscotti: 15", "Con allergeni: 60", "Con tracce: 60", "non verificabili: 0"):
        assert testo in uscita


def test_catalogo_gia_presente_nessuna_richiesta(ambiente, capsys):
    orologio = OrologioFinto()
    _lancia(orologio, FintoOFF(orologio))
    secondo = FintoOFF(orologio)
    assert _lancia(orologio, secondo) == 0
    assert secondo.richieste == []
    assert "già presente" in capsys.readouterr().out


def test_aggiornamento_senza_duplicati(ambiente):
    orologio = OrologioFinto()
    _lancia(orologio, FintoOFF(orologio))
    secondo = FintoOFF(orologio)
    assert _lancia(orologio, secondo, ["--aggiorna"]) == 0
    assert len(secondo.richieste) == 4
    assert db.conteggi(db.apri_in_lettura())["totale"] == 60


def test_ripresa_salta_categorie_gia_pronte(ambiente):
    orologio = OrologioFinto()
    # prima esecuzione interrotta dopo i biscotti: 1 ricerca riuscita, poi solo errori
    finto = FintoOFF(orologio)
    risposta_vera = finto.__call__
    chiamate = {"n": 0}

    def interrotto(request):
        chiamate["n"] += 1
        if chiamate["n"] > 1:
            return httpx.Response(503, text="<html></html>")
        return risposta_vera(request)

    http = httpx.Client(base_url="https://off.test", transport=httpx.MockTransport(interrotto))
    assert acquisizione.main([], http=http, orologio=orologio, dormi=orologio.dormi) == 1
    assert db.conteggi(db.apri_in_lettura())["per_categoria"]["biscotti"] == 15

    secondo = FintoOFF(orologio)
    assert _lancia(orologio, secondo) == 0
    categorie_cercate = [r.url.params["categories_tags_en"] for _, r in secondo.richieste]
    assert "Biscuits" not in categorie_cercate
    assert len(categorie_cercate) == 3


def test_codici_extra_e_prodotto_inesistente(ambiente, capsys):
    (ambiente / "codici_extra.txt").write_text(
        "# prodotti per i casi di prova\n8009999999999 biscotti\n", encoding="utf-8"
    )
    orologio = OrologioFinto()
    finto = FintoOFF(orologio)
    _lancia(orologio, finto)
    assert any(r.url.path == "/api/v2/product/8009999999999" for _, r in finto.richieste)
    assert "8009999999999: non trovato" in capsys.readouterr().err


def test_catalogo_completo_scarica_solo_i_codici_extra_mancanti(ambiente, capsys):
    orologio = OrologioFinto()
    _lancia(orologio, FintoOFF(orologio))
    prima = {p["codice_a_barre"]: p for p in db.per_categoria(db.apri_in_lettura())}
    (ambiente / "codici_extra.txt").write_text("8007777777777 cereali\n", encoding="utf-8")
    secondo = FintoOFF(orologio)
    secondo.prodotti["8007777777777"] = _prodotto_off("8007777777777", "Cereali da completare",
                                                      completati=False, allergens_tags=[])
    assert _lancia(orologio, secondo) == 0
    percorsi = [r.url.path for _, r in secondo.richieste]
    assert percorsi == ["/api/v2/product/8007777777777"]  # una richiesta, nessuna ricerca
    conn = db.apri_in_lettura()
    nuovo = db.per_codice(conn, "8007777777777")
    assert not nuovo["allergeni_verificabili"]
    dopo = {p["codice_a_barre"]: p for p in db.per_categoria(conn)}
    assert len(dopo) == 61 and all(dopo[c] == p for c, p in prima.items())  # resto invariato
    assert "non verificabili: 1" in capsys.readouterr().out


def test_catalogo_completo_con_codici_extra_presenti_nessuna_richiesta(ambiente, capsys):
    (ambiente / "codici_extra.txt").write_text("8000000000001 biscotti\n", encoding="utf-8")
    orologio = OrologioFinto()
    _lancia(orologio, FintoOFF(orologio))  # il codice è tra quelli della ricerca dei biscotti
    secondo = FintoOFF(orologio)
    assert _lancia(orologio, secondo) == 0
    assert secondo.richieste == []
    assert "già presente" in capsys.readouterr().out


def test_codici_extra_con_categoria_non_valida(ambiente, capsys):
    (ambiente / "codici_extra.txt").write_text("8000000000001 pasta\n", encoding="utf-8")
    orologio = OrologioFinto()
    finto = FintoOFF(orologio)
    assert _lancia(orologio, finto) == 1
    assert finto.richieste == []
    assert "pasta" in capsys.readouterr().err
