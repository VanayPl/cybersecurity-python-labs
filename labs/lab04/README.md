# Лабораторна робота №4: Інтеграція із зовнішніми Web API та автоматизоване тестування Python-коду

## Варіант

- **Номер у списку групи:** 28 (за циклічним правилом із 15 варіантів: `(28 - 1) % 15 + 1 = 13`)
- **Варіант у `shared/student.py` (`VARIANT_NUMBER`):** `13`
- **Напрям відбору для ручного огляду:** низький вплив на цілісність
- **Правило варіанта:** `score >= 6.0` та `cvssData["integrityImpact"] == "LOW"`

Якщо умова виконується (за наявного статусу, відмінного від `Rejected`, та наявної оцінки CVSS v3.1), формується рішення `review`; якщо даних достатньо, але поєднання умов не виконується — `other`.

## Структура модуля

```text
labs/lab04/
├── __init__.py
├── main.py                # CLI (argparse), читання локального JSON, виведення звіту й помилок
├── api_client.py          # Заголовки та один GET-запит до NVD CVE API 2.0
├── analysis.py            # Валідація структури відповіді NVD, вибір CVSS v3.1 і правило варіанта
├── data/
│   └── nvd_sample.json    # Синтетична відповідь CVE-2099-10001 для автономної перевірки
├── tests/
│   ├── __init__.py
│   ├── conftest.py        # Заборона мережевих запитів Requests і очищення NVD_API_KEY
│   ├── test_analysis.py   # Модульні тести аналізу, меж порога та валідації
│   ├── test_api_client.py # Тести HTTP-клієнта через підміну requests.get
│   └── test_cli.py        # Інтеграційні тести CLI (локальний файл, мок мережі, коди виходу)
└── README.md
```

## Встановлення залежностей

Усі команди виконуються з кореня репозиторію `cybersecurity-python-labs` в активованому віртуальному середовищі (Python 3.12+):

```bash
pip install -r requirements.txt
```

Або вручну:

```bash
pip install requests pytest ruff
```

## Запуск утиліти

### 1. Локальний режим (без звернення до мережі)

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```

### 2. Запит до NVD CVE API 2.0

Без API-ключа:

```bash
python -m labs.lab04.main --cve CVE-2021-44228
```

За потреби можна передати ключ через змінну середовища `NVD_API_KEY` (ключ передається в HTTP-заголовку `apiKey` і не зберігається у файлах проєкту):

```powershell
$env:NVD_API_KEY = "your-api-key"
python -m labs.lab04.main --cve CVE-2021-44228
```

### Коди завершення

- `0` — дані опрацьовано та сформовано JSON-звіт (зокрема зі станами `not_found`, `rejected`, `insufficient_data`);
- `1` — помилка мережі, таймауту, HTTP-відповіді, розбору JSON, читання файла або структури даних;
- `2` — помилка аргументів командного рядка або некоректний `VARIANT_NUMBER`.

## Формат JSON-звіту

У `stdout` виводиться один JSON-об'єкт з такими ключами (`null` для відсутніх значень):

| Ключ | Опис |
| --- | --- |
| `cve_id` | Запитаний ідентифікатор CVE |
| `variant` | Номер варіанта (`13`) |
| `description` | Перший непорожній англійський опис або `null` |
| `vuln_status` | Статус уразливості NVD (`vulnStatus`) або `null` |
| `cvss_version` | Версія CVSS (`"3.1"`) або `null` |
| `score` | Вибрана базова оцінка CVSS v3.1 (`baseScore`) або `null` |
| `score_source` | Джерело вибраної оцінки (`source`) або `null` |
| `vector` | Рядок вектора CVSS v3.1 (`vectorString`) або `null` |
| `rule` | Об'єкт із полями `threshold`, `field`, `expected` |
| `observed` | Значення `cvssData.integrityImpact` у вибраній оцінці або `null` |
| `decision` | Підсумок: `not_found`, `rejected`, `insufficient_data`, `review` або `other` |

## Перевірка тестами та стилем коду

Запуск усіх автоматизованих тестів (виконується повністю автономно без мережевих запитів):

```bash
python -m pytest labs/lab04/tests -q
```

Перевірка лінтером та форматуванням Ruff:

```bash
ruff check labs/lab04
ruff format --check labs/lab04
```
