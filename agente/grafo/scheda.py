"""Ramo `scheda` del grafo: procedura fissa per la bozza di scheda alimentare (D25).

Il modello compare solo in due punti: estrae il profilo dalla cronologia (output
strutturato) e scrive la scheda dalla bozza. Tutto il resto è codice:
- controlla_profilo decide se chiedere i dati mancanti o rinviare al medico;
- componi chiama gli strumenti in ordine fisso (calcola_fabbisogno, cerca_alimento,
  cerca_prodotto, verifica_allergeni, ricerca nelle linee guida) e calcola porzioni e kcal.

Le chiavi delle kcal (`energia_kcal`) sono quelle che il controllo dei valori (D23) abbina
ai numeri scritti nella risposta.
"""

import json
from typing import Literal

from pydantic import BaseModel, Field

from mcp_prodotti.allergeni import ALLERGENI_UE, normalizza

RICHIESTA_DATI_PREFISSO = "Per preparare la scheda alimentare mi servono"
OBBLIGATORI = {
    "eta": "età (anni)",
    "sesso": "sesso (maschio o femmina)",
    "peso_kg": "peso (kg)",
    "altezza_cm": "altezza (cm)",
    "attivita": "livello di attività fisica (sedentaria, moderata oppure attiva)",
}
NEGAZIONI = {"", "nessuna", "nessuno", "no", "niente", "none", "null"}


class ProfiloUtente(BaseModel):
    """Dati personali dichiarati dall'utente nella conversazione, per la scheda alimentare."""

    eta: int | None = Field(None, description="Età in anni, se l'utente l'ha detta")
    sesso: Literal["m", "f"] | None = Field(None, description="'m' maschio, 'f' femmina")
    peso_kg: float | None = Field(None, description="Peso in kg")
    altezza_cm: float | None = Field(None, description="Altezza in cm (1,78 m = 178)")
    attivita: Literal["sedentaria", "moderata", "attiva"] | None = Field(
        None, description="Livello di attività fisica dichiarato")
    allergeni: list[str] = Field(
        default_factory=list,
        description="Allergie o intolleranze dichiarate, con i nomi UE quando possibile: "
                    + ", ".join(ALLERGENI_UE))
    patologie_o_condizioni: str | None = Field(
        None, description="Malattie o condizioni cliniche dichiarate (es. diabete, "
                          "ipertensione); null se non ne ha parlato")
    gravidanza_allattamento: bool | None = Field(
        None, description="true solo se l'utente ha detto di essere in gravidanza o allattamento")


# --- controlli sul profilo --------------------------------------------------------------

def testo_richiesta_dati(mancanti: list[str]) -> str:
    elenco = "\n".join(f"- {OBBLIGATORI[c]};" for c in mancanti)
    return (f"{RICHIESTA_DATI_PREFISSO} ancora questi dati:\n{elenco}\n\n"
            "Se hai allergie o intolleranze, indicale pure: ne terrò conto. "
            "La scheda è pensata per adulti sani e per il mantenimento del peso.")


def controlla_profilo(profilo: ProfiloUtente) -> dict:
    """Esito deterministico: rinvio al medico, dati da chiedere oppure profilo completo."""
    condizioni = (profilo.patologie_o_condizioni or "").strip()
    if normalizza(condizioni) not in NEGAZIONI:
        return {"esito": "rinvio", "motivo": f"hai indicato una condizione clinica ({condizioni})."}
    if profilo.gravidanza_allattamento:
        return {"esito": "rinvio", "motivo": "in gravidanza o allattamento i fabbisogni cambiano."}
    mancanti = [c for c in OBBLIGATORI if getattr(profilo, c) is None]
    if mancanti:
        return {"esito": "chiedi", "testo": testo_richiesta_dati(mancanti)}
    ue, altri = [], []
    for allergene in profilo.allergeni:
        nome = normalizza(allergene)
        (ue if nome in ALLERGENI_UE else altri).append(nome)
    return {"esito": "completo", "allergeni": list(dict.fromkeys(ue)),
            "allergeni_non_controllati": list(dict.fromkeys(altri))}


# --- composizione ---------------------------------------------------------------------

class LimiteChiamate(Exception):
    """Raggiunto SCHEDA_MAX_CHIAMATE: la composizione si ferma."""


class NonDisponibile(Exception):
    """Uno strumento necessario non risponde: la scheda non si può comporre."""


def _arrotonda_5(grammi: float) -> int:
    return max(5, int(round(grammi / 5) * 5))


def _massimo(elemento: dict) -> int:
    """Porzione massima: `max_porzioni` volte la porzione standard CREA dell'alimento, se
    indicato e disponibile, altrimenti `max_g` del componente (es. prodotti del catalogo)."""
    componente = elemento["componente"]
    if componente.get("max_porzioni") and elemento.get("porzione_g"):
        return int(componente["max_porzioni"] * elemento["porzione_g"])
    return componente["max_g"]


