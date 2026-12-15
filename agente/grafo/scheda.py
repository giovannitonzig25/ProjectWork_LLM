"""Ramo `scheda` del grafo: procedura fissa per il piano alimentare (D25, D26, D27).

Il modello compare solo in due punti: estrae il profilo dalla cronologia (output
strutturato) e scrive l'introduzione dal riepilogo. Tutto il resto è codice:
- controlla_profilo decide se chiedere i dati mancanti o rinviare al medico;
- componi chiama gli strumenti in ordine fisso (calcola_fabbisogno, cerca_alimento,
  cerca_prodotto, verifica_allergeni, ricerca nelle linee guida) e compone il piano a
  scelta libera: alternative di colazione, opzioni di spuntino e merenda, pasto principale
  per pranzo e cena, settimana tipo delle fonti proteiche (Tabella 9.1 delle Linee guida
  CREA 2018) e consigli;
- markdown_piano scrive il piano dalla bozza, così il modello non ricopia i numeri; lo
  stesso modello del piano alimenta il PDF (grafo/piano_pdf.py).

Le chiavi delle kcal (`energia_kcal`) sono quelle che il controllo dei valori (D23) abbina
ai numeri scritti nella risposta.
"""

import json
import math
from typing import Literal

from pydantic import BaseModel, Field

from mcp_prodotti.allergeni import ALLERGENI_UE, normalizza

RICHIESTA_DATI_PREFISSO = "Per preparare la scheda alimentare mi servono"
DOMANDA_LAVORO = ("Se il tuo lavoro è fisicamente impegnativo (ad esempio lavoro manuale o "
                  "sempre in piedi), dimmelo")
OBIETTIVI = ("mantenere il peso, perdere peso, ricomposizione corporea (perdere grasso e "
             "tonificare) oppure aumentare la massa muscolare")
OBBLIGATORI = {
    "eta": "età (anni)",
    "sesso": "sesso (maschio o femmina)",
    "peso_kg": "peso (kg)",
    "altezza_cm": "altezza (cm)",
    "allenamenti_settimana": ("attività fisica: quante volte a settimana ti alleni (0 se non ti "
                              f"alleni). {DOMANDA_LAVORO}"),
    "obiettivo": f"obiettivo: {OBIETTIVI}",
}
NEGAZIONI = {"", "nessuna", "nessuno", "no", "niente", "none", "null"}


class ProfiloUtente(BaseModel):
    """Dati personali dichiarati dall'utente nella conversazione, per il piano alimentare."""

    eta: int | None = Field(None, description="Età in anni, se l'utente l'ha detta")
    sesso: Literal["m", "f"] | None = Field(None, description="'m' maschio, 'f' femmina")
    peso_kg: float | None = Field(None, description="Peso in kg")
    altezza_cm: float | None = Field(None, description="Altezza in cm (1,78 m = 178)")
    allenamenti_settimana: int | None = Field(
        None, description="Quante volte a settimana l'utente si allena o fa sport, come numero "
                          "esplicito (\"4 volte a settimana\" = 4); 0 se dice di non allenarsi o "
                          "di non fare sport; null se non ha detto un numero")
    lavoro_fisico: bool | None = Field(
        None, description="true se l'utente dice che il suo lavoro è fisicamente impegnativo "
                          "(lavoro manuale, sempre in piedi); null se non ne ha parlato")
    obiettivo: Literal["mantenimento", "perdere_peso", "ricomposizione", "massa"] | None = Field(
        None, description="Obiettivo del piano, l'ultimo dichiarato: mantenimento (mantenere il "
                          "peso), perdere_peso (dimagrire, definizione), ricomposizione (perdere "
                          "grasso e tonificare), massa (aumentare la massa muscolare, prendere "
                          "peso); null se non l'ha detto")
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


# --- controlli sul profilo --------------------------------------------------------------

