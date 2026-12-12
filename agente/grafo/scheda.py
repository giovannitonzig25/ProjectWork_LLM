"""Ramo `scheda` del grafo: procedura fissa per il piano alimentare settimanale (D25, D26).

Il modello compare solo in due punti: estrae il profilo dalla cronologia (output
strutturato) e scrive l'introduzione dal riepilogo. Tutto il resto è codice:
- controlla_profilo decide se chiedere i dati mancanti o rinviare al medico;
- componi chiama gli strumenti in ordine fisso (calcola_fabbisogno, cerca_alimento,
  cerca_prodotto, verifica_allergeni, ricerca nelle linee guida), distribuisce le fonti
  proteiche nella settimana secondo la Tabella 9.1 delle Linee guida CREA 2018 e calcola
  porzioni e kcal di sette giorni;
- tabelle_markdown scrive il piano in tabelle, così il modello non ricopia i numeri.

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
    """Dati personali dichiarati dall'utente nella conversazione, per il piano alimentare."""

    eta: int | None = Field(None, description="Età in anni, se l'utente l'ha detta")
    sesso: Literal["m", "f"] | None = Field(None, description="'m' maschio, 'f' femmina")
    peso_kg: float | None = Field(None, description="Peso in kg")
    altezza_cm: float | None = Field(None, description="Altezza in cm (1,78 m = 178)")
    attivita: Literal["sedentaria", "moderata", "attiva"] | None = Field(
        None, description="Livello di attività fisica dichiarato")
    allergeni: list[str] = Field(
        default_factory=list,
        description="Allergie, intolleranze o alimenti che l'utente dice di non poter mangiare, "
                    "dichiarati in qualsiasi messaggio della conversazione. Usa i nomi UE "
                    "quando possibile (" + ", ".join(ALLERGENI_UE) + "), altrimenti il nome "
                    "dell'alimento (es. fagioli, fragole)")
    patologie_o_condizioni: str | None = Field(
        None, description="Malattie o condizioni cliniche dichiarate (es. diabete, "
                          "ipertensione); null se non ne ha parlato")
    gravidanza_allattamento: bool | None = Field(
        None, description="true solo se l'utente ha detto di essere in gravidanza o allattamento")
    si_allena: bool | None = Field(
        None, description="true se l'utente dice di allenarsi regolarmente (palestra, sport); "
                          "null se non ne ha parlato")
    massa_grassa_percentuale: float | None = Field(
        None, description="Massa grassa dichiarata in % del peso, all'incirca (ad es. da "
                          "bioimpedenza o plicometria); null se non l'ha indicata")
    massa_grassa_kg: float | None = Field(
        None, description="Massa grassa dichiarata in kg, solo se l'utente la dà in kg")
    massa_magra_kg: float | None = Field(
        None, description="Massa magra dichiarata in kg, solo se l'utente la indica")


# campi facoltativi del profilo passati a calcola_fabbisogno solo se presenti
COMPOSIZIONE = ("si_allena", "massa_grassa_percentuale", "massa_grassa_kg", "massa_magra_kg")


# --- controlli sul profilo --------------------------------------------------------------

def testo_richiesta_dati(mancanti: list[str]) -> str:
    elenco = "\n".join(f"- {OBBLIGATORI[c]};" for c in mancanti)
    return (f"{RICHIESTA_DATI_PREFISSO} ancora questi dati:\n{elenco}\n\n"
            "Se hai allergie, intolleranze o alimenti che non puoi mangiare, indicali pure: "
            "li escluderò dal piano.\n\n"
            "Se ti alleni e conosci, anche all'incirca, la tua massa grassa (ad esempio da "
            "bioimpedenza o plicometria), indicala: il calcolo sarà più preciso.\n\n"
            "Il piano è a scelta libera, con una settimana tipo, pensato per adulti sani e per "
            "il mantenimento del peso.")


