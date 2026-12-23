
import os
import re
import logging

from urllib.parse import urlsplit, urlunsplit

from flask import (
    Flask,
    request,
    jsonify,
    render_template_string
)

from ddgs import DDGS


app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
app.logger.setLevel(logging.INFO)

MAX_QUERY_LENGTH = 200
MAX_RESULTS = 10
SEARCH_TIMEOUT = 7

# Яндекс — основной источник.
# Остальные используются как резервные.
SEARCH_BACKENDS = (
    "yandex",
    "yahoo",
    "duckduckgo",
    "brave"
)

STOP_WORDS = {
    "почему", "зачем", "что", "как", "где",
    "когда", "кто", "какой", "какая", "какие",
    "ли", "это", "или", "и", "в", "на", "с",
    "по", "для", "из", "от", "до", "о", "об",
    "не", "а", "но", "же", "бы"
}


HTML = r"""
<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#172033">
  <title>Goose Search</title>

  <style>
    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      padding: 48px 18px;
      background: #f3f5f8;
      color: #172033;
      font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    }

    main {
      width: min(760px, 100%);
      margin: 0 auto;
    }

    header {
      text-align: center;
      margin: 32px 0 34px;
    }

    .goose {
      font-size: 54px;
      line-height: 1.2;
    }

    h1 {
      margin: 8px 0 4px;
      font-size: clamp(32px, 7vw, 46px);
    }

    .slogan {
      color: #687386;
      margin: 0 0 26px;
    }

    form {
      display: flex;
      gap: 9px;
    }

    input {
      min-width: 0;
      flex: 1;
      padding: 15px 16px;
      font-size: 16px;
      border: 1px solid #cbd2dc;
      border-radius: 12px;
      outline: none;
      background: white;
    }

    input:focus {
      border-color: #ef7b24;
      box-shadow: 0 0 0 3px #ef7b2422;
    }

    button {
      border: 0;
      border-radius: 12px;
      padding: 0 22px;
      background: #ef7b24;
      color: white;
      font-size: 16px;
      font-weight: 650;
      cursor: pointer;
    }

    button:hover {
      background: #d96816;
    }

    .meta {
      color: #687386;
      font-size: 13px;
      margin: 24px 2px 12px;
    }

    .result {
      background: white;
      border: 1px solid #e4e8ee;
      border-radius: 14px;
      padding: 17px 19px;
      margin: 12px 0;
    }

    .result a {
      color: #185abc;
      font-size: 18px;
      font-weight: 650;
      text-decoration: none;
    }

    .result a:hover {
      text-decoration: underline;
    }

    .url {
      color: #27804a;
      font-size: 12px;
      overflow-wrap: anywhere;
      margin-top: 5px;
    }

    .snippet {
      color: #465166;
      line-height: 1.55;
      margin: 9px 0 0;
    }

    .message {
      background: white;
      padding: 18px;
      border-radius: 12px;
      color: #596579;
    }

    footer {
      text-align: center;
      color: #8992a1;
      font-size: 12px;
      margin: 35px 0 10px;
    }

    @media (max-width: 480px) {
      body {
        padding-top: 22px;
      }

      form {
        flex-direction: column;
      }

      button {
        padding: 14px;
      }
    }
  </style>
</head>

<body>
<main>

  <header>
    <div class="goose" aria-hidden="true">🪿</div>

    <h1>Goose Search</h1>

    <p class="slogan">
      Будь гусём, иди в Goose Search
    </p>

    <form action="/" method="get">
      <input
        name="q"
        value="{{ query }}"
        maxlength="200"
        placeholder="Что будем искать?"
        aria-label="Поисковый запрос"
        autofocus
      >

      <button type="submit">Найти</button>
    </form>
  </header>

  {% if error %}

    <div class="message">{{ error }}</div>

  {% elif query and not results %}

    <div class="message">
      Ничего не найдено. Попробуй изменить запрос.
    </div>

  {% elif results %}

    <div class="meta">
      Результаты поиска: {{ results|length }}
    </div>

    {% for item in results %}

      <article class="result">

        <a
          href="{{ item.url }}"
          target="_blank"
          rel="noopener noreferrer"
        >
          {{ item.title }}
        </a>

        <div class="url">{{ item.url }}</div>

        <p class="snippet">{{ item.snippet }}</p>

      </article>

    {% endfor %}

  {% endif %}

  <footer>
    Goose Search — независимый интерфейс поиска.
    Используются Яндекс и другие поисковые источники.
  </footer>

</main>
</body>
</html>
"""


def tokenize(text):
    words = re.findall(
        r"[а-яёa-z0-9]+",
        str(text).lower()
    )

    return set(words) - STOP_WORDS


def normalize_url(url):
    try:
        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            return None

        if not parsed.netloc:
            return None

        return urlunsplit((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/"),
            "",
            ""
        ))

    except Exception:
        return None