def testo_richiesta_dati(mancanti: list[str], allergie_dette: bool = False) -> str:
    """Domanda dei dati mancanti. L'invito a indicare allergie e alimenti da evitare si omette
    se l'utente ne ha già parlato (`allergie_dette`)."""
    elenco = "\n".join(f"- {OBBLIGATORI[c]};" for c in mancanti)
    testo = f"{RICHIESTA_DATI_PREFISSO} ancora questi dati:\n{elenco}\n\n"
    if "allenamenti_settimana" not in mancanti:
        testo += f"{DOMANDA_LAVORO}: il calcolo ne terrà conto.\n\n"
    if not allergie_dette:
        testo += ("Se hai allergie, intolleranze o alimenti che non puoi mangiare, indicali "
                  "pure: li escluderò dal piano.\n\n")
    return testo + "Il piano è a scelta libera, con una settimana tipo, pensato per adulti sani."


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
        return {"esito": "chiedi",
                "testo": testo_richiesta_dati(mancanti, allergie_dette=bool(profilo.allergeni))}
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
    if not settimana.get("giorni"):
        return "configurazione della settimana incompleta (giorni)"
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


PASTO_PRINCIPALE = "pranzo e cena"
# stato del peso nelle Tabelle CREA → nota sulla riga; gli altri stati (crudo, senza scarti)
# li copre il consiglio generale sui pesi a crudo e al netto degli scarti
NOTA_PESO = {"secco, crudo": "da secco", "sgocciolato": "sgocciolato"}


def _arrotonda_5(grammi: float) -> int:
    return max(5, int(round(grammi / 5) * 5))


