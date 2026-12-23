# Goose Search 🪿

«Будь гусём, иди в Goose Search»

Первая версия поисковой страницы и API на Flask. Поисковую выдачу предоставляет библиотека `ddgs` с backend `duckduckgo`.

## Файлы

- `app.py` — сайт и API.
- `requirements.txt` — зависимости Python.
- `render.yaml` — настройки Web Service для Render.

## Запуск локально

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Открой `http://127.0.0.1:5000`.

## API

GET:
`/api/search?q=погода`

POST:
`/api/search` с JSON-телом:

```json
{"q": "погода"}
```

Проверка сервиса:
`/health`

## Render

Создай **New → Web Service**, подключи этот GitHub-репозиторий и укажи:

- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
- Plan: Free (если доступен)

В корне репозитория должны лежать `app.py`, `requirements.txt` и `render.yaml`.

Примечание: бесплатный Web Service Render засыпает после периода бездействия. Первый запрос после сна может выполняться дольше обычного.

## Важно

Это метапоисковик, а не собственный веб-индекс: Goose Search пока получает результаты от внешнего поискового backend. Доступность DuckDuckGo и сторонней библиотеки не гарантируется; если источник временно ограничит запросы, поиск может вернуть ошибку.
