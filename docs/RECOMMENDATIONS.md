# Рекомендации по безопасности Dockerfile

## 1. Введение

Docker-контейнеры стали стандартом де-факто для упаковки и развёртывания приложений. Однако неправильно написанный Dockerfile может привести к серьёзным проблемам безопасности: запуск процессов от root, утечка секретов, уязвимости в образе и многое другое.

Данный документ содержит подробные рекомендации по безопасному написанию Dockerfile, основанные на:

- **CIS Docker Benchmark** -- стандарт безопасности от Center for Internet Security
- **Docker Official Best Practices** -- рекомендации от Docker Inc.
- **OWASP Container Security** -- рекомендации OWASP по безопасности контейнеров
- Практический опыт эксплуатации контейнеров в production-окружениях

## 2. Основы Docker

### 2.1. Контейнеры и образы

**Образ (Image)** -- неизменяемый шаблон, содержащий файловую систему и метаданные для запуска контейнера. Образы строятся послойно: каждая инструкция в Dockerfile создаёт новый слой.

**Контейнер (Container)** -- запущенный экземпляр образа. Контейнер добавляет записываемый слой поверх слоёв образа.

### 2.2. Слои (Layers)

Каждая инструкция `RUN`, `COPY`, `ADD` создаёт новый слой в образе. Понимание слоёв критически важно для:

- **Безопасности** -- секреты, записанные в один слой и удалённые в другом, всё равно доступны через историю образа
- **Размера** -- каждый слой увеличивает размер образа, даже если файлы были удалены в следующем слое
- **Кэширования** -- Docker кэширует слои для ускорения сборки

### 2.3. Namespaces и cgroups

Docker использует механизмы ядра Linux для изоляции контейнеров:

- **Namespaces** -- изоляция процессов (PID), сети (NET), файловой системы (MNT), пользователей (USER) и др.
- **cgroups** -- ограничение ресурсов (CPU, память, I/O)
- **seccomp** -- фильтрация системных вызовов
- **AppArmor/SELinux** -- мандатный контроль доступа

Важно понимать, что контейнеры -- не виртуальные машины. Они разделяют ядро хост-системы, поэтому запуск от root внутри контейнера потенциально опасен.

## 3. Структура Dockerfile

### 3.1. Синтаксис

Dockerfile состоит из инструкций, каждая на отдельной строке:

```dockerfile
ИНСТРУКЦИЯ аргументы
```

Длинные строки можно разбить с помощью `\`:

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        wget \
    && rm -rf /var/lib/apt/lists/*
```

### 3.2. Основные инструкции

| Инструкция   | Назначение                                      |
|-------------|--------------------------------------------------|
| `FROM`      | Базовый образ                                    |
| `RUN`       | Выполнение команды при сборке                    |
| `COPY`      | Копирование файлов из контекста сборки           |
| `ADD`       | Расширенное копирование (URL, распаковка tar)    |
| `CMD`       | Команда по умолчанию при запуске контейнера      |
| `ENTRYPOINT`| Точка входа контейнера                           |
| `ENV`       | Переменные окружения                             |
| `EXPOSE`    | Документирование открытых портов                 |
| `WORKDIR`   | Рабочая директория                               |
| `USER`      | Пользователь для последующих инструкций          |
| `HEALTHCHECK`| Проверка здоровья контейнера                    |
| `ARG`       | Аргументы сборки                                 |
| `VOLUME`    | Объявление точки монтирования                    |
| `LABEL`     | Метаданные образа                                |

### 3.3. CMD vs ENTRYPOINT

- **CMD** -- определяет команду по умолчанию, может быть переопределена при `docker run`
- **ENTRYPOINT** -- определяет исполняемый файл, CMD передаётся как аргументы

Рекомендуемый паттерн:

```dockerfile
ENTRYPOINT ["python"]
CMD ["app.py"]
```

### 3.4. Shell-форма vs Exec-форма

**Shell-форма** -- строка, выполняемая через `/bin/sh -c`:

```dockerfile
CMD python app.py
# Эквивалентно: /bin/sh -c "python app.py"
```

**Exec-форма** -- JSON-массив, выполняемый напрямую:

```dockerfile
CMD ["python", "app.py"]
# Эквивалентно: exec python app.py
```

Проблемы shell-формы:
- Процесс запускается как дочерний `/bin/sh`, а не как PID 1
- Сигналы (SIGTERM, SIGINT) не передаются приложению
- Некорректное завершение при `docker stop`

### 3.5. Multi-stage сборка

Multi-stage позволяет использовать несколько `FROM` в одном Dockerfile:

```dockerfile
# Стадия сборки
FROM golang:1.22 AS builder
WORKDIR /src
COPY . .
RUN go build -o /app

# Финальный образ
FROM gcr.io/distroless/static
COPY --from=builder /app /app
CMD ["/app"]
```

Преимущества:
- Финальный образ не содержит инструментов сборки
- Значительное уменьшение размера образа
- Меньше поверхность атаки

## 4. Стандарты безопасности

### 4.1. CIS Docker Benchmark

CIS Docker Benchmark -- это набор рекомендаций по безопасной настройке Docker. Ключевые разделы, относящиеся к Dockerfile:

**4.1. Создание пользователя для контейнера (CIS 4.1)**

Контейнеры не должны работать от root. Создайте непривилегированного пользователя:

```dockerfile
RUN groupadd -r appuser && useradd -r -g appuser appuser
USER appuser
```

**4.2. Использование доверенных базовых образов (CIS 4.2)**

