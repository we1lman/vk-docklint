# Алгоритмическая схема работы docklint

## Общий алгоритм работы

```mermaid
flowchart TD
    A["Точка входа: CLI (cli.py)"] --> B["Парсинг аргументов командной строки (argparse)"]
    B --> C{"Путь -- файл или директория?"}
    C -->|Файл| D["Чтение одного Dockerfile"]
    C -->|Директория| E["Поиск всех Dockerfile в директории"]
    E --> F["Цикл по найденным файлам"]
    F --> D
    D --> G["Парсинг Dockerfile (parser.py)"]
    G --> H["Список объектов Instruction"]
    H --> I["Применение правил (rules.py)"]
    I --> J["Список объектов Issue"]
    J --> K{"Фильтрация"}
    K --> L["Убрать inline-disabled правила"]
    L --> M["Убрать глобально отключённые правила"]
    M --> N["Фильтр по severity (если указан)"]
    N --> O{"Режим --fix?"}
    O -->|Да| P["Применить автоисправления (fixer.py)"]
    P --> Q["Показать diff"]
    Q --> R["Записать исправленный файл"]
    R --> S["Повторный lint исправленного файла"]
    S --> T["Форматирование вывода"]
    O -->|Нет| T
    T --> U{"Формат вывода"}
    U -->|text| V["Цветной текстовый вывод в stdout"]
    U -->|json| W["JSON вывод в stdout"]
    V --> X["Определение exit code"]
    W --> X
    X --> Y{"Есть ERROR?"}
    Y -->|Да| Z["Exit code = 1"]
    Y -->|Нет| AA{"Есть WARNING?"}
    AA -->|Да| AB["Exit code = 2"]
    AA -->|Нет| AC["Exit code = 0"]
```

## Алгоритм парсинга Dockerfile

```mermaid
flowchart TD
    A["Входная строка: содержимое Dockerfile"] --> B["Разбить на строки"]
    B --> C["Объединить строки с backslash-продолжением"]
    C --> D["Цикл по объединённым строкам"]
    D --> E{"Строка пустая или комментарий?"}
    E -->|Да| F["Пропустить"]
    E -->|Нет| G{"Начинается с известной инструкции?"}
    G -->|Нет| F
    G -->|Да| H["Извлечь ключевое слово и аргументы"]
    H --> I{"Инструкция FROM?"}
    I -->|Да| J["stage_index += 1"]
    I -->|Нет| K["Сохранить текущий stage_index"]
    J --> L["Извлечь inline docklint:disable"]
    K --> L
    L --> M["Создать объект Instruction"]
    M --> N["Добавить в список результатов"]
    F --> D
    N --> D
```

## Алгоритм применения правил

```mermaid
flowchart TD
    A["Список инструкций"] --> B["Загрузить все активные правила"]
    B --> C["Цикл по правилам"]
    C --> D["Вызвать rule.check(instructions)"]
    D --> E["Получить список Issue"]
    E --> F{"Issue на строке с inline-disable?"}
    F -->|Да| G["Пропустить Issue"]
    F -->|Нет| H["Добавить в общий список"]
    G --> C
    H --> C
    C --> I["Сортировка по номеру строки"]
    I --> J["Возврат отсортированного списка Issue"]
```

## Алгоритм автоисправлений

```mermaid
flowchart TD
    A["Содержимое файла + список Issue"] --> B["Отфильтровать auto_fixable Issue"]
    B --> C{"Есть исправимые?"}
    C -->|Нет| D["Вернуть оригинал без изменений"]
    C -->|Да| E["Сгруппировать по номеру строки"]
    E --> F["Обработка снизу вверх (чтобы номера строк не сдвигались)"]
    F --> G{"Тип правила?"}
    G -->|DL004| H["Заменить ADD на COPY"]
    G -->|DL008| I["Удалить apt-get upgrade"]
    G -->|DL009| J["Добавить --no-install-recommends"]
    G -->|DL013| K["Добавить rm -rf /var/lib/apt/lists/*"]
    G -->|DL014| L["Конвертировать shell-форму в exec-форму"]
    H --> M["Записать Fix в список применённых"]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> F
    F --> N["Вернуть исправленное содержимое + список Fix"]
```

## Диаграмма классов

```mermaid
classDiagram
    class Instruction {
        +str instruction
        +str arguments
        +int line
        +str original
        +int stage_index
        +List~str~ inline_disables
    }

    class Rule {
        <<abstract>>
        +str id
        +str name
        +Severity severity
        +str description
        +check(instructions) List~Issue~
        +fix(line, issue) Optional~str~
    }

    class Issue {
        +str rule_id
        +Severity severity
        +int line
        +str message
        +str suggestion
        +bool auto_fixable
    }

    class Fix {
        +str rule_id
        +int line
        +str description
    }

    class Severity {
        <<enumeration>>
        ERROR
        WARNING
        INFO
    }

    class Parser {
        +parse(content) List~Instruction~
    }

    class Linter {
        +lint(content, disable) List~Issue~
        +lint_file(path, disable) List~Issue~
    }

    class Fixer {
        +apply_fixes(content, issues) Tuple
    }

    class CLI {
        +main(argv) void
    }

    Rule <|-- DL001
    Rule <|-- DL002
    Rule <|-- DL003
    Rule <|-- "..." DL020

    Parser --> Instruction : создаёт
    Linter --> Parser : использует
    Linter --> Rule : запускает
    Rule --> Issue : генерирует
    Fixer --> Issue : принимает
    Fixer --> Fix : возвращает
    CLI --> Linter : вызывает
    CLI --> Fixer : вызывает
    Issue --> Severity : содержит
```

## Взаимодействие компонентов

```mermaid
sequenceDiagram
    participant User as Пользователь
    participant CLI as CLI (cli.py)
    participant Parser as Parser (parser.py)
    participant Linter as Linter (linter.py)
    participant Rules as Rules (rules.py)
    participant Fixer as Fixer (fixer.py)

    User->>CLI: python -m docklint Dockerfile
    CLI->>CLI: Парсинг аргументов
    CLI->>CLI: Чтение файла
    CLI->>Linter: lint(content, disable)
    Linter->>Parser: parse(content)
    Parser-->>Linter: List[Instruction]
    Linter->>Rules: get_rules(disable)
    Rules-->>Linter: List[Rule]
    loop Для каждого правила
        Linter->>Rules: rule.check(instructions)
        Rules-->>Linter: List[Issue]
    end
    Linter-->>CLI: List[Issue]
    alt --fix указан
        CLI->>Fixer: apply_fixes(content, issues)
        Fixer-->>CLI: (fixed_content, List[Fix])
        CLI->>CLI: Показать diff, записать файл
    end
    CLI->>CLI: Форматирование вывода
    CLI->>User: Результат + exit code
```
