FROM python:3.11-slim
WORKDIR /app
ENV DATABASE_PASSWORD=supersecret123
ENV API_KEY=abc123xyz
ENV SECRET_TOKEN=mytoken
COPY . .
USER 1000
HEALTHCHECK CMD ["python", "-c", "print('ok')"]
CMD ["python", "app.py"]
