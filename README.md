# docklint -- Линтер Dockerfile

**docklint** -- инструмент статического анализа Dockerfile, проверяющий безопасность, соответствие лучшим практикам и оптимальность сборки образов.

Написан на чистом Python 3.8+ без внешних зависимостей.

## Описание

docklint анализирует Dockerfile и выявляет:

- Проблемы безопасности (запуск от root, секреты в ENV, curl|bash и т.д.)
- Нарушения лучших практик (отсутствие HEALTHCHECK, shell-форма CMD, незакреплённые версии)
- Возможности оптимизации (очистка кэша apt, multi-stage, COPY --chown)

Поддерживает автоисправление типичных проблем.

## Установка

```bash
# Клонирование репозитория
git clone <repo-url>
cd vk-docklint

# Установка в режиме разработки
pip install -e .

# Или запуск напрямую
python -m docklint <путь>
```

## Использование

### Линтинг одного файла

```bash
python -m docklint Dockerfile
```

### Линтинг директории

```bash
python -m docklint ./dockerfiles/
```

### Автоисправление

```bash
python -m docklint --fix Dockerfile
```

### Фильтрация по уровню серьёзности

```bash
python -m docklint --severity ERROR Dockerfile
python -m docklint --severity ERROR WARNING Dockerfile
```

### Вывод в формате JSON

```bash
python -m docklint --format json Dockerfile
```

### Отключение определённых правил

```bash
python -m docklint --disable DL001,DL019 Dockerfile
```

### Отключение правила через комментарий в Dockerfile

```dockerfile
FROM ubuntu  # docklint:disable=DL001
```

## Список правил

| ID    | Описание                                                      | Уровень  | Авто-фикс |
|-------|---------------------------------------------------------------|----------|------------|
| DL001 | FROM должен использовать конкретный тег, не `latest`          | WARNING  | Нет        |
| DL002 | Последний USER не должен быть root                            | ERROR    | Нет        |
| DL003 | Не использовать `sudo` в RUN                                  | ERROR    | Нет        |
| DL004 | Использовать COPY вместо ADD для локальных файлов             | WARNING  | Да         |
| DL005 | Не передавать curl/wget в shell через pipe                    | ERROR    | Нет        |
| DL006 | Не хранить секреты в ENV                                      | ERROR    | Нет        |
| DL007 | Не открывать порт 22 (SSH)                                    | WARNING  | Нет        |
| DL008 | Не использовать `apt-get upgrade`                             | WARNING  | Да         |
| DL009 | Использовать `--no-install-recommends` с apt-get install      | WARNING  | Да         |
| DL010 | Добавить инструкцию HEALTHCHECK                               | INFO     | Нет        |
| DL011 | Не запускать как PID 1 без init                               | INFO     | Нет        |
| DL012 | Закреплять версии пакетов в apt-get install                   | INFO     | Нет        |
| DL013 | Очищать кэш apt в том же слое RUN                             | WARNING  | Да         |
| DL014 | Использовать exec-форму для CMD и ENTRYPOINT                  | WARNING  | Да         |
| DL015 | Несколько CMD -- только последний работает                     | ERROR    | Нет        |
| DL016 | Несколько ENTRYPOINT -- только последний работает              | ERROR    | Нет        |
| DL017 | WORKDIR должен быть абсолютным путём                          | WARNING  | Нет        |
| DL018 | WORKDIR должен быть установлен до COPY/ADD/RUN                | INFO     | Нет        |
| DL019 | Рассмотреть multi-stage сборку                                | INFO     | Нет        |
| DL020 | COPY --chown предпочтительнее RUN chown                      | INFO     | Нет        |

## Коды выхода

| Код | Значение                      |
|-----|-------------------------------|
| 0   | Нет ошибок                    |
| 1   | Найдены ошибки (ERROR)        |
| 2   | Только предупреждения (WARNING)|

## Структура проекта

```
vk-docklint/
├── README.md                    # Документация (этот файл)
├── requirements.txt             # Зависимости (нет внешних)
├── setup.py                     # Скрипт установки
├── docs/
│   ├── CHECKLIST.md             # Чек-лист best practices
│   ├── ALGORITHM.md             # Алгоритмическая схема
│   └── RECOMMENDATIONS.md      # Рекомендации по безопасности
├── docklint/
│   ├── __init__.py              # Версия пакета
│   ├── __main__.py              # Точка входа python -m docklint
│   ├── parser.py                # Парсер Dockerfile
│   ├── rules.py                 # Правила проверки
│   ├── linter.py                # Основной линтер
│   ├── fixer.py                 # Автоисправления
│   └── cli.py                   # Интерфейс командной строки
└── tests/
    ├── __init__.py
    ├── test_linter.py           # Юнит-тесты
    └── dockerfiles/             # Тестовые Dockerfile
```

## Тестирование

```bash
python -m pytest tests/
# или
python -m unittest discover tests/
```

## Лицензия

MIT
