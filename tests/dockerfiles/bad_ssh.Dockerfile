FROM ubuntu:22.04
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server \
    && rm -rf /var/lib/apt/lists/*
EXPOSE 22
EXPOSE 8080
COPY . .
USER 1000
HEALTHCHECK CMD ["curl", "-f", "http://localhost:8080/"]
CMD ["/usr/sbin/sshd", "-D"]
