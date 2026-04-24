# Чек-лист безопасности Dockerfile

Данный чек-лист охватывает ключевые аспекты безопасности и лучших практик при написании Dockerfile. Каждый пункт содержит идентификатор правила docklint, описание, а также примеры правильного и неправильного использования.

---

## 1. Безопасность образа

### Закрепление версий базового образа

- [ ] **DL001** -- Всегда указывайте конкретный тег базового образа

  Плохо:
  ```dockerfile
  FROM ubuntu
  FROM python:latest
  ```

  Хорошо:
  ```dockerfile
  FROM ubuntu:22.04
  FROM python:3.11-slim
  ```

  > Ссылка: CIS Docker Benchmark 4.2 -- Use trusted base images

### Не использовать apt-get upgrade

- [ ] **DL008** -- Не выполнять `apt-get upgrade` или `apt-get dist-upgrade`

  Плохо:
  ```dockerfile
  RUN apt-get update && apt-get upgrade -y
  ```

  Хорошо:
  ```dockerfile
  RUN apt-get update && apt-get install -y --no-install-recommends package=version
  ```

  > Обновления пакетов должны происходить через пересборку базового образа, а не через upgrade внутри контейнера.

---

## 2. Минимизация привилегий

### Запуск от непривилегированного пользователя

- [ ] **DL002** -- Последняя инструкция USER не должна быть root

  Плохо:
  ```dockerfile
  FROM ubuntu:22.04
  RUN apt-get update && apt-get install -y app
  CMD ["app"]
  # USER не установлен -- контейнер работает как root
  ```

  Хорошо:
  ```dockerfile
  FROM ubuntu:22.04
  RUN apt-get update && apt-get install -y app
  USER 1000
  CMD ["app"]
  ```

  > Ссылка: CIS Docker Benchmark 4.1 -- Create a user for the container

### Не использовать sudo

- [ ] **DL003** -- Не использовать `sudo` в инструкциях RUN

  Плохо:
  ```dockerfile
  RUN sudo apt-get install -y curl
  ```

  Хорошо:
  ```dockerfile
  RUN apt-get install -y curl
  ```

  > RUN выполняется от текущего пользователя (по умолчанию root). sudo избыточен и добавляет ненужную поверхность атаки.

---

## 3. Управление секретами

### Не хранить секреты в ENV

- [ ] **DL006** -- Не использовать ENV для паролей, токенов и ключей

  Плохо:
  ```dockerfile
  ENV DATABASE_PASSWORD=supersecret
  ENV API_KEY=sk-1234567890
  ```

  Хорошо:
  ```dockerfile
  # Использовать Docker secrets
  RUN --mount=type=secret,id=db_password cat /run/secrets/db_password
  # Или передавать через переменные окружения при запуске
  # docker run -e DATABASE_PASSWORD=... app
  ```

  > Ссылка: CIS Docker Benchmark 4.10 -- Do not store secrets in Dockerfiles

### Не использовать curl | bash

- [ ] **DL005** -- Не передавать вывод curl/wget в оболочку

  Плохо:
  ```dockerfile
  RUN curl https://example.com/install.sh | bash
  RUN wget -qO- https://example.com/setup.sh | sh
  ```

  Хорошо:
  ```dockerfile
  RUN curl -fsSL https://example.com/install.sh -o /tmp/install.sh \
      && sha256sum /tmp/install.sh \
      && bash /tmp/install.sh \
      && rm /tmp/install.sh
  ```

---

## 4. Сетевая безопасность

### Не открывать порт SSH

- [ ] **DL007** -- Не использовать `EXPOSE 22`

  Плохо:
  ```dockerfile
  EXPOSE 22
  RUN apt-get install -y openssh-server
  ```

  Хорошо:
  ```dockerfile
  EXPOSE 8080
  # Для отладки используйте docker exec
  ```

  > SSH внутри контейнера -- антипаттерн. Используйте `docker exec` для доступа к контейнеру.

---

## 5. Оптимизация размера образа

### Использовать --no-install-recommends

- [ ] **DL009** -- Добавлять `--no-install-recommends` к `apt-get install`

  Плохо:
  ```dockerfile
  RUN apt-get install -y curl
  ```

  Хорошо:
  ```dockerfile
  RUN apt-get install -y --no-install-recommends curl
  ```

