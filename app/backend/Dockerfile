FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    UPLOADS_DIR=/app/uploads

WORKDIR /app

# Install dependencies first (better layer caching)
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# App source
COPY . .

RUN mkdir -p /app/uploads /app/logs

EXPOSE 8000

# Migrations run to completion before the app accepts traffic.
CMD ["sh", "-c", "python scripts/db_upgrade.py && exec uvicorn main:app --host 0.0.0.0 --port 8000"]
