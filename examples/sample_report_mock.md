# Отчёт по вакансиям

- **Дата:** 2026-05-01 15:02
- **Источник:** `data/vacancies.csv`
- **Критерии:** `data/criteria.md`
- **LLM:** mock

## Прохождение пайплайна

| Этап | Кол-во |
| --- | ---: |
| Загружено строк (валидных) | 22 |
| Битых строк | 2 |
| Уникальных после дедупа | 20 |
| Дубликатов отсеяно | 2 |
| Прошли пре-фильтр | 17 |
| Отсеяно пре-фильтром | 3 |
| Оценено через LLM | 17 |

## Стратегия отклика

**Откликнись первым в Т-Банк — это лучший матч по score (100/100).**

**Порядок отклика:**
1. **Junior Аналитик данных** — Т-Банк
2. **Junior Data Analyst** — VK
3. **Junior Product Analyst** — Avito
4. **Junior Аналитик CRM** — Сбер
5. **Junior Product Analyst** — Kaspersky

**Обоснование:** Порядок совпадает со score: высокий балл = высокое соответствие стеку и грейду, нет красных флагов. Если первая компания не ответит за неделю — переходим ко второй.

**Про портфель откликов:** В шортлисте 5 разных компаний, из них 2 с удалёнкой — выборка диверсифицирована.

## Топ-5 вакансий

### 1. Junior Аналитик данных — Т-Банк (score: 100/100, strong_match)

- **Локация:** Москва
- **Грейд:** junior
- **Зарплата:** 120 000 - 180 000 ₽
- **Опубликовано:** 2026-04-22
- **Ссылка:** https://example.com/v/1

**Резюме:** Junior Аналитик данных в Т-Банк: сильное совпадение по стеку (4 ключевых признаков), уровень соответствует.

**Что подходит:**
- Python в требованиях
- SQL в требованиях
- A/B-тестирование
- pandas / numpy

### 2. Junior Data Analyst — VK (score: 100/100, strong_match)

- **Локация:** Удалённо
- **Грейд:** junior
- **Зарплата:** 90 000 - 130 000 ₽
- **Опубликовано:** 2026-04-12
- **Ссылка:** https://example.com/v/7

**Резюме:** Junior Data Analyst в VK: сильное совпадение по стеку (4 ключевых признаков), уровень соответствует.

**Что подходит:**
- Python в требованиях
- SQL в требованиях
- A/B-тестирование
- pandas / numpy

### 3. Junior Product Analyst — Avito (score: 91/100, strong_match)

- **Локация:** Удалённо
- **Грейд:** junior
- **Зарплата:** 100 000 - 140 000 ₽
- **Опубликовано:** 2026-04-18
- **Ссылка:** https://example.com/v/3

**Резюме:** Junior Product Analyst в Avito: сильное совпадение по стеку (3 ключевых признаков), уровень соответствует.

**Что подходит:**
- Python в требованиях
- SQL в требованиях
- A/B-тестирование

### 4. Junior Аналитик CRM — Сбер (score: 91/100, strong_match)

- **Локация:** Москва
- **Грейд:** junior
- **Зарплата:** 95 000 - 125 000 ₽
- **Опубликовано:** 2026-04-08
- **Ссылка:** https://example.com/v/8

**Резюме:** Junior Аналитик CRM в Сбер: сильное совпадение по стеку (3 ключевых признаков), уровень соответствует.

**Что подходит:**
- Python в требованиях
- SQL в требованиях
- pandas / numpy

### 5. Junior Product Analyst — Kaspersky (score: 91/100, strong_match)

- **Локация:** Москва, гибрид
- **Грейд:** junior
- **Зарплата:** 110 000 - 140 000 ₽
- **Опубликовано:** 2026-04-17
- **Ссылка:** https://example.com/v/10

**Резюме:** Junior Product Analyst в Kaspersky: сильное совпадение по стеку (3 ключевых признаков), уровень соответствует.

**Что подходит:**
- Python в требованиях
- SQL в требованиях
- A/B-тестирование

## Все оценённые вакансии

| # | Score | Verdict | Title | Company | Location |
| ---: | ---: | --- | --- | --- | --- |
| 1 | 100 | strong_match | Junior Аналитик данных | Т-Банк | Москва |
| 2 | 100 | strong_match | Junior Data Analyst | VK | Удалённо |
| 3 | 91 | strong_match | Junior Product Analyst | Avito | Удалённо |
| 4 | 91 | strong_match | Junior Аналитик CRM | Сбер | Москва |
| 5 | 91 | strong_match | Junior Product Analyst | Kaspersky | Москва, гибрид |
| 6 | 89 | strong_match | Стажёр-аналитик | Yandex | Москва, гибрид |
| 7 | 89 | strong_match | Стажёр продуктовый аналитик | Wildberries | Москва |
| 8 | 89 | strong_match | Intern Data Analyst | HeadHunter | Удалённо |
| 9 | 79 | strong_match | Junior Data Analyst | Ozon | Москва |
| 10 | 79 | strong_match | Junior BI Analyst | X5 Group | Москва, офис |
| 11 | 50 | weak_match | Junior Frontend Developer | Ozon | Удалённо |
| 12 | 50 | weak_match | Бизнес-аналитик 1С | ЛогистикаПро | Москва |
| 13 | 23 | skip | Стажёр Data Scientist | НИИ-Технологии | Москва |
| 14 | 0 | skip | Junior Data Analyst | СтартапПлюс | Москва |
| 15 | 0 | skip | Junior BI Engineer | DataCorp | Москва, офис |
| 16 | 0 | skip | Junior Analyst | РозницаИнвест | Москва |
| 17 | 0 | skip | Стажёр-аналитик | БигДатаСолюшнс | Москва |

## Отсеяно пре-фильтром

| Title | Company | Причина |
| --- | --- | --- |
| Senior Data Engineer | Yandex | грейд не подходит: experience='senior', title='Senior Data Engineer' |
| Аналитик данных | СибирьТех | локация не подходит: 'Новосибирск' |
| Junior Data Analyst | СтараяВакансия | старая вакансия: опубликована 2025-12-15, граница 2026-03-02 |

## Битые строки во входных данных

- Строка 23: title: String should have at least 1 character
- Строка 24: published_at: Input should be a valid date or datetime, invalid character in year