- Используйте официальные образы из Docker Hub
- Закрепляйте конкретные теги или хэши (digest)
- Регулярно обновляйте базовые образы

```dockerfile
# По тегу
FROM python:3.11-slim

# По digest (максимальная воспроизводимость)
FROM python@sha256:abc123...
```

**4.6. Добавление HEALTHCHECK (CIS 4.6)**

HEALTHCHECK позволяет Docker и оркестраторам (Kubernetes, Docker Swarm) определять здоровье контейнера:

```dockerfile
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD ["curl", "-f", "http://localhost:8080/health"]
```

**4.9. Использование COPY вместо ADD (CIS 4.9)**

ADD имеет неочевидное поведение: автоматическая распаковка tar-архивов, загрузка URL. Используйте COPY для предсказуемого копирования.

**4.10. Не хранить секреты в Dockerfile (CIS 4.10)**

Секреты в `ENV` или `ARG` сохраняются в слоях образа и доступны через `docker history`. Используйте:

- Docker BuildKit secrets: `RUN --mount=type=secret,id=my_secret`
- Docker Swarm secrets
- Переменные окружения при запуске контейнера

## 5. Детальные рекомендации

### 5.1. Безопасность образа

#### Минимизация базового образа

Используйте минимальные базовые образы:

| Образ               | Размер   | Применение                    |
|---------------------|----------|-------------------------------|
| `scratch`           | 0 MB     | Статически скомпилированные бинарники |
| `distroless`        | ~2-20 MB | Приложения без shell           |
| `alpine`            | ~5 MB    | Когда нужен пакетный менеджер |
| `*-slim`            | ~50-80 MB| Когда нужны системные библиотеки |
| `ubuntu`/`debian`   | ~70-120 MB| Полнофункциональная ОС        |

#### Сканирование уязвимостей

Регулярно сканируйте образы на уязвимости:

```bash
# Docker Scout
docker scout cves <image>

# Trivy
trivy image <image>

# Grype
grype <image>
```

### 5.2. Управление секретами

#### BuildKit secrets

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.11-slim
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf \
    pip install -r requirements.txt
```

Сборка:

```bash
docker build --secret id=pip_conf,src=./pip.conf .
```

#### Многоступенчатое удаление

Даже если секрет удалён в следующей инструкции RUN, он остаётся в предыдущем слое:

```dockerfile
# ПЛОХО: секрет остаётся в слое
RUN echo "secret" > /tmp/key && \
    use-key /tmp/key
RUN rm /tmp/key  # Слишком поздно -- слой уже создан

# ХОРОШО: удаление в том же RUN
RUN echo "secret" > /tmp/key && \
    use-key /tmp/key && \
    rm /tmp/key
```

### 5.3. Сетевая безопасность

#### Минимальные открытые порты

Открывайте только необходимые порты:

```dockerfile
# Только порт приложения
EXPOSE 8080
```

Никогда не открывайте:
- Порт 22 (SSH) -- используйте `docker exec`
- Порты баз данных (3306, 5432, 27017) -- используйте Docker networks
- Отладочные порты

### 5.4. Оптимизация слоёв

#### Объединение команд

Каждая инструкция RUN создаёт отдельный слой. Объединяйте связанные команды:

```dockerfile
# ПЛОХО: 3 слоя
RUN apt-get update
RUN apt-get install -y curl
RUN rm -rf /var/lib/apt/lists/*

# ХОРОШО: 1 слой
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
```

#### Порядок инструкций для кэширования

Располагайте редко изменяемые инструкции раньше:

```dockerfile
FROM python:3.11-slim
WORKDIR /app

# Редко меняется -- кэшируется
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Часто меняется -- перестраивается
COPY . .
```

### 5.5. Правильная обработка сигналов

#### PID 1 и init-система

Процесс с PID 1 в Linux имеет особую роль: он должен обрабатывать сигналы и «усыновлять» осиротевшие процессы. Используйте init-систему:

```dockerfile
# Вариант 1: tini
RUN apt-get update && apt-get install -y --no-install-recommends tini \
    && rm -rf /var/lib/apt/lists/*
ENTRYPOINT ["tini", "--"]
CMD ["python", "app.py"]

# Вариант 2: dumb-init
RUN pip install dumb-init
ENTRYPOINT ["dumb-init", "--"]
CMD ["python", "app.py"]

# Вариант 3: docker run --init
# docker run --init myimage
```

### 5.6. .dockerignore

Всегда создавайте `.dockerignore` для исключения ненужных файлов из контекста сборки:

```
.git
.gitignore
*.md
__pycache__
*.pyc
.env
.venv
node_modules
.docker
Dockerfile
docker-compose.yml
```

## 6. Ссылки

1. **CIS Docker Benchmark** -- https://www.cisecurity.org/benchmark/docker
2. **Docker Best Practices** -- https://docs.docker.com/develop/develop-images/dockerfile_best-practices/
3. **OWASP Docker Security** -- https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html
4. **Dockerfile Reference** -- https://docs.docker.com/engine/reference/builder/
5. **Docker BuildKit** -- https://docs.docker.com/build/buildkit/
6. **Distroless Images** -- https://github.com/GoogleContainerTools/distroless
7. **Trivy Scanner** -- https://github.com/aquasecurity/trivy
8. **Hadolint** -- https://github.com/hadolint/hadolint (вдохновение для docklint)
9. **Snyk Container** -- https://snyk.io/product/container-vulnerability-management/
10. **Docker Scout** -- https://docs.docker.com/scout/
