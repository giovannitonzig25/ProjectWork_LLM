"""PDF del piano alimentare a scelta libera (change piano-scelta-libera-pdf, decisione 8).

Parte dallo stesso modello del Markdown (`bozza["piano"]`) e usa le stesse funzioni di testo
di grafo/scheda.py, così chat e PDF non possono dire cose diverse. L'impaginazione segue
quella di un piano reale di una dietista, senza marchio né nomi: copertina con triangoli
verdi, data in alto a destra, consigli con i punti chiave evidenziati in giallo, titoli dei
pasti in maiuscolo, «Alternativa n. X» sottolineata, «a scelta tra» in elenco, settimana
tipo in tabella, avvertenza in fondo.

fpdf2 con i font di base (Helvetica e Times, Latin-1): niente file di font da includere;
i caratteri tipografici fuori dal Latin-1 si sostituiscono (`latino`).
"""

import re
from datetime import date, datetime, time

from fpdf import FPDF
from fpdf.fonts import FontFace

from grafo import scheda
from grafo.prompt import AVVERTENZA_SCHEDA

NOME_ASSISTENTE = "Assistente spesa e alimentazione"
NOME_FILE = "piano-alimentare.pdf"

VERDE_SCURO = (84, 130, 53)
VERDE = (122, 170, 64)
VERDE_CHIARO = (199, 222, 160)
LIME = (150, 196, 50)
GRIGIO = (110, 110, 110)
GIALLO = (255, 240, 0)

# caratteri fuori dal Latin-1 che il modello o la tabella possono usare
SOSTITUZIONI = str.maketrans({
    "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...",
    "⚠": "(!)", "≈": "circa", "·": "-", "•": "-", "€": "EUR", " ": " ",
})


def latino(testo: str) -> str:
    """Testo scrivibile con i font di base: sostituzioni, poi «?» per il resto."""
    testo = str(testo).replace("⚠️", "⚠").translate(SOSTITUZIONI)
    return testo.encode("latin-1", "replace").decode("latin-1")


def testo_semplice(markdown: str) -> str:
    """Testo del modello senza sintassi Markdown: niente titoli, citazioni a blocco,
    grassetti, corsivi."""
    righe = [re.sub(r"^\s*>\s?", "", r) for r in markdown.strip().splitlines()
             if not r.lstrip().startswith("#") and r.strip() != "---"]
    testo = "\n".join(righe).strip()
    testo = re.sub(r"\*\*(.+?)\*\*", r"\1", testo)
    testo = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", testo)
    return testo.replace("`", "")


class _Documento(FPDF):
    """Pagine A4 con data in alto a destra e piè di pagina, tranne la copertina."""

    def __init__(self, data: date):
        super().__init__(format="A4")
        self.data_testo = data.strftime("%d/%m/%Y")
        self.set_margins(20, 18, 20)
        self.set_auto_page_break(True, margin=22)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Times", size=9)
        self.set_text_color(*GRIGIO)
        self.cell(0, 6, self.data_testo, align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(6)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-15)
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*VERDE)
        self.cell(0, 5, latino(f"{NOME_ASSISTENTE} · pagina {self.page_no()}"), align="C")

    # blocchi di testo
    def testo(self, testo: str, dimensione: float = 11, stile: str = "", colore=(0, 0, 0),
              rientro: float = 0, altezza: float = 5.6):
        self.set_font("Times", stile, dimensione)
        self.set_text_color(*colore)
        self.set_x(self.l_margin + rientro)
        self.multi_cell(self.epw - rientro, altezza, latino(testo), align="L",
                        new_x="LMARGIN", new_y="NEXT")

    def voce(self, testo: str, evidenza: bool = False, rientro: float = 0):
        """Voce di elenco con un pallino; con `evidenza` lo sfondo è giallo. Se la prima riga
        non entra nella pagina si va a quella dopo prima del pallino, che resterebbe da solo."""
        if self.will_page_break(5.6):
            self.add_page()
        x = self.l_margin + rientro
        self.set_font("Times", "", 11)
        self.set_text_color(0, 0, 0)
        self.set_fill_color(0, 0, 0)
        self.circle(x + 2.2, self.get_y() + 2.9, 0.75, style="F")
        larghezza = self.epw - rientro - 6
        testo = latino(testo)
        if evidenza:
            larghezza = min(larghezza, self.get_string_width(testo) + 2)
            self.set_fill_color(*GIALLO)
        self.set_x(x + 6)
        self.multi_cell(larghezza, 5.6, testo, align="L", fill=evidenza,
                        new_x="LMARGIN", new_y="NEXT")
        self.ln(0.6)

    def titolo(self, testo: str, dettaglio: str = ""):
        """Titolo di sezione in maiuscolo verde; si va a pagina nuova se resta poco spazio."""
        if self.get_y() > self.h - 65:
            self.add_page()
        self.ln(4)
        self.set_font("Times", "B", 12)
        self.set_text_color(*VERDE_SCURO)
        self.write(7, latino(testo.upper()))
        if dettaglio:
            self.set_font("Times", "", 10)
            self.set_text_color(*GRIGIO)
            self.write(7, latino(f"   {dettaglio}"))
        self.ln(9)

    def sottolineato(self, testo: str):
        self.ln(1.5)
        self.set_font("Times", "U", 11)
        self.set_text_color(0, 0, 0)
        self.cell(0, 6.5, latino(testo), new_x="LMARGIN", new_y="NEXT")