def is_youtube_query(query):
    words = tokenize(query)

    return bool(
        words.intersection({
            "youtube",
            "ютуб",
            "ютюб"
        })
    )


def run_search(query):
    query = query.strip()

    if not query:
        return []

    query_words = tokenize(query)

    collected = {}
    position = 0

    for backend in SEARCH_BACKENDS:

        try:
            app.logger.info(
                "Starting search with backend: %s",
                backend
            )

            raw_results = DDGS(
                timeout=SEARCH_TIMEOUT
            ).text(
                query,
                region="wt-wt",
                safesearch="moderate",
                max_results=MAX_RESULTS,
                backend=backend
            )

            backend_count = 0

            for item in raw_results or []:

                url = (
                    item.get("href")
                    or item.get("url")
                    or ""
                )

                clean_url = normalize_url(url)

                if not clean_url:
                    continue

                title = item.get("title") or url

                snippet = (
                    item.get("body")
                    or item.get("description")
                    or ""
                )

                parsed = urlsplit(url)

                domain = parsed.netloc.lower()

                title_words = tokenize(title)
                snippet_words = tokenize(snippet)
                domain_words = tokenize(domain)
                url_words = tokenize(parsed.path)

                title_matches = len(
                    query_words & title_words
                )

                snippet_matches = len(
                    query_words & snippet_words
                )

                domain_matches = len(
                    query_words & domain_words
                )

                url_matches = len(
                    query_words & url_words
                )

                score = (
                    title_matches * 4
                    + domain_matches * 5
                    + url_matches * 3
                    + snippet_matches
                )

                if clean_url in collected:

                    existing = collected[clean_url]

                    # Если другой источник нашёл
                    # тот же результат, повышаем его оценку.
                    existing["score"] = max(
                        existing["score"],
                        score
                    )

                    if (
                        len(snippet) >
                        len(existing["snippet"])
                    ):
                        existing["snippet"] = snippet

                    continue

                collected[clean_url] = {
                    "title": title,
                    "url": url,
                    "snippet": snippet,
                    "score": score,
                    "position": position
                }

                position += 1
                backend_count += 1

            app.logger.info(
                "Backend %s returned %s results",
                backend,
                backend_count
            )

            # Если уже набрали достаточно результатов,
            # не тратим время на остальные источники.
            if len(collected) >= MAX_RESULTS:
                break

        except Exception as exc:

            app.logger.warning(
                "Backend %s failed: %s",
                backend,
                str(exc)
            )

            # Ошибка одного источника не мешает
            # попробовать следующий.
            continue

    results = list(collected.values())

    # Для запроса YouTube официальный сайт
    # получает приоритет, если он найден.
    if is_youtube_query(query):

        for item in results:

            domain = urlsplit(
                item["url"]
            ).netloc.lower()

            if (
                domain == "youtube.com"
                or domain.endswith(".youtube.com")
            ):
                item["score"] += 100

    results.sort(
        key=lambda item: (
            -item["score"],
            item["position"]
        )
    )

    for item in results:
        item.pop("score", None)
        item.pop("position", None)

    return results[:MAX_RESULTS]


@app.get("/")
def index():

    query = request.args.get(
        "q",
        ""
    ).strip()

    if len(query) > MAX_QUERY_LENGTH:

        return render_template_string(
            HTML,
            query=query[:MAX_QUERY_LENGTH],
            results=[],
            error=(
                f"Запрос слишком длинный. "
                f"Максимум {MAX_QUERY_LENGTH} символов."
            )
        ), 400

    results = []
    error = None

    if query:

        try:
            results = run_search(query)

        except Exception:

            app.logger.exception(
                "Search request failed"
            )

            error = (
                "Поиск временно недоступен. "
                "Попробуй ещё раз немного позже."
            )

    return render_template_string(
        HTML,
        query=query,
        results=results,
        error=error
    )


@app.route("/api/search", methods=["GET", "POST"])
def api_search():

    if request.method == "POST":

        data = request.get_json(
            silent=True
        ) or {}

        query = str(
            data.get("q", "")
        ).strip()

    else:

        query = request.args.get(
            "q",
            ""
        ).strip()

    if not query:

        return jsonify({
            "ok": True,
            "query": "",
            "results": []
        })

    if len(query) > MAX_QUERY_LENGTH:

        return jsonify({
            "ok": False,
            "error": (
                f"Запрос слишком длинный. "
                f"Максимум {MAX_QUERY_LENGTH} символов."
            )
        }), 400

    try:

        results = run_search(query)

        return jsonify({
            "ok": True,
            "query": query,
            "results": results
        })

    except Exception:

        app.logger.exception(
            "API search request failed"
        )

        return jsonify({
            "ok": False,
            "error": (
                "Поиск временно недоступен. "
                "Попробуй позже."
            )
        }), 502


@app.get("/health")
def health():

    return jsonify({
        "ok": True,
        "service": "Goose Search"
    })


if __name__ == "__main__":

    port = int(
        os.environ.get("PORT", "5000")
    )

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )
