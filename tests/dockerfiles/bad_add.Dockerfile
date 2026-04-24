FROM python:3.11-slim
WORKDIR /app
ADD requirements.txt .
ADD src/ /app/src/
RUN pip install -r requirements.txt
USER 1000
HEALTHCHECK CMD ["python", "-c", "print('ok')"]
CMD ["python", "app.py"]
