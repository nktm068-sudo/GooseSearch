
import os
import re
import logging

from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from flask import (
    Flask,
    request,
    jsonify,
    render_template_string,
    send_file
)

from ddgs import DDGS


app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
app.logger.setLevel(logging.INFO)

MAX_QUERY_LENGTH = 200
MAX_RESULTS = 10
SEARCH_TIMEOUT = 20

GOOSE_IMAGE = Path(__file__).parent / "goose.png"


HTML = r"""
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <title>Goose Search</title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            min-height: 100vh;
            background: #101114;
            color: #f5f5f5;
            font-family: Arial, sans-serif;
        }

        .container {
            width: min(850px, 92%);
            margin: 0 auto;
            padding-top: 85px;
        }

        .logo {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 14px;
            font-size: 46px;
            font-weight: bold;
            margin-bottom: 12px;
        }

        .logo img {
            width: 65px;
            height: 65px;
            object-fit: contain;
        }

        .subtitle {
            text-align: center;
            color: #999;
            margin-bottom: 35px;
        }

        .search-box {
            display: flex;
            gap: 10px;
            padding: 8px;
            background: #191b20;
            border: 1px solid #30333a;
            border-radius: 16px;
        }

        .search-box input {
            flex: 1;
            min-width: 0;
            padding: 13px;
            background: transparent;
            color: white;
            border: none;
            outline: none;
            font-size: 16px;
        }

        .search-box button {
            padding: 0 23px;
            border: none;
            border-radius: 11px;
            background: #f28c28;
            color: #171717;
            font-weight: bold;
            cursor: pointer;
        }

        .search-box button:hover {
            background: #d9781c;
        }

        .results {
            margin-top: 35px;
        }

        .result {
            padding: 18px;
            margin-bottom: 14px;
            background: #191b20;
            border: 1px solid #292c33;
            border-radius: 13px;
        }

        .result a {
            color: #f28c28;
            font-size: 19px;
            font-weight: bold;
            text-decoration: none;
        }

        .result a:hover {
            text-decoration: underline;
        }

        .result-url {
            margin-top: 8px;
            color: #8dbb8d;
            font-size: 12px;
            overflow-wrap: anywhere;
        }

        .result-description {
            margin-top: 10px;
            color: #c4c6cc;
            line-height: 1.5;
            font-size: 14px;
        }

        .message {
            margin-top: 25px;
            padding: 18px;
            text-align: center;
            background: #191b20;
            border-radius: 12px;
            color: #aaa;
        }

        .footer {
            margin-top: 45px;
            padding-bottom: 25px;
            text-align: center;
            color: #666;
            font-size: 12px;
        }

        @media (max-width: 550px) {
            .container {
                padding-top: 45px;
            }

            .logo {
                font-size: 36px;
            }

            .logo img {
                width: 48px;
                height: 48px;
            }

            .search-box button {
                padding: 0 14px;
            }
        }
    </style>
</head>

<body>

<div class="container">

    <div class="logo">
        <img
            src="/goose.png"
            alt="Goose Search"
        >
        <span>Goose Search</span>
    </div>

    <div class="subtitle">
        Поиск в интернете
    </div>

    <form class="search-box" method="GET" action="/">
        <input
            type="text"
            name="q"
            placeholder="Что будем искать?"
            value="{{ query }}"
            maxlength="200"
            autocomplete="off"
            autofocus
        >

        <button type="submit">
            Найти
        </button>
    </form>

    <div class="results">

        {% if error %}
            <div class="message">
                {{ error }}
            </div>
        {% endif %}

        {% if results %}
            {% for item in results %}

                <div class="result">

                    <a
                        href="{{ item.url }}"
                        target="_blank"
                        rel="noopener noreferrer"
                    >
                        {{ item.title }}
                    </a>

                    <div class="result-url">
                        {{ item.url }}
                    </div>

                    <div class="result-description">
                        {{ item.description }}
                    </div>

                </div>

            {% endfor %}
        {% elif query and not error %}
            <div class="message">
                Ничего не найдено.
            </div>
        {% endif %}

    </div>

    <div class="footer">
        Goose Search · Поиск работает на базе Яндекса
    </div>

</div>

</body>
</html>
"""


@app.route("/goose.png", methods=["GET"])
def goose_image():

    if not GOOSE_IMAGE.is_file():
        return "Изображение goose.png не найдено", 404

    return send_file(
        GOOSE_IMAGE,
        mimetype="image/png",
        conditional=True
    )


def clean_url(url):

    if not url:
        return ""

    try:
        parts = urlsplit(url)

        return urlunsplit((
            parts.scheme,
            parts.netloc,
            parts.path,
            parts.query,
            ""
        ))

    except Exception:
        return url


def search_web(query):

    results = []

    try:
        with DDGS(timeout=SEARCH_TIMEOUT) as ddgs:

            search_results = ddgs.text(
                query,
                max_results=MAX_RESULTS,
                backend="yandex"
            )

            for item in search_results:

                title = item.get("title", "")
                url = clean_url(item.get("href", ""))
                description = item.get("body", "")

                if not title or not url:
                    continue

                if not url.startswith(("http://", "https://")):
                    continue

                results.append({
                    "title": title,
                    "url": url,
                    "description": description
                })

        return results, None

    except Exception as error:

        app.logger.exception(
            "Search error: %s",
            error
        )

        return [], (
            "Поиск временно недоступен. "
            "Попробуй ещё раз немного позже."
        )


@app.route("/", methods=["GET"])
def home():

    query = request.args.get("q", "").strip()

    results = []
    error = None

    if query:

        if len(query) > MAX_QUERY_LENGTH:
            error = "Слишком длинный поисковый запрос."

        else:
            results, error = search_web(query)

    return render_template_string(
        HTML,
        query=query,
        results=results,
        error=error
    )


@app.route("/api/search", methods=["GET"])
def api_search():

    query = request.args.get("q", "").strip()

    if not query:
        return jsonify({
            "error": "Пустой поисковый запрос",
            "results": []
        }), 400

    if len(query) > MAX_QUERY_LENGTH:
        return jsonify({
            "error": "Слишком длинный запрос",
            "results": []
        }), 400

    results, error = search_web(query)

    return jsonify({
        "query": query,
        "results": results,
        "error": error
    })


@app.route("/health", methods=["GET"])
def health():

    return jsonify({
        "status": "ok",
        "service": "Goose Search"
    })


if __name__ == "__main__":

    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False,
        threaded=True
    )
