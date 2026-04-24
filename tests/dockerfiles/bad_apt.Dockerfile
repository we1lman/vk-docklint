FROM ubuntu:22.04
WORKDIR /app
RUN apt-get update
RUN apt-get upgrade
RUN apt-get install -y curl wget git python3
COPY . .
USER 1000
HEALTHCHECK CMD ["curl", "-f", "http://localhost:8080/"]
CMD ["python3", "app.py"]
