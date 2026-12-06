# Immagine del backend dell'Applicazione (FastAPI). Contesto di build: app/backend/
#   docker build -t backend app/backend
# DATABASE_URL e AGENTE_URL arrivano dal compose (o da -e con docker run).

FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# prima le dipendenze: lo strato resta in cache finché requirements.txt non cambia
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8000

# crea_app è una factory: legge la configurazione e crea le tabelle all'avvio
CMD ["uvicorn", "api:crea_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