### Очищать кэш apt

- [ ] **DL013** -- Удалять `/var/lib/apt/lists/*` в том же слое RUN

  Плохо:
  ```dockerfile
  RUN apt-get update
  RUN apt-get install -y curl
  ```

  Хорошо:
  ```dockerfile
  RUN apt-get update \
      && apt-get install -y --no-install-recommends curl \
      && rm -rf /var/lib/apt/lists/*
  ```

### Закреплять версии пакетов

- [ ] **DL012** -- Указывать версии пакетов при установке

  Плохо:
  ```dockerfile
  RUN apt-get install -y curl wget git
  ```

  Хорошо:
  ```dockerfile
  RUN apt-get install -y --no-install-recommends \
      curl=7.88.1-10+deb12u5 \
      wget=1.21.3-1+b2
  ```

### Использовать COPY --chown вместо RUN chown

- [ ] **DL020** -- Предпочитать `COPY --chown` отдельному `RUN chown`

  Плохо:
  ```dockerfile
  COPY . /app
  RUN chown -R 1000:1000 /app
  ```

  Хорошо:
  ```dockerfile
  COPY --chown=1000:1000 . /app
  ```

### Использовать multi-stage сборку

- [ ] **DL019** -- Рассмотреть multi-stage сборку для уменьшения размера образа

  Плохо:
  ```dockerfile
  FROM golang:1.22
  COPY . .
  RUN go build -o /app
  CMD ["/app"]
  ```

  Хорошо:
  ```dockerfile
  FROM golang:1.22 AS builder
  COPY . .
  RUN go build -o /app

  FROM scratch
  COPY --from=builder /app /app
  CMD ["/app"]
  ```

### Использовать COPY вместо ADD

- [ ] **DL004** -- Предпочитать COPY для копирования локальных файлов

  Плохо:
  ```dockerfile
  ADD app.py /app/
  ADD config/ /app/config/
  ```

  Хорошо:
  ```dockerfile
  COPY app.py /app/
  COPY config/ /app/config/
  ```

  > ADD имеет дополнительную функциональность (распаковка tar, загрузка URL), которая может привести к неожиданному поведению.

---

## 6. Best practices сборки

### Использовать exec-форму для CMD и ENTRYPOINT

- [ ] **DL014** -- CMD и ENTRYPOINT должны использовать JSON (exec) форму

  Плохо:
  ```dockerfile
  CMD python app.py
  ENTRYPOINT python app.py
  ```

  Хорошо:
  ```dockerfile
  CMD ["python", "app.py"]
  ENTRYPOINT ["python", "app.py"]
  ```

  > Shell-форма запускает процесс через `/bin/sh -c`, что создаёт проблемы с обработкой сигналов.

### Не дублировать CMD и ENTRYPOINT

- [ ] **DL015** -- Только один CMD на стадию сборки
- [ ] **DL016** -- Только один ENTRYPOINT на стадию сборки

  Плохо:
  ```dockerfile
  CMD ["python", "app.py"]
  CMD ["python", "worker.py"]  # Заменяет предыдущий CMD
  ```

### Абсолютный путь в WORKDIR

- [ ] **DL017** -- WORKDIR должен содержать абсолютный путь

  Плохо:
  ```dockerfile
  WORKDIR src/app
  ```

  Хорошо:
  ```dockerfile
  WORKDIR /app
  ```

### WORKDIR перед COPY/ADD/RUN

- [ ] **DL018** -- Устанавливать WORKDIR до использования COPY, ADD или RUN

### Добавлять HEALTHCHECK

- [ ] **DL010** -- Определять инструкцию HEALTHCHECK

  ```dockerfile
  HEALTHCHECK --interval=30s --timeout=5s \
      CMD ["curl", "-f", "http://localhost:8080/health"]
  ```

  > Ссылка: CIS Docker Benchmark 4.6 -- Add HEALTHCHECK instruction

### Правильная обработка PID 1

- [ ] **DL011** -- Использовать init-систему или exec-форму для корректной обработки сигналов

  Хорошо:
  ```dockerfile
  ENTRYPOINT ["tini", "--"]
  CMD ["python", "app.py"]
  ```