def controlla_profilo(profilo: ProfiloUtente) -> dict:
    """Esito deterministico: rinvio al medico, dati da chiedere oppure profilo completo.
    Con esito `completo`, `allergeni` sono i 14 allergeni UE e `evitare` gli altri alimenti."""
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
        if nome in NEGAZIONI:
            continue
        (ue if nome in ALLERGENI_UE else altri).append(nome)
    return {"esito": "completo", "allergeni": list(dict.fromkeys(ue)),
            "evitare": list(dict.fromkeys(altri))}


# --- esclusione per nome (alimenti fuori dai 14 allergeni UE) ----------------------------

def _radice(termine: str) -> str:
    """'fagioli' -> 'fagiol' (copre anche 'fagiolo'); i termini corti restano interi."""
    termine = normalizza(termine)
    return termine[:-1] if len(termine) > 4 else termine


def nomina(nome_alimento: str, termine: str) -> bool:
    """True se una parola del nome comincia con la radice del termine (o il nome contiene il
    termine composto, es. 'frutta secca'). L'errore va verso l'esclusione: è la parte prudente."""
    nome = normalizza(nome_alimento)
    radice = _radice(termine)
    if " " in radice:
        return radice in nome
    return any(parola.startswith(radice) for parola in nome.replace("'", " ").split())


def _corrisponde(nome_alimento: str, nomi: list[str]) -> bool:
    nome = normalizza(nome_alimento)
    return any(normalizza(n) in nome for n in nomi)


# --- calendario delle fonti proteiche (Tabella 9.1, D26) --------------------------------

def errore_configurazione(parametri: dict) -> str | None:
    """Motivo leggibile se la configurazione della settimana non è valida, altrimenti None."""
    settimana = parametri.get("settimana") or {}
    fonti = parametri.get("fonti_proteiche") or {}
    if not settimana.get("giorni") or not settimana.get("pasti_principali"):
        return "configurazione della settimana incompleta (giorni o pasti principali)"
    if not fonti.get("fonte"):
        return "fonte delle frequenze settimanali mancante"
    livelli = fonti.get("livelli") or []
    if not livelli or not fonti.get("tipi"):
        return "livelli o tipi delle fonti proteiche mancanti"
    for tipo in fonti["tipi"]:
        mancanti = [str(l) for l in livelli if str(l) not in (tipo.get("volte") or {})]
        if not tipo.get("id") or not tipo.get("gruppo") or mancanti:
            return (f"fonte proteica '{tipo.get('id') or tipo.get('etichetta') or '?'}' senza "
                    f"gruppo o senza le volte per i livelli {', '.join(mancanti) or '?'}")
    return _errore_piano(parametri.get("piano"))


def _errore_piano(piano: dict | None) -> str | None:
    """Sezione `piano` (piano a scelta libera): alternative, opzioni, pasto principale, consigli."""
    if not piano:
        return "configurazione del piano a scelta libera mancante"
    alternative = (piano.get("colazione") or {}).get("alternative") or []
    if not alternative:
        return "alternative della colazione mancanti nel piano"
    for n, componenti in enumerate(alternative, 1):
        if not componenti or any("quota" not in c for c in componenti):
            return f"alternativa {n} della colazione senza componenti o senza quota"
    for pasto in ("spuntino", "merenda"):
        if not (piano.get(pasto) or {}).get("opzioni"):
            return f"opzioni dello {pasto} mancanti nel piano" if pasto == "spuntino" \
                else f"opzioni della {pasto} mancanti nel piano"
    principale = piano.get("principale") or {}
    for parte in ("pasti", "carboidrati", "condimento", "verdura"):
        if not principale.get(parte):
            return f"pasto principale senza {parte} nel piano"
    if not piano.get("consigli") or any(not c.get("testo") for c in piano["consigli"]):
        return "consigli del piano mancanti o senza testo"
    return None


def livello_piu_vicino(kcal: float, livelli: list[int]) -> int:
    """Colonna della Tabella 9.1 più vicina al fabbisogno; a parità la più bassa."""
    return min(livelli, key=lambda livello: (abs(kcal - livello), livello))


