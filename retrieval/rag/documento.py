"""Dati fissi del documento indicizzato, senza dipendenze (change rag-mcp-server, D1).

Li usano sia l'ingestion (parser e chunking) sia la ricerca e il server MCP: stanno qui perché
la ricerca non debba importare il parser e, con lui, PyMuPDF.
"""

DOCUMENTO_ID = "crea-linee-guida-2018"
DOCUMENTO = "Linee guida per una sana alimentazione (CREA, revisione 2018)"
VERSIONE_DOCUMENTO = "revisione 2018"

# Titoli dall'indice del documento (pagina fisica 10): dati del documento, non configurazione.
TITOLI_DIRETTIVE = {
    1: "Controlla il peso e mantieniti sempre attivo",
    2: "Più frutta e verdura",
    3: "Più cereali integrali e legumi",
    4: "Bevi ogni giorno acqua in abbondanza",
    5: "Grassi: scegli quali e limita la quantità",
    6: "Zuccheri, dolci e bevande zuccherate: meno è meglio",
    7: "Il sale? Meno è meglio",
    8: "Bevande alcoliche: il meno possibile",
    9: "Varia la tua alimentazione: come e perché",
    10: "Consigli speciali per…",
    11: "Attenti alle diete e all’uso degli integratori senza basi scientifiche",
    12: "La sicurezza degli alimenti dipende anche da te",
    13: "Sostenibilità delle diete: tutti possiamo contribuire",
}
