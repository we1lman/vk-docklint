FROM ubuntu
RUN apt-get update && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY . .
USER 1000
CMD ["python3", "app.py"]
