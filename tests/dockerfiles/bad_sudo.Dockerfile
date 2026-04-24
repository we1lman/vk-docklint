FROM ubuntu:22.04
WORKDIR /app
RUN sudo apt-get update && sudo apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
RUN sudo pip install flask
COPY . .
USER 1000
HEALTHCHECK CMD ["python3", "-c", "print('ok')"]
CMD ["python3", "app.py"]