def volte_settimanali(tipi: list[dict], livello: int, disponibili: set[str]) -> tuple[dict, int]:
    """Volte a settimana di ogni tipo disponibile nella colonna `livello`. Le volte dei tipi
    non disponibili passano, una alla volta, al tipo con più margine rispetto al suo valore
    più alto nella Tabella 9.1; quelle che non trovano posto sono restituite come avanzate."""
    ordine = {t["id"]: i for i, t in enumerate(tipi)}
    massimo = {t["id"]: max(t["volte"].values()) for t in tipi}
    volte = {t["id"]: t["volte"][str(livello)] for t in tipi if t["id"] in disponibili}
    da_dare = sum(t["volte"][str(livello)] for t in tipi if t["id"] not in disponibili)
    avanzate = 0
    for _ in range(da_dare):
        candidati = [i for i in volte if volte[i] < massimo[i]]
        if not candidati:
            avanzate += 1
            continue
        scelto = max(candidati, key=lambda i: (massimo[i] - volte[i], -ordine[i]))
        volte[scelto] += 1
    return volte, avanzate


def calendario(volte: dict[str, int], pasti: int,
               abbinamenti: list[list[str]] = ()) -> list[list[str]]:
    """Tipi proteici di ognuno dei `pasti` principali della settimana (pranzo 1, cena 1, …).

    Con N porzioni, i pasti con una porzione in più sono N mod `pasti`, distribuiti a
    intervalli regolari. Quando un pasto ne ha due (Tabella 9.1: 15 o 18 porzioni su 14
    pasti), si usano prima gli `abbinamenti` consueti della configurazione (es. uova e
    formaggi in una frittata), a turno; poi, se non bastano, i due tipi con più porzioni
    rimaste. Le porzioni singole seguono una sequenza che prende ogni volta il tipo con più
    porzioni rimaste, diverso dal precedente; a parità vince l'ordine della configurazione.
    """
    totale = sum(volte.values())
    base, extra = divmod(totale, pasti)
    conteggi = [base] * pasti
    for k in range(extra):
        conteggi[k * pasti // extra] += 1
    ordine = {tipo: i for i, tipo in enumerate(volte)}
    rimaste = dict(volte)

    coppie, doppi = [], conteggi.count(2)
    while len(coppie) < doppi:
        presa = False
        for a, b in abbinamenti:
            if len(coppie) < doppi and rimaste.get(a, 0) > 0 and rimaste.get(b, 0) > 0:
                coppie.append([a, b])
                rimaste[a] -= 1
                rimaste[b] -= 1
                presa = True
        if not presa:
            break
    while len(coppie) < doppi:
        presenti = sorted((t for t in rimaste if rimaste[t] > 0),
                          key=lambda t: (-rimaste[t], ordine[t]))
        coppia = presenti[:2] if len(presenti) > 1 else presenti * 2
        coppie.append(coppia)
        for t in coppia:
            rimaste[t] -= 1

    singole, precedente = [], None
    for _ in range(sum(rimaste.values())):
        presenti = [t for t in rimaste if rimaste[t] > 0]
        scelto = max([t for t in presenti if t != precedente] or presenti,
                     key=lambda t: (rimaste[t], -ordine[t]))
        singole.append(scelto)
        rimaste[scelto] -= 1
        precedente = scelto

    risultato = []
    for conteggio in conteggi:
        if conteggio == 2:
            risultato.append(coppie.pop(0))
        else:
            risultato.append([singole.pop(0) for _ in range(conteggio)])
    return risultato


# --- composizione ---------------------------------------------------------------------

class LimiteChiamate(Exception):
    """Raggiunto SCHEDA_MAX_CHIAMATE: la composizione si ferma."""


class NonDisponibile(Exception):
    """Uno strumento necessario non risponde: il piano non si può comporre."""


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
    """Compone il piano chiamando gli strumenti tramite `chiama(nome, argomenti) -> dict`.

    La scelta degli alimenti ruota: ogni chiave di scelta (componente di un pasto, tipo
    proteico) ha un puntatore che avanza; si preferisce un alimento non ancora usato nella
    giornata, poi uno non usato nel pasto. A parità di dati il piano è identico.
    """

    def __init__(self, parametri: dict, chiama, allergeni: list[str], evitare: list[str],
                 ricerca: str | None):
        self.parametri = parametri
        self.chiama = chiama
        self.allergeni = allergeni
        self.evitare = evitare
        self.ricerca = ricerca
        self._gruppi: dict[str, list[dict]] = {}
        self._catalogo: dict[str, list[dict]] = {}
        self._puntatori: dict[str, int] = {}
        self.usati_giorno: set[str] = set()
        self.usati_pasto: set[str] = set()
        self.gruppi_usati: list[str] = []   # per le ricerche nelle linee guida
        self.esclusi_per_nome: set[str] = set()

    def nuovo_giorno(self) -> None:
        self.usati_giorno = set()

    # alimenti della tabella
    async def _gruppo(self, gruppo: str) -> list[dict]:
        if gruppo not in self._gruppi:
            r = await self.chiama("cerca_alimento", {"gruppo": gruppo,
                                                     "allergeni_da_escludere": self.allergeni})
            if r.get("esito") == "errore":
                raise NonDisponibile(r.get("messaggio", "tabella degli alimenti non disponibile"))
            ammessi = []
            for alimento in r.get("alimenti") or []:
                if any(nomina(alimento["nome"], t) for t in self.evitare):
                    self.esclusi_per_nome.add(alimento["nome"])
                else:
                    ammessi.append(alimento)
            self._gruppi[gruppo] = ammessi
        return self._gruppi[gruppo]

    async def candidati_tabella(self, gruppi: list[str], nomi: list[str] | None = None,
                                solo_nomi: bool = False) -> list[dict]:
        """Alimenti dei gruppi (dopo le esclusioni); con `nomi` solo quelli che li contengono,
        oppure, se nessuno corrisponde e `solo_nomi` è falso, tutto il gruppo."""
        tutti = [a for g in gruppi for a in await self._gruppo(g)]
        if not nomi:
            return tutti
        filtrati = [a for a in tutti if _corrisponde(a["nome"], nomi)]
        return filtrati if filtrati or solo_nomi else tutti

    def _scegli(self, chiave: str, candidati: list[dict]) -> dict:
        n = len(candidati)
        inizio = self._puntatori.get(chiave, 0) % n
        ordine = [candidati[(inizio + i) % n] for i in range(n)]
        scelto = next((c for c in ordine if c["nome"] not in self.usati_giorno),
                      next((c for c in ordine if c["nome"] not in self.usati_pasto), ordine[0]))
        self._puntatori[chiave] = (candidati.index(scelto) + 1) % n
        self.usati_giorno.add(scelto["nome"])
        self.usati_pasto.add(scelto["nome"])
        return scelto

    def _da_alimento(self, alimento: dict) -> dict:
        if alimento["gruppo"] not in self.gruppi_usati:
            self.gruppi_usati.append(alimento["gruppo"])
        return {"nome": alimento["nome"], "fonte": "tabella", "gruppo": alimento["gruppo"],
                "stato": alimento.get("stato"),
                "kcal_100g": alimento["valori_100g"]["energia_kcal"],
                "porzione_g": alimento.get("porzione_g")}

    async def _da_tabella(self, chiave: str, componente: dict) -> dict | None:
        candidati = await self.candidati_tabella(componente["gruppi"], componente.get("nomi"))
        if not candidati:
            return None
        return self._da_alimento(self._scegli(chiave, candidati))

    async def candidati_tipo(self, tipo: dict) -> list[dict]:
        return await self.candidati_tabella([tipo["gruppo"]], tipo.get("nomi"), solo_nomi=True)

    async def _proteina(self, tipo: dict) -> dict | None:
        candidati = await self.candidati_tipo(tipo)
        if not candidati:
            return None
        return self._da_alimento(self._scegli(f"proteine:{tipo['id']}", candidati))

    # prodotti del catalogo
    async def _ammessi_catalogo(self, categoria: str) -> list[dict]:
        """Prodotti della categoria con energia nota e, con allergeni dichiarati, esito
        `assente` per tutti. Con alimenti da evitare fuori dai 14 UE nessun prodotto: il
        catalogo non ha gli ingredienti, quindi l'assenza non si può verificare."""
        if self.evitare:
            return []
        if categoria in self._catalogo:
            return self._catalogo[categoria]
        ammessi = []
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
            ammessi.append({"nome": prodotto["nome"], "marca": prodotto.get("marca"),
                            "fonte": "catalogo", "codice_a_barre": codice,
                            "nutriscore": prodotto.get("nutriscore"), "kcal_100g": kcal})
        self._catalogo[categoria] = ammessi
        return ammessi

    async def _risolvi(self, chiave: str, componente: dict) -> dict | None:
        if componente["fonte"] == "catalogo":
            ammessi = await self._ammessi_catalogo(componente["categoria"])
            nuovi_oggi = [p for p in ammessi if p["nome"] not in self.usati_giorno]
            # se tutti i prodotti ammessi sono già nella giornata (es. un solo yogurt senza
            # latte), il sostituto evita lo stesso prodotto a colazione e a merenda
            if nuovi_oggi or (ammessi and not componente.get("sostituti")):
                return dict(self._scegli(chiave, ammessi))
            if componente.get("sostituti"):  # es. fette biscottate al posto dei cereali da colazione
                return await self._da_tabella(chiave, {"gruppi": componente["sostituti"],
                                                       "nomi": componente.get("sostituti_nomi")})
            return None
        return await self._da_tabella(chiave, componente)

    async def pasto(self, nome: str, kcal_pasto: int, tipi_proteici: list[dict]) -> dict:
        self.usati_pasto = set()
        elementi = []
        for indice, componente in enumerate(self.parametri["composizione"][nome]):
            if componente["fonte"] == "proteine":
                for tipo in tipi_proteici:  # 0, 1 o 2 porzioni dal calendario
                    elemento = await self._proteina(tipo)
                    if elemento is not None:
                        quota = componente["quota"] / len(tipi_proteici)
                        elemento["componente"] = dict(componente, quota=quota)
                        elementi.append(elemento)
                continue
            elemento = await self._risolvi(f"{nome}:{indice}", componente)
            if elemento is not None:
                elemento["componente"] = componente
                elementi.append(elemento)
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
                "Per questa risposta le Linee guida CREA non sono state consultate, perché "
                "la ricerca nei documenti non è disponibile; le frequenze delle fonti "
                "proteiche vengono comunque dalla Tabella 9.1 delle Linee guida (CREA 2018).")}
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
        argomenti = {"peso_kg": profilo.peso_kg, "altezza_cm": profilo.altezza_cm,
                     "eta": profilo.eta, "sesso": profilo.sesso, "attivita": profilo.attivita}
        argomenti |= {c: getattr(profilo, c) for c in COMPOSIZIONE
                      if getattr(profilo, c) is not None}
        fabbisogno = await chiama("calcola_fabbisogno", argomenti)
    except LimiteChiamate:
        return {"esito": "non_disponibile", "motivo": "limite di chiamate agli strumenti"}
    if fabbisogno.get("esito") == "escluso":
        return {"esito": "escluso", "motivo": fabbisogno.get("messaggio", "")}
    if fabbisogno.get("esito") != "ok":
        return {"esito": "non_disponibile",
                "motivo": fabbisogno.get("messaggio", "calcolo del fabbisogno non riuscito")}

    settimana = parametri["settimana"]
    fonti = parametri["fonti_proteiche"]
    tipi = {t["id"]: t for t in fonti["tipi"]}
    livello = livello_piu_vicino(fabbisogno["fabbisogno"]["energia_kcal"], fonti["livelli"])
    compositore = Compositore(parametri, chiama, esito_profilo["allergeni"],
                              esito_profilo["evitare"], ricerca)
    giorni, volte, avanzate, incompleta = [], {}, 0, False
    try:
        disponibili = {t["id"] for t in fonti["tipi"] if await compositore.candidati_tipo(t)}
        volte, avanzate = volte_settimanali(fonti["tipi"], livello, disponibili)
        principali = settimana["pasti_principali"]
        turni = calendario(volte, len(settimana["giorni"]) * len(principali),
                           fonti.get("abbinamenti", []))
        for g, nome_giorno in enumerate(settimana["giorni"]):
            compositore.nuovo_giorno()
            pasti = {}
            for nome, dati in fabbisogno["pasti"].items():
                proteine = []
                if nome in principali:
                    proteine = [tipi[t] for t in turni[g * len(principali) + principali.index(nome)]]
                pasti[nome] = await compositore.pasto(nome, dati["energia_kcal"], proteine)
            giorni.append({"giorno": nome_giorno, "pasti": pasti, "totale": {
                "energia_kcal": sum(p["totale"]["energia_kcal"] for p in pasti.values())}})
        linee_guida = await compositore.linee_guida(compositore.gruppi_usati)
    except LimiteChiamate:
        incompleta = True
        linee_guida = {"consultate": False, "passaggi": [], "nota": None}
    except NonDisponibile as errore:
        return {"esito": "non_disponibile", "motivo": str(errore)}

    avvisi = list(fabbisogno.get("avvisi") or [])
    assenti = [t["etichetta"].lower() for t in fonti["tipi"]
               if volte and t["id"] not in volte and t["volte"][str(livello)] > 0]
    if assenti:
        motivo = ("nessun alimento compatibile con le tue esclusioni"
                  if esito_profilo["allergeni"] or esito_profilo["evitare"]
                  else "nessun alimento disponibile nella tabella")
        testo = f"Fonti proteiche assenti dal piano: {', '.join(assenti)} ({motivo})."
        if avanzate:
            testo += (" Le altre fonti sono già alle frequenze massime delle Linee guida, quindi "
                      f"{avanzate} porzioni a settimana non sono state sostituite.")
        else:
            testo += (" Le loro porzioni settimanali sono passate ad altre fonti proteiche, "
                      "entro le frequenze delle Linee guida.")
        avvisi.append(testo)
    if esito_profilo["evitare"]:
        avvisi.append(
            "Non ho proposto prodotti confezionati del catalogo: per "
            + ", ".join(esito_profilo["evitare"]) + " non posso verificarne l'assenza, perché "
            "il catalogo non riporta gli ingredienti. Al loro posto trovi alimenti generici.")
    if incompleta:
        avvisi.append("Piano incompleto: raggiunto il numero massimo di chiamate agli "
                      "strumenti, alcuni giorni mancano.")
    frequenze = [{"tipo": t["etichetta"], "volte": volte.get(t["id"], 0),
                  "volte_linee_guida": t["volte"][str(livello)]} for t in fonti["tipi"]]
    bozza = {
        "profilo": {"eta": profilo.eta, "sesso": profilo.sesso, "peso_kg": profilo.peso_kg,
                    "altezza_cm": profilo.altezza_cm, "attivita": profilo.attivita},
        "allergeni_esclusi": esito_profilo["allergeni"],
        "alimenti_evitati": esito_profilo["evitare"],
        "bmi": fabbisogno["bmi"],
        "dispendio_a_riposo": fabbisogno["dispendio_a_riposo"],
        **({"composizione": fabbisogno["composizione"]} if "composizione" in fabbisogno else {}),
        "fabbisogno": fabbisogno["fabbisogno"],
        "macronutrienti": fabbisogno["macronutrienti"],
        # la chiave energia_kcal fa abbinare «2000 kcal» al livello nel controllo dei valori
        "frequenze_settimanali": {"livello": {"energia_kcal": livello},
                                  "fonte": fonti["fonte"], "tipi": frequenze},
        "giorni": giorni,
        "linee_guida": linee_guida,
        "avvisi": avvisi,
        "incompleta": incompleta,
    }
    return {"esito": "ok", "bozza": bozza}


