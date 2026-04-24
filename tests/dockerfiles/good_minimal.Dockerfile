FROM python:3.11-slim
WORKDIR /app
COPY --chown=1000:1000 requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends gcc \
    && pip install --no-cache-dir -r requirements.txt \
    && apt-get purge -y gcc \
    && rm -rf /var/lib/apt/lists/*
COPY --chown=1000:1000 . .
USER 1000
HEALTHCHECK --interval=30s --timeout=5s CMD ["python", "-c", "import requests; requests.get('http://localhost:8000/health')"]
CMD ["python", "app.py"]