def _massimo(elemento: dict) -> int:
    """Porzione massima: `max_porzioni` volte la porzione standard CREA dell'alimento, se
    indicato e disponibile, altrimenti `max_g` del componente (es. prodotti del catalogo)."""
    componente = elemento["componente"]
    if componente.get("max_porzioni") and elemento.get("porzione_g"):
        # per difetto a multipli di 5 g, come gli altri grammi del piano
        return int(componente["max_porzioni"] * elemento["porzione_g"] // 5 * 5)
    return componente["max_g"]


def _riga(elemento: dict) -> dict:
    """Riga del piano per un solo alimento, con le kcal calcolate dai grammi."""
    riga = {"grammi": elemento["grammi"], "nomi": [elemento["nome"]],
            "energia_kcal": round(elemento["grammi"] * elemento["kcal_100g"] / 100)}
    if nota := NOTA_PESO.get(elemento.get("stato")):
        riga["nota"] = nota
    for campo in ("marca", "nutriscore", "codice_a_barre"):
        if elemento.get(campo) is not None:
            riga[campo] = elemento[campo]
    return riga


def _raggruppa(elementi: list[dict]) -> list[dict]:
    """Alimenti con gli stessi grammi (e la stessa nota) su una sola riga, nell'ordine."""
    righe: dict[tuple, dict] = {}
    for e in elementi:
        nota = NOTA_PESO.get(e.get("stato"))
        chiave = (e["grammi"], nota)
        if chiave not in righe:
            righe[chiave] = {"grammi": e["grammi"], "nomi": []} | ({"nota": nota} if nota else {})
        righe[chiave]["nomi"].append(e["nome"])
    return list(righe.values())


def pasti_per_tipo(tipi: list[dict], volte: dict[str, int]) -> dict[str, int]:
    """Pasti a settimana di ogni tipo proteico. Con più porzioni per pasto (le uova, 2 per
    pasto) è la metà delle porzioni arrotondata per eccesso, entro il massimo settimanale."""
    pasti = {}
    for tipo in tipi:
        if tipo["id"] not in volte:
            continue
        per_pasto = tipo.get("porzioni_per_pasto", 1)
        n = math.ceil(volte[tipo["id"]] / per_pasto)
        if tipo.get("massimo_settimanale"):
            n = min(n, tipo["massimo_settimanale"] // per_pasto)
        pasti[tipo["id"]] = n
    return pasti


class Compositore:
    """Compone il piano chiamando gli strumenti tramite `chiama(nome, argomenti) -> dict`.

    Ogni componente sceglie un alimento a rotazione tra quelli ammessi con gli stessi gruppi
    e nomi: così la frutta cambia tra un'alternativa e l'altra. A parità di dati il piano è
    identico.
    """

    def __init__(self, parametri: dict, chiama, allergeni: list[str], evitare: list[str],
                 ricerca: str | None):
        self.parametri = parametri
        self.piano = parametri["piano"]
        self.chiama = chiama
        self.allergeni = allergeni
        self.evitare = evitare
        self.ricerca = ricerca
        self._gruppi: dict[str, list[dict]] = {}
        self._catalogo: dict[str, list[dict]] = {}
        self._puntatori: dict[str, int] = {}
        self.gruppi_usati: list[str] = []   # per le ricerche nelle linee guida
        self.esclusi_per_nome: set[str] = set()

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

    def _da_alimento(self, alimento: dict) -> dict:
        if alimento["gruppo"] not in self.gruppi_usati:
            self.gruppi_usati.append(alimento["gruppo"])
        return {"nome": alimento["nome"], "fonte": "tabella", "gruppo": alimento["gruppo"],
                "stato": alimento.get("stato"),
                "kcal_100g": alimento["valori_100g"]["energia_kcal"],
                "porzione_g": alimento.get("porzione_g")}

    async def candidati_tipo(self, tipo: dict) -> list[dict]:
        return await self.candidati_tabella([tipo["gruppo"]], tipo.get("nomi"), solo_nomi=True)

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

    async def candidati(self, componente: dict) -> list[dict]:
        """Elementi ammessi per un componente: prodotti del catalogo o alimenti della tabella.
        Un componente con `nomi` non ripiega sul resto del gruppo (niente pasta a colazione)."""
        if componente["fonte"] == "catalogo":
            return [dict(p) for p in await self._ammessi_catalogo(componente["categoria"])]
        alimenti = await self.candidati_tabella(componente["gruppi"], componente.get("nomi"),
                                                solo_nomi=bool(componente.get("nomi")))
        return [self._da_alimento(a) for a in alimenti]

    def _scegli(self, componente: dict, candidati: list[dict]) -> dict:
        chiave = json.dumps([componente.get("categoria"), componente.get("gruppi"),
                             componente.get("nomi")])
        indice = self._puntatori.get(chiave, 0)
        self._puntatori[chiave] = indice + 1
        return dict(candidati[indice % len(candidati)], componente=componente)

    # pasti
    async def _alternativa(self, componenti: list[dict], kcal: int) -> dict | None:
        """Un alimento per componente, grammi ripartiti sulle quote; None se un componente
        non ha alimenti ammessi (es. per un'allergia): l'alternativa si scarta."""
        elementi = []
        for componente in componenti:
            candidati = await self.candidati(componente)
            if not candidati:
                return None
            elementi.append(self._scegli(componente, candidati))
        self._ripartisci(elementi, kcal)
        righe = [_riga(e) for e in elementi]
        return {"righe": righe, "energia_kcal": sum(r["energia_kcal"] for r in righe)}

    def _equivalente(self, energia: int, kcal: int) -> bool:
        return abs(energia - kcal) <= self.piano["tolleranza_alternative"] * kcal

    async def colazione(self, kcal: int) -> dict:
        alternative = []
        for componenti in self.piano["colazione"]["alternative"]:
            alternativa = await self._alternativa(componenti, kcal)
            if alternativa and self._equivalente(alternativa["energia_kcal"], kcal):
                alternative.append(alternativa)
        return {"tipo": "alternative", "nome": "colazione", "titolo": "Colazione",
                "energia_kcal": kcal, "alternative": alternative}

    async def a_scelta(self, nome: str, kcal: int) -> dict:
        """Un alimento per opzione. Se il primo supera la porzione massima (es. 400 g di
        arance), si prova il successivo dello stesso gruppo prima di scartare l'opzione:
        le ricerche sono già in memoria, quindi non ci sono chiamate in più."""
        opzioni = []
        for opzione in self.piano[nome]["opzioni"]:
            componente = dict(opzione, quota=1)
            for _ in range(len(await self.candidati(componente))):
                alternativa = await self._alternativa([componente], kcal)
                if alternativa and self._equivalente(alternativa["energia_kcal"], kcal):
                    opzioni.append(alternativa["righe"][0])
                    break
        return {"tipo": "a_scelta", "nome": nome, "titolo": nome.capitalize(),
                "energia_kcal": kcal, "opzioni": opzioni}

    async def principale(self, kcal: int, pasti_tipo: dict[str, int],
                         pasti_settimana: int) -> dict:
        """Pasto unico per pranzo e cena: verdure libere, un carboidrato a scelta con grammi
        di pari kcal, le fonti proteiche con le volte della settimana tipo, il condimento.
        Carboidrati = quota − media settimanale delle proteine − condimento − verdura."""
        conf = self.piano["principale"]
        proteine, kcal_settimana = [], 0.0
        for tipo in self.parametri["fonti_proteiche"]["tipi"]:
            volte = pasti_tipo.get(tipo["id"], 0)
            elementi = [self._da_alimento(a) for a in await self.candidati_tipo(tipo)]
            if not volte or not elementi:
                continue
            per_pasto = tipo.get("porzioni_per_pasto", 1)
            for e in elementi:
                e["grammi"] = e["porzione_g"] * per_pasto
            kcal_settimana += volte * sum(e["grammi"] * e["kcal_100g"] / 100
                                          for e in elementi) / len(elementi)
            righe = _raggruppa(elementi)
            if per_pasto > 1:
                for riga in righe:
                    riga["pezzi"] = f"{per_pasto} {tipo['etichetta'].lower()}"
            proteine.append({"tipo": tipo["id"], "etichetta": tipo["etichetta"], "volte": volte,
                             "porzioni_per_pasto": per_pasto, "righe": righe})
        kcal_proteine = round(kcal_settimana / pasti_settimana)

        condimento, kcal_condimento = [], 0
        if oli := await self.candidati(conf["condimento"]):
            olio = oli[0]
            olio["grammi"] = _arrotonda_5(kcal * conf["condimento"]["quota"]
                                          / (olio["kcal_100g"] / 100))
            condimento = [_riga(olio)]
            kcal_condimento = condimento[0]["energia_kcal"]
        verdure = await self.candidati(conf["verdura"])
        kcal_verdura = round(sum(v["porzione_g"] * v["kcal_100g"] / 100 for v in verdure)
                             / len(verdure)) if verdure else 0

        kcal_carboidrati = kcal - kcal_proteine - kcal_condimento - kcal_verdura
        carboidrati = []
        for e in await self.candidati(conf["carboidrati"]):
            e["componente"] = conf["carboidrati"]
            e["grammi"] = _arrotonda_5(max(kcal_carboidrati, 0) / (e["kcal_100g"] / 100))
            if e["grammi"] <= _massimo(e):
                carboidrati.append(e)
        return {"tipo": "principale", "nome": PASTO_PRINCIPALE, "titolo": "Pranzo e cena",
                "energia_kcal": kcal, "verdure": [v["nome"] for v in verdure],
                "carboidrati": _raggruppa(carboidrati), "proteine": proteine,
                "condimento": condimento,
                "quota_carboidrati": {"energia_kcal": kcal_carboidrati},
                "componenti_kcal": {"fonti_proteiche": kcal_proteine,
                                    "condimento": kcal_condimento, "verdura": kcal_verdura}}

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


def settimana_tipo(turni: list[list[str]], giorni: list[str], principali: list[str],
                   tipi: list[dict], livello: int, fonte: str) -> dict:
    """Fonti proteiche di pranzo e cena di ogni giorno, dal calendario."""
    etichette = {t["id"]: t["etichetta"] for t in tipi}
    voci = []
    for g, giorno in enumerate(giorni):
        voce = {"giorno": giorno}
        for i, pasto in enumerate(principali):
            voce[pasto] = [etichette[t] for t in turni[g * len(principali) + i]]
        voci.append(voce)
    note = []
    if vuoti := sum(1 for turno in turni if not turno):
        pasti = "un pasto" if vuoti == 1 else f"{vuoti} pasti"
        note.append(f"In {pasti} della settimana il piatto è di cereali e verdure: con questo "
                    "fabbisogno (e le eventuali esclusioni) le porzioni settimanali della "
                    "Tabella 9.1 non coprono tutti i pranzi e le cene.")
    if any(len(turno) > 1 for turno in turni):
        note.append("Nei pasti con due fonti proteiche le porzioni restano intere, come "
                    "prevede la Tabella 9.1 per questo fabbisogno.")
    # la chiave energia_kcal fa abbinare «2000 kcal» al livello nel controllo dei valori
    return {"livello": {"energia_kcal": livello}, "fonte": fonte, "giorni": voci, "note": note}


def _avvisi_del_piano(pasti: list[dict], minimo: int, escluso: bool) -> list[str]:
    avvisi = []
    for pasto in pasti:
        if pasto["tipo"] == "alternative" and len(pasto["alternative"]) < minimo:
            avvisi.append(f"Per la colazione ho trovato solo {len(pasto['alternative'])} "
                          "alternative adatte al tuo fabbisogno"
                          + (" e alle tue esclusioni." if escluso else "."))
        if pasto["tipo"] == "a_scelta" and not pasto["opzioni"]:
            avvisi.append(f"Per {pasto['nome']} non ho trovato opzioni adatte"
                          + (" alle tue esclusioni." if escluso else " al tuo fabbisogno."))
        if pasto["tipo"] == "principale" and not pasto["carboidrati"]:
            avvisi.append("Per pranzo e cena non ho trovato carboidrati entro le porzioni "
                          "massime: chiedi a un dietista come distribuire il tuo fabbisogno.")
    return avvisi


async def componi(profilo: ProfiloUtente, esito_profilo: dict, parametri: dict, chiama,
                  ricerca: str | None) -> dict:
    """Esegue la procedura fissa. Esiti: escluso (rinvio), non_disponibile, ok con la bozza."""
    try:
        argomenti = {"peso_kg": profilo.peso_kg, "altezza_cm": profilo.altezza_cm,
                     "eta": profilo.eta, "sesso": profilo.sesso,
                     "allenamenti_settimana": profilo.allenamenti_settimana,
                     "obiettivo": profilo.obiettivo}
        if profilo.lavoro_fisico is not None:
            argomenti["lavoro_fisico"] = profilo.lavoro_fisico
        fabbisogno = await chiama("calcola_fabbisogno", argomenti)
    except LimiteChiamate:
        return {"esito": "non_disponibile", "motivo": "limite di chiamate agli strumenti"}
    if fabbisogno.get("esito") == "escluso":
        return {"esito": "escluso", "motivo": fabbisogno.get("messaggio", "")}
    if fabbisogno.get("esito") != "ok":
        return {"esito": "non_disponibile",
                "motivo": fabbisogno.get("messaggio", "calcolo del fabbisogno non riuscito")}

    conf = parametri["piano"]
    fonti = parametri["fonti_proteiche"]
    principali = conf["principale"]["pasti"]
    giorni = parametri["settimana"]["giorni"]
    kcal = {n: d["energia_kcal"] for n, d in fabbisogno["pasti"].items()}
    livello = livello_piu_vicino(fabbisogno["fabbisogno"]["energia_kcal"], fonti["livelli"])
    compositore = Compositore(parametri, chiama, esito_profilo["allergeni"],
                              esito_profilo["evitare"], ricerca)
    pasti, volte, avanzate, incompleta, settimana = [], {}, 0, False, None
    try:
        disponibili = {t["id"] for t in fonti["tipi"] if await compositore.candidati_tipo(t)}
        volte, avanzate = volte_settimanali(fonti["tipi"], livello, disponibili)
        pasti_tipo = pasti_per_tipo(fonti["tipi"], volte)
        pasti_settimana = len(giorni) * len(principali)
        turni = calendario(pasti_tipo, pasti_settimana, fonti.get("abbinamenti", []))
        settimana = settimana_tipo(turni, giorni, principali, fonti["tipi"], livello,
                                   fonti["fonte"])
        pasti.append(await compositore.colazione(kcal["colazione"]))
        pasti.append(await compositore.a_scelta("spuntino", kcal["spuntino"]))
        pasti.append(await compositore.principale(
            round(sum(kcal[p] for p in principali) / len(principali)), pasti_tipo,
            pasti_settimana))
        pasti.append(await compositore.a_scelta("merenda", kcal["merenda"]))
        linee_guida = await compositore.linee_guida(compositore.gruppi_usati)
    except LimiteChiamate:
        incompleta = True
        linee_guida = {"consultate": False, "passaggi": [], "nota": None}
    except NonDisponibile as errore:
        return {"esito": "non_disponibile", "motivo": str(errore)}

    avvisi = list(fabbisogno.get("avvisi") or [])
    escluso = bool(esito_profilo["allergeni"] or esito_profilo["evitare"])
    assenti = [t["etichetta"].lower() for t in fonti["tipi"]
               if volte and t["id"] not in volte and t["volte"][str(livello)] > 0]
    if assenti:
        motivo = ("nessun alimento compatibile con le tue esclusioni" if escluso
                  else "nessun alimento disponibile nella tabella")
        testo = f"Fonti proteiche assenti dal piano: {', '.join(assenti)} ({motivo})."
        if avanzate:
            testo += (" Le altre fonti sono già alle frequenze massime delle Linee guida, quindi "
                      f"{avanzate} porzioni a settimana non sono state sostituite.")
        else:
            testo += (" Le loro porzioni settimanali sono passate ad altre fonti proteiche, "
                      "entro le frequenze delle Linee guida.")
        avvisi.append(testo)
    avvisi += _avvisi_del_piano(pasti, conf["minimo_alternative_colazione"], escluso)
    if esito_profilo["evitare"]:
        avvisi.append(
            "Non ho proposto prodotti confezionati del catalogo: per "
            + ", ".join(esito_profilo["evitare"]) + " non posso verificarne l'assenza, perché "
            "il catalogo non riporta gli ingredienti. Al loro posto trovi alimenti generici.")
    if incompleta:
        avvisi.append("Piano incompleto: raggiunto il numero massimo di chiamate agli "
                      "strumenti, alcune parti del piano mancano.")
    frequenze = [{"tipo": t["etichetta"], "volte": volte.get(t["id"], 0),
                  "volte_linee_guida": t["volte"][str(livello)]} for t in fonti["tipi"]]
    bozza = {
        "profilo": {"eta": profilo.eta, "sesso": profilo.sesso, "peso_kg": profilo.peso_kg,
                    "altezza_cm": profilo.altezza_cm,
                    "allenamenti_settimana": profilo.allenamenti_settimana,
                    "lavoro_fisico": bool(profilo.lavoro_fisico)},
        "allergeni_esclusi": esito_profilo["allergeni"],
        "alimenti_evitati": esito_profilo["evitare"],
        "bmi": fabbisogno["bmi"],
        "calcolo": fabbisogno["calcolo"],
        "livello_attivita": fabbisogno["livello_attivita"],
        "obiettivo": fabbisogno["obiettivo"],
        "fonte_fabbisogno": fabbisogno["fonte"],
        "fabbisogno": fabbisogno["fabbisogno"],
        "macronutrienti": fabbisogno["macronutrienti"],
        "frequenze_settimanali": {"livello": {"energia_kcal": livello},
                                  "fonte": fonti["fonte"], "tipi": frequenze},
        "piano": {"pasti": pasti, "settimana_tipo": settimana,
                  "consigli": [dict(c) for c in conf["consigli"]]},
        "linee_guida": linee_guida,
        "avvisi": avvisi,
        "incompleta": incompleta,
    }
    return {"esito": "ok", "bozza": bozza}


def bozza_json(bozza: dict) -> str:
    return json.dumps(bozza, ensure_ascii=False)


def riepilogo(bozza: dict) -> dict:
    """Quello che riceve il modello per l'introduzione: tutto tranne gli alimenti del piano."""
    dati = {k: v for k, v in bozza.items() if k != "piano"}
    dati["pasti_del_piano"] = [{"pasto": p["nome"], "energia_kcal": p["energia_kcal"]}
                               for p in bozza["piano"]["pasti"]]
    return dati


# --- piano in Markdown, scritto dal codice ----------------------------------------------

TITOLO_PIANO = "## Il tuo piano alimentare a scelta libera"


def introduzione_pulita(testo: str) -> str:
    """Introduzione del modello senza righe di titolo: il titolo lo scrive il codice."""
    righe = [r for r in testo.strip().splitlines() if not r.lstrip().startswith("#")]
    return "\n".join(righe).strip()


def _marca_breve(marca: str) -> str:
    """'The Jordans & Ryvita Company Limited - A Division of …' -> 'The Jordans & Ryvita
    Company Limited': Open Food Facts riporta a volte la ragione sociale completa."""
    return marca.split(" - ")[0].split(",")[0].strip()


def nome_breve(nome: str, nota: str | None = None, prodotto: bool = False) -> str:
    """'Orata d'allevamento, filetti' -> 'orata d'allevamento (filetti)'; lo stato già
    indicato dalla nota non si ripete; i nomi dei prodotti restano come sono."""
    if prodotto:
        return nome
    parti = [p for p in nome.split(", ") if not nota or normalizza(p) != normalizza(nota)]
    testo = parti[0] + "".join(f" ({p})" for p in parti[1:])
    return testo[:1].lower() + testo[1:]


def _elenco(nomi: list[str]) -> str:
    return nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + " o " + nomi[-1]


def testo_riga(riga: dict) -> str:
    """«120 g pasta di semola o riso brillato»: la quantità viene prima dei nomi, così il
    controllo dei valori (D23) non la abbina a un nutriente citato nella stessa riga."""
    nota = riga.get("nota")
    prodotto = riga.get("codice_a_barre") is not None
    elenco = _elenco([nome_breve(n, nota, prodotto) for n in riga["nomi"]])
    testo = f"{riga['grammi']} g {elenco}"
    if riga.get("marca"):
        testo += f" ({_marca_breve(riga['marca'])})"
    if riga.get("nutriscore"):
        testo += f", Nutri-Score {str(riga['nutriscore']).upper()}"
    if riga.get("pezzi"):
        testo += f" ({riga['pezzi']})"
    if nota and _radice(nota.split()[-1]) not in normalizza(elenco):
        testo += f" ({nota})"
    return testo


def testo_consiglio(consiglio: dict) -> str:
    testo = consiglio["testo"]
    if consiglio.get("fonte"):
        testo = f"{testo.rstrip('.')} ({consiglio['fonte']})."
    return testo


def testo_fabbisogno(bozza: dict) -> str:
    return (f"{bozza['fabbisogno']['energia_kcal']} kcal al giorno · obiettivo: "
            f"{bozza['obiettivo']['nome']} · attività: {bozza['livello_attivita']['nome']}")


def testo_esclusi(bozza: dict) -> str:
    esclusi = bozza["allergeni_esclusi"] + bozza["alimenti_evitati"]
    return ", ".join(esclusi) if esclusi else \
        "nessuno (non hai indicato allergie o alimenti da evitare)"


def titolo_pasto(pasto: dict) -> str:
    testo = f"{pasto['titolo']} · circa {pasto['energia_kcal']} kcal"
    return testo + " ciascuno" if pasto["tipo"] == "principale" else testo


def etichetta_turno(etichette: list[str]) -> str:
    return " e ".join(etichette) if etichette else "Cereali e verdure"


def testo_volte(volte: int) -> str:
    return f"{volte} {'volta' if volte == 1 else 'volte'} a settimana"


def _markdown_pasto(pasto: dict) -> list[str]:
    righe = ["", f"### {titolo_pasto(pasto)}"]
    if pasto["tipo"] == "alternative":
        if not pasto["alternative"]:
            return righe + ["Nessuna alternativa compatibile: vedi gli avvisi."]
        righe.append("Scegli una delle alternative.")
        for n, alternativa in enumerate(pasto["alternative"], 1):
            righe += ["", f"**Alternativa n. {n}**"]
            righe += [f"- {testo_riga(r)}" for r in alternativa["righe"]]
    elif pasto["tipo"] == "a_scelta":
        if not pasto["opzioni"]:
            return righe + ["Nessuna opzione compatibile: vedi gli avvisi."]
        righe += ["A scelta tra:"] + [f"- {testo_riga(r)}" for r in pasto["opzioni"]]
    else:
        verdure = _elenco([nome_breve(v) for v in pasto["verdure"]]) if pasto["verdure"] else ""
        righe.append("Verdure crude o cotte: libere"
                     + (f" (ad esempio {verdure})." if verdure else "."))
        if pasto["carboidrati"]:
            righe += ["", "**Carboidrati**, uno a scelta tra:"]
            righe += [f"- {testo_riga(r)}" for r in pasto["carboidrati"]]
        if pasto["proteine"]:
            righe += ["", "**Proteine**, una a scelta secondo la settimana tipo:"]
            for proteina in pasto["proteine"]:
                righe.append(f"- *{proteina['etichetta']}*, {testo_volte(proteina['volte'])}:")
                righe += [f"  - {testo_riga(r)}" for r in proteina["righe"]]
        if pasto["condimento"]:
            righe += ["", "**Condimento**"] + [f"- {testo_riga(r)}" for r in pasto["condimento"]]
    return righe


def markdown_piano(bozza: dict) -> str:
    """Esclusi, fabbisogno, avvisi, consigli, pasti e settimana tipo, dalla bozza. Ogni
    quantità sta all'inizio di una voce di elenco, una per riga (spec «Una quantità per riga»)."""
    righe = [f"**Esclusi dal piano:** {testo_esclusi(bozza)}", "",
             f"**Fabbisogno:** {testo_fabbisogno(bozza)}"]
    if bozza["avvisi"]:
        righe += ["", "**Avvisi:**"] + [f"- {a}" for a in bozza["avvisi"]]
    piano = bozza["piano"]
    righe += ["", "### Consigli generali"]
    righe += [f"- {testo_consiglio(c)}" for c in piano["consigli"]]
    for pasto in piano["pasti"]:
        righe += _markdown_pasto(pasto)
    settimana = piano["settimana_tipo"]
    if settimana:
        righe += ["", "### Settimana tipo",
                  f"Pranzi e cene seguono la colonna da {settimana['livello']['energia_kcal']} "
                  "kcal/die della Tabella 9.1 delle Linee guida CREA, la più vicina al tuo "
                  "fabbisogno.", "", "| Giorno | Pranzo | Cena |", "|---|---|---|"]
        righe += [f"| {g['giorno']} | {etichetta_turno(g['pranzo'])} | "
                  f"{etichetta_turno(g['cena'])} |" for g in settimana["giorni"]]
        righe += ["", f"*Fonte: {settimana['fonte']}*"]
        righe += [f"- {nota}" for nota in settimana["note"]]
    return "\n".join(righe)