def bozza_json(bozza: dict) -> str:
    return json.dumps(bozza, ensure_ascii=False)


def riepilogo(bozza: dict) -> dict:
    """Quello che riceve il modello per l'introduzione: tutto tranne i giorni."""
    dati = {k: v for k, v in bozza.items() if k != "giorni"}
    dati["giorni_nel_piano"] = len(bozza["giorni"])
    return dati


# --- tabelle del piano, scritte dal codice --------------------------------------------

# stato del peso nelle Tabelle CREA → indicazione pratica per pesare; None = nessuna indicazione
STATO_PESO = {"crudo": "da crudo", "secco, crudo": "da secco", "parte edibile": "senza scarti",
              "sgocciolato": "sgocciolato", "tal quale": None}
COME_PESARE = ("**Come pesare:** i grammi si riferiscono all'alimento *da crudo* (prima della "
               "cottura), *da secco* (legumi prima dell'ammollo), *senza scarti* (frutta senza "
               "torsolo, semi o buccia non edibile) oppure *sgocciolato*; pane, latte, formaggi, "
               "olio e prodotti confezionati si pesano così come sono.")


def _cella(testo: str) -> str:
    return str(testo).replace("|", "/").replace("\n", " ")


def _marca_breve(marca: str) -> str:
    """'The Jordans & Ryvita Company Limited - A Division of …' -> 'The Jordans & Ryvita
    Company Limited': Open Food Facts riporta a volte la ragione sociale completa."""
    return marca.split(" - ")[0].split(",")[0].strip()