def _copertina(pdf: _Documento, bozza: dict):
    pdf.add_page()
    # forme geometriche sul lato destro (la pagina è 210 x 297 mm)
    forme = [(VERDE_SCURO, [(146, 0), (210, 0), (210, 205)]),
             (LIME, [(181, 0), (210, 0), (210, 118)]),
             (VERDE_CHIARO, [(150, 297), (210, 140), (210, 297)]),
             (VERDE, [(136, 297), (196, 185), (210, 297)]),
             (LIME, [(178, 297), (210, 215), (210, 297)])]
    for colore, punti in forme:
        pdf.set_fill_color(*colore)
        pdf.polygon(punti, style="F")
    pdf.set_draw_color(170, 170, 170)
    pdf.set_line_width(0.4)
    pdf.line(150, 0, 176, 297)
    pdf.line(104, 297, 210, 178)

    pdf.set_y(118)
    pdf.set_font("Helvetica", "B", 30)
    pdf.set_text_color(*VERDE)
    pdf.cell(120, 13, "PIANO ALIMENTARE", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 22)
    pdf.set_text_color(*VERDE_SCURO)
    pdf.cell(120, 11, "A SCELTA LIBERA", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*VERDE)
    pdf.set_line_width(0.8)
    pdf.line(pdf.l_margin, pdf.get_y() + 3, pdf.l_margin + 105, pdf.get_y() + 3)
    pdf.ln(9)
    pdf.set_font("Times", "", 12)
    pdf.set_text_color(60, 60, 60)
    pdf.cell(120, 6, latino(f"Preparato da: {NOME_ASSISTENTE}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(120, 6, pdf.data_testo, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Times", "", 11)
    pdf.multi_cell(115, 5.6, latino(f"Fabbisogno: {scheda.testo_fabbisogno(bozza)}"),
                   align="L", new_x="LMARGIN", new_y="NEXT")


def _profilo(pdf: _Documento, bozza: dict, introduzione: str):
    pdf.add_page()
    if introduzione := testo_semplice(introduzione):
        for paragrafo in [p for p in introduzione.split("\n\n") if p.strip()]:
            pdf.testo(paragrafo.replace("\n", " "))
            pdf.ln(2)
    # riquadro con fabbisogno, esclusi e avvisi
    inizio = pdf.get_y() + 2
    pdf.set_y(inizio + 3)
    pdf.testo(f"Fabbisogno: {scheda.testo_fabbisogno(bozza)}", stile="B", rientro=4)
    pdf.testo(f"Esclusi dal piano: {scheda.testo_esclusi(bozza)}", rientro=4)
    for avviso in bozza["avvisi"]:
        pdf.testo(f"(!) {avviso}", dimensione=10, colore=(120, 70, 0), rientro=4)
    fine = pdf.get_y() + 3
    pdf.set_draw_color(*VERDE)
    pdf.set_line_width(0.5)
    pdf.rect(pdf.l_margin, inizio, pdf.epw, fine - inizio)
    pdf.set_y(fine + 6)

    pdf.testo("Consigli generali per il piano alimentare:")
    pdf.ln(3)
    for consiglio in bozza["piano"]["consigli"]:
        pdf.voce(scheda.testo_consiglio(consiglio), evidenza=bool(consiglio.get("evidenza")))


def _pasto(pdf: _Documento, pasto: dict):
    if pasto["tipo"] == "alternative":
        pdf.titolo(pasto["titolo"], f"circa {pasto['energia_kcal']} kcal")
        if not pasto["alternative"]:
            pdf.testo("Nessuna alternativa compatibile: vedi gli avvisi.")
        for n, alternativa in enumerate(pasto["alternative"], 1):
            pdf.sottolineato(f"Alternativa n. {n}")
            for i, riga in enumerate(alternativa["righe"]):
                pdf.testo(("" if i == 0 else "+ ") + scheda.testo_riga(riga))
            pdf.ln(2)
    elif pasto["tipo"] == "a_scelta":
        pdf.titolo(f"{pasto['titolo']} a scelta tra:", f"circa {pasto['energia_kcal']} kcal")
        if not pasto["opzioni"]:
            pdf.testo("Nessuna opzione compatibile: vedi gli avvisi.")
        for riga in pasto["opzioni"]:
            pdf.voce(scheda.testo_riga(riga))
    else:
        pdf.titolo(pasto["titolo"], f"circa {pasto['energia_kcal']} kcal ciascuno, "
                                    "interscambiabili")
        verdure = ", ".join(scheda.nome_breve(v) for v in pasto["verdure"])
        pdf.testo("Verdure crude o cotte: libere" + (f" (ad esempio {verdure})" if verdure else ""))
        if pasto["carboidrati"]:
            pdf.ln(2)
            pdf.testo("+ Carboidrati a scelta tra:")
            for riga in pasto["carboidrati"]:
                pdf.voce(scheda.testo_riga(riga), rientro=4)
        if pasto["proteine"]:
            pdf.ln(2)
            pdf.testo("+ Proteine a scelta tra:")
            for proteina in pasto["proteine"]:
                righe = " oppure ".join(scheda.testo_riga(r) for r in proteina["righe"])
                pdf.voce(f"{proteina['etichetta']}, {scheda.testo_volte(proteina['volte'])}: "
                         f"{righe}", rientro=4)
        for riga in pasto["condimento"]:
            pdf.ln(2)
            pdf.testo(f"+ {scheda.testo_riga(riga)}")


def _settimana(pdf: _Documento, settimana: dict):
    if pdf.get_y() > pdf.h - 110:
        pdf.add_page()
    pdf.titolo("Settimana tipo", f"colonna da {settimana['livello']['energia_kcal']} kcal/die "
                                 "della Tabella 9.1")
    pdf.set_font("Times", "", 11)
    pdf.set_text_color(0, 0, 0)
    pdf.set_draw_color(*VERDE)
    pdf.set_line_width(0.3)
    intestazione = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=VERDE_SCURO)
    with pdf.table(col_widths=(40, 65, 65), text_align="LEFT", line_height=7,
                   headings_style=intestazione) as tabella:
        tabella.row(["Giorno", "Pranzo", "Cena"])
        for giorno in settimana["giorni"]:
            tabella.row([latino(giorno["giorno"]), latino(scheda.etichetta_turno(giorno["pranzo"])),
                         latino(scheda.etichetta_turno(giorno["cena"]))])
    pdf.ln(3)
    pdf.testo(f"Fonte: {settimana['fonte']}", dimensione=9, stile="I", colore=GRIGIO)
    for nota in settimana["note"]:
        pdf.testo(nota, dimensione=10, colore=GRIGIO)


