# Immagine dell'agente: servizio HTTP (FastAPI) + server MCP stdio avviati al suo interno
# (prodotti e scheda da agente/, linee_guida da retrieval/, contratto 1).
# Contesto di build = radice del repository, per includere anche retrieval/:
#   docker build -f agente/Dockerfile -t agente .
# Le esclusioni sono in agente/Dockerfile.dockerignore (richiede BuildKit, predefinito in Compose v2).

FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    # LM Studio gira sull'host (su Linux serve extra_hosts: host.docker.internal:host-gateway)
    LLM_BASE_URL=http://host.docker.internal:1234/v1 \
    # catalogo su un volume Docker montato in /dati (decisione D18)
    CATALOGO_DB_PATH=/dati/catalogo.db

WORKDIR /app/agente

# prima le dipendenze: lo strato resta in cache finché i requirements non cambiano.
# Agente e Retrieval in un solo pip install, così le versioni si risolvono insieme.
COPY agente/requirements.txt .
COPY retrieval/requirements.txt /app/retrieval/requirements.txt
RUN pip install -r requirements.txt -r /app/retrieval/requirements.txt

COPY agente/ .
# server MCP linee_guida: config/mcp_server.json lo avvia con cwd ../retrieval = /app/retrieval
COPY retrieval/ /app/retrieval/

VOLUME ["/dati"]
EXPOSE 8000

# acquisizione del catalogo (solo se manca o è incompleto), poi il servizio
CMD ["python", "-m", "api.avvio"]
