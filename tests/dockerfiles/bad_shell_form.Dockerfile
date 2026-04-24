FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
USER 1000
HEALTHCHECK CMD python -c "print('ok')"
CMD python app.py