def crea_pdf(bozza: dict, introduzione: str, data: date, note: str = "",
             comprimi: bool = True) -> bytes:
    """PDF del piano dalla bozza e dall'introduzione del modello. `note` sono le note dei
    controlli finali (citazioni, valori) aggiunte anche in chat. A parità di argomenti i
    byte sono identici (data di creazione fissata); `comprimi=False` serve ai test."""
    pdf = _Documento(data)
    pdf.set_compression(comprimi)
    pdf.set_creation_date(datetime.combine(data, time()).astimezone())
    pdf.set_title("Piano alimentare a scelta libera")
    pdf.set_author(NOME_ASSISTENTE)
    pdf.set_creator(NOME_ASSISTENTE)
    _copertina(pdf, bozza)
    _profilo(pdf, bozza, introduzione)
    for pasto in bozza["piano"]["pasti"]:
        _pasto(pdf, pasto)
    if bozza["piano"]["settimana_tipo"]:
        _settimana(pdf, bozza["piano"]["settimana_tipo"])
    pdf.ln(6)
    if note.strip():
        pdf.testo(testo_semplice(note), dimensione=10, colore=(120, 70, 0))
        pdf.ln(2)
    pdf.testo(testo_semplice(AVVERTENZA_SCHEDA), dimensione=9, stile="I", colore=GRIGIO)
    return bytes(pdf.output())
