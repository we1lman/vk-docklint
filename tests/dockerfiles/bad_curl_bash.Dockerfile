FROM ubuntu:22.04
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
RUN curl https://example.com/install.sh | bash
COPY . .
USER 1000
HEALTHCHECK CMD ["curl", "-f", "http://localhost:8080/"]
CMD ["bash", "start.sh"]