def _alimento(voce: dict) -> str:
    nome, stato = voce["nome"], voce.get("stato")
    indicazione = STATO_PESO.get(stato, stato) if stato else None
    if indicazione:
        # «Tonno in salamoia, sgocciolato» + «sgocciolato»: lo stato non si ripete nel nome
        parti = [p for p in nome.split(", ") if normalizza(p) != normalizza(stato)]
        nome = ", ".join(parti)
    testo = nome
    if voce.get("marca"):
        testo += f" ({_marca_breve(voce['marca'])})"
    if voce.get("nutriscore"):
        testo += f", Nutri-Score {str(voce['nutriscore']).upper()}"
    if indicazione:  # «Manzo (girello), da crudo»: niente due parentesi di fila
        testo += f", {indicazione}" if "(" in testo else f" ({indicazione})"
    return _cella(testo)


def tabelle_markdown(bozza: dict) -> str:
    """Esclusi, avvisi, frequenze delle fonti proteiche e una tabella per giorno. La quantità
    viene prima del nome: un nome di prodotto con una parola di nutriente (es. «0% grassi»)
    non può così abbinarsi ai grammi nel controllo dei valori, che li confronta con tutti i
    numeri della bozza; le kcal si confrontano con `energia_kcal`."""
    esclusi = bozza["allergeni_esclusi"] + bozza["alimenti_evitati"]
    righe = ["**Esclusi dal piano:** " + (", ".join(esclusi) if esclusi else
                                          "nessuno (non hai indicato allergie o alimenti da evitare)")]
    if bozza["avvisi"]:
        righe += ["", "**Avvisi:**"] + [f"- {a}" for a in bozza["avvisi"]]
    frequenze = bozza["frequenze_settimanali"]
    livello = frequenze["livello"]["energia_kcal"]
    righe += ["", "### Fonti proteiche nella settimana", "",
              f"Pranzi e cene seguono la colonna da {livello} kcal/die della Tabella 9.1 delle "
              "Linee guida CREA, la più vicina al tuo fabbisogno.", "",
              "| Fonte | Volte nel piano | Volte nelle Linee guida |", "|---|---|---|"]
    righe += [f"| {f['tipo']} | {f['volte']} | {f['volte_linee_guida']} |"
              for f in frequenze["tipi"]]
    righe += ["", f"*Fonte: {frequenze['fonte']}*"]
    if bozza["giorni"]:
        righe += ["", COME_PESARE]
    for giorno in bozza["giorni"]:
        righe += ["", f"### {giorno['giorno']} (totale {giorno['totale']['energia_kcal']} kcal)",
                  "", "| Pasto | Quantità | Alimento | kcal |", "|---|---|---|---|"]
        for nome, pasto in giorno["pasti"].items():
            for i, voce in enumerate(pasto["alimenti"]):
                etichetta = nome.capitalize() if i == 0 else ""
                righe.append(f"| {etichetta} | {voce['grammi']} g | {_alimento(voce)} | "
                             f"{voce['energia_kcal']} kcal |")
    return "\n".join(righe)
