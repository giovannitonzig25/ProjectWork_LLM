# Immagine del frontend dell'Applicazione (Streamlit). Contesto di build: app/frontend/
#   docker build -t frontend app/frontend
# BACKEND_URL arriva dal compose (o da -e con docker run). Tema e impostazioni: .streamlit/config.toml

FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# prima le dipendenze: lo strato resta in cache finché requirements.txt non cambia
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
