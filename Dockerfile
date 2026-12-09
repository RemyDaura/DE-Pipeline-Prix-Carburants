FROM python:3.12-slim

WORKDIR /app

COPY requirements-ingestion.txt .
RUN pip install --no-cache-dir -r requirements-ingestion.txt

COPY ingestion/ ingestion/

# Extraction puis chargement dans BigQuery : c'est ce que lance le job Cloud Run.
# Les identifiants Google viennent du compte de service du job, pas d'un fichier de clé.
CMD ["sh", "-c", "python -m ingestion.extraire && python -m ingestion.charger"]
