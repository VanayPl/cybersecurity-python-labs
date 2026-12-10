# Лабораторна робота №5. Прикладні бібліотеки Python для аналізу даних та парсингу

## Варіант та показники
- **Номер варіанта:** `13` (з `shared/student.py`: `VARIANT_NUMBER = 13`)
- **Предметна сфера та одиниця спостереження:** Культурні події: подія
- **Показник `x`:** Тривалість, хв
- **Показник `y`:** Ціна квитка, грн
- **Поріг відбору `T`:** `400` грн (`y >= 400`)

## Структура роботи
```text
labs/lab05/
├── __init__.py
├── main.py                  # CLI-аргументи та послідовність виконання
├── parsing.py               # Парсинг HTML-сторінок (BeautifulSoup)
├── analysis.py              # Очищення даних, зведення (pandas, NumPy), кореляція (SciPy)
├── data/
│   └── variant_13/
│       ├── page_1.html
│       └── page_2.html
├── results/
│   └── run_01/              # Сформовані вихідні файли
│       ├── clean.csv
│       ├── rejected.csv
│       ├── group_summary.csv
│       └── summary.json
├── tests/
│   ├── __init__.py
│   └── test_pipeline.py
└── README.md
```

## Встановлення залежностей
Усі команди виконуються з кореня репозиторію `cybersecurity-python-labs` в активованому віртуальному середовищі (`.venv`):

```powershell
pip install -r requirements.txt
```

## Запуск програми
```powershell
python -m labs.lab05.main --input-dir labs/lab05/data/variant_13 --output-dir labs/lab05/results/run_01
```

> Для повторного запуску вкажіть новий або порожній каталог результатів (наприклад, `labs/lab05/results/run_02`), оскільки перезапис непорожнього каталогу заблоковано.

## Вихідні файли
У результаті успішного запуску в цільовому каталозі створюються 4 файли у кодуванні UTF-8:
- `clean.csv` — очищені та дедупліковані записи (`observed_at` у форматі `YYYY-MM-DD`, пропущений `y` як порожня комірка).
- `rejected.csv` — відхилені первинні записи із зазначенням причини в колонці `reason`.
- `group_summary.csv` — групове зведення за `group` (`rows`, `known_y`, `missing_y`, `mean_y`, `median_y`, `above_count`).
- `summary.json` — підсумковий звіт: варіант, поріг `T`, показники якості даних, середнє та стандартне відхилення (`ddof=0`) через NumPy, а також коефіцієнти кореляції Пірсона (`overall` і `by_group`).

## Перевірка тестами та лінтером
```powershell
python -m pytest labs/lab05/tests -q
ruff check labs/lab05
ruff format --check labs/lab05
```