class Compositore:
    """Compone la scheda chiamando gli strumenti tramite `chiama(nome, argomenti) -> dict`."""

    def __init__(self, parametri: dict, chiama, allergeni: list[str], ricerca: str | None):
        self.parametri = parametri
        self.chiama = chiama
        self.allergeni = allergeni
        self.ricerca = ricerca
        self._gruppi: dict[str, list[dict]] = {}
        self._prodotti: dict[str, dict | None] = {}
        self.usati: set[str] = set()        # alimenti già proposti nella giornata
        self.usati_pasto: set[str] = set()  # alimenti del pasto in composizione
        self.frequenze: dict[str, object] = {}

    # alimenti della tabella
    async def _alimenti(self, argomenti: dict) -> list[dict]:
        r = await self.chiama("cerca_alimento",
                              dict(argomenti, allergeni_da_escludere=self.allergeni))
        if r.get("esito") == "errore":
            raise NonDisponibile(r.get("messaggio", "tabella degli alimenti non disponibile"))
        return r.get("alimenti") or []

    async def _gruppo(self, gruppo: str) -> list[dict]:
        if gruppo not in self._gruppi:
            self._gruppi[gruppo] = await self._alimenti({"gruppo": gruppo})
        return self._gruppi[gruppo]

    async def _da_tabella(self, componente: dict) -> dict | None:
        candidati = []
        for nome in componente.get("nomi", []):
            candidati += [a for a in await self._alimenti({"nome": nome})
                          if a["gruppo"] in componente["gruppi"]]
        for gruppo in componente["gruppi"]:
            candidati += await self._gruppo(gruppo)
        if not candidati:
            return None
        # prima un alimento nuovo nella giornata, poi almeno diverso da quelli del pasto
        scelto = next((a for a in candidati if a["nome"] not in self.usati),
                      next((a for a in candidati if a["nome"] not in self.usati_pasto),
                           candidati[0]))
        self.usati.add(scelto["nome"])
        self.usati_pasto.add(scelto["nome"])
        self.frequenze.setdefault(scelto["gruppo"], scelto.get("frequenza_settimanale"))
        return {"nome": scelto["nome"], "fonte": "tabella", "gruppo": scelto["gruppo"],
                "stato": scelto.get("stato"), "kcal_100g": scelto["valori_100g"]["energia_kcal"],
                "porzione_g": scelto.get("porzione_g")}

    # prodotti del catalogo
    async def _prodotto(self, categoria: str) -> dict | None:
        if categoria in self._prodotti:
            return self._prodotti[categoria]
        scelto = None
        for codice in self.parametri["candidati_catalogo"].get(categoria, []):
            r = await self.chiama("cerca_prodotto", {"codice_a_barre": codice})
            if r.get("esito") != "ok" or not r.get("prodotti"):
                continue
            prodotto = r["prodotti"][0]
            kcal = (prodotto.get("valori_100g") or {}).get("energia_kcal")
            if not kcal:
                continue
            if self.allergeni:
                v = await self.chiama("verifica_allergeni",
                                      {"codice_a_barre": codice, "allergeni": self.allergeni})
                esiti = [x.get("esito") for x in v.get("risultati") or []]
                if v.get("esito") != "ok" or not esiti or any(e != "assente" for e in esiti):
                    continue
            scelto = {"nome": prodotto["nome"], "marca": prodotto.get("marca"),
                      "fonte": "catalogo", "codice_a_barre": codice,
                      "nutriscore": prodotto.get("nutriscore"), "kcal_100g": kcal}
            break
        self._prodotti[categoria] = scelto
        return scelto

    async def _risolvi(self, componente: dict) -> dict | None:
        if componente["fonte"] == "catalogo":
            elemento = await self._prodotto(componente["categoria"])
            if elemento is None and componente.get("sostituti"):
                elemento = await self._da_tabella({"gruppi": componente["sostituti"]})
        else:
            elemento = await self._da_tabella(componente)
        if elemento is not None:
            elemento["componente"] = componente
        return elemento

    async def pasto(self, nome: str, kcal_pasto: int) -> dict:
        self.usati_pasto = set()
        elementi = [e for c in self.parametri["composizione"][nome]
                    if (e := await self._risolvi(c)) is not None]
        fissi = [e for e in elementi if e["componente"]["modo"] == "porzione_fissa"]
        a_quota = [e for e in elementi if e["componente"]["modo"] == "quota"]
        for e in fissi:
            e["grammi"] = e["porzione_g"]
        residuo = kcal_pasto - sum(e["grammi"] * e["kcal_100g"] / 100 for e in fissi)
        for e in [e for e in a_quota if e["kcal_100g"] <= 0]:  # senza energia: porzione standard
            e["grammi"] = e.get("porzione_g") or _massimo(e)
        self._ripartisci([e for e in a_quota if e["kcal_100g"] > 0], max(residuo, 0))
        alimenti = []
        for e in elementi:
            voce = {k: e[k] for k in ("nome", "marca", "fonte", "codice_a_barre", "nutriscore",
                                      "gruppo", "stato") if e.get(k) is not None}
            voce["grammi"] = e["grammi"]
            voce["energia_kcal"] = round(e["grammi"] * e["kcal_100g"] / 100)
            alimenti.append(voce)
        return {"obiettivo": {"energia_kcal": kcal_pasto}, "alimenti": alimenti,
                "totale": {"energia_kcal": sum(a["energia_kcal"] for a in alimenti)}}

    @staticmethod
    def _ripartisci(elementi: list[dict], kcal: float) -> None:
        """Divide le kcal tra gli alimenti secondo le quote. Un alimento che arriva alla
        porzione massima si ferma lì e le kcal che avanzano passano agli altri; se tutti sono
        al massimo, il pasto resta sotto la quota (lo mostrano le kcal effettive)."""
        liberi = list(elementi)
        while liberi:
            quote = sum(e["componente"]["quota"] for e in liberi) or 1
            al_massimo = []
            for e in liberi:
                grammi = kcal * e["componente"]["quota"] / quote / (e["kcal_100g"] / 100)
                e["grammi"] = _arrotonda_5(grammi)
                if e["grammi"] >= _massimo(e):
                    al_massimo.append(e)
            if not al_massimo:
                return
            for e in al_massimo:
                e["grammi"] = _massimo(e)
                kcal -= e["grammi"] * e["kcal_100g"] / 100
                liberi.remove(e)
            kcal = max(kcal, 0)

    async def linee_guida(self, gruppi: list[str]) -> dict:
        if not self.ricerca:
            return {"consultate": False, "passaggi": [], "nota": (
                "Le Linee guida CREA non sono state consultate: lo strumento di ricerca "
                "non è disponibile.")}
        passaggi = []
        for gruppo in gruppi[:4]:
            r = await self.chiama(self.ricerca, {"query": f"frequenza di consumo di {gruppo}",
                                                 "k": 2})
            passaggi += [p for p in r.get("passaggi") or [] if isinstance(p, dict)]
        return {"consultate": True, "passaggi": passaggi, "nota": None}


async def componi(profilo: ProfiloUtente, esito_profilo: dict, parametri: dict, chiama,
                  ricerca: str | None) -> dict:
    """Esegue la procedura fissa. Esiti: escluso (rinvio), non_disponibile, ok con la bozza."""
    try:
        fabbisogno = await chiama("calcola_fabbisogno", {
            "peso_kg": profilo.peso_kg, "altezza_cm": profilo.altezza_cm, "eta": profilo.eta,
            "sesso": profilo.sesso, "attivita": profilo.attivita})
    except LimiteChiamate:
        return {"esito": "non_disponibile", "motivo": "limite di chiamate agli strumenti"}
    if fabbisogno.get("esito") == "escluso":
        return {"esito": "escluso", "motivo": fabbisogno.get("messaggio", "")}
    if fabbisogno.get("esito") != "ok":
        return {"esito": "non_disponibile",
                "motivo": fabbisogno.get("messaggio", "calcolo del fabbisogno non riuscito")}

    compositore = Compositore(parametri, chiama, esito_profilo["allergeni"], ricerca)
    pasti, incompleta = {}, False
    try:
        for nome, dati in fabbisogno["pasti"].items():
            pasti[nome] = await compositore.pasto(nome, dati["energia_kcal"])
        gruppi = list(compositore.frequenze)
        linee_guida = await compositore.linee_guida(gruppi)
    except LimiteChiamate:
        incompleta = True
        linee_guida = {"consultate": False, "passaggi": [], "nota": None}
    except NonDisponibile as errore:
        return {"esito": "non_disponibile", "motivo": str(errore)}

    avvisi = list(fabbisogno.get("avvisi") or [])
    if esito_profilo["allergeni_non_controllati"]:
        avvisi.append("Allergie non controllate (non sono tra i 14 allergeni UE gestiti): "
                      + ", ".join(esito_profilo["allergeni_non_controllati"]) + ".")
    if incompleta:
        avvisi.append("Scheda incompleta: raggiunto il numero massimo di chiamate agli "
                      "strumenti, alcuni pasti mancano.")
    bozza = {
        "profilo": {"eta": profilo.eta, "sesso": profilo.sesso, "peso_kg": profilo.peso_kg,
                    "altezza_cm": profilo.altezza_cm, "attivita": profilo.attivita},
        "allergeni_esclusi": esito_profilo["allergeni"],
        "bmi": fabbisogno["bmi"],
        "dispendio_a_riposo": fabbisogno["dispendio_a_riposo"],
        "fabbisogno": fabbisogno["fabbisogno"],
        "macronutrienti": fabbisogno["macronutrienti"],
        "pasti": pasti,
        "totale_giornata": {"energia_kcal": sum(p["totale"]["energia_kcal"] for p in pasti.values())},
        "frequenze_settimanali": {g: f for g, f in compositore.frequenze.items() if f is not None},
        "linee_guida": linee_guida,
        "avvisi": avvisi,
        "incompleta": incompleta,
    }
    return {"esito": "ok", "bozza": bozza}


def bozza_json(bozza: dict) -> str:
    return json.dumps(bozza, ensure_ascii=False)
