import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote

import requests
from flask import Flask, jsonify, render_template, request
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

API_KEYS = [
    os.getenv("REEF_API_KEY_1", "").strip(),
    os.getenv("REEF_API_KEY_2", "").strip(),
    os.getenv("REEF_API_KEY_3", "").strip(),
]
API_KEYS = [key for key in API_KEYS if key]

API_ENDPOINTS = {
    "Ozon": "https://api.reefapi.com/ozon/v1/search",
    "Wildberries": "https://api.reefapi.com/wildberries/v1/search",
    "Яндекс Маркет": "https://api.reefapi.com/yandex-market/v1/search",
}


def extract_products(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("results", "products", "items", "offers"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


def parse_price(product, marketplace):
    fields = (
        ("listed_price_rub", "price_rub", "price", "card_price_rub")
        if marketplace == "Ozon"
        else ("price", "price_rub", "listed_price_rub", "card_price_rub")
    )
    for field in fields:
        value = product.get(field)
        if value is None:
            continue
        try:
            if isinstance(value, dict):
                value = value.get("value") or value.get("amount")
            return float(str(value).replace(" ", "").replace(",", "").replace("₽", ""))
        except (ValueError, TypeError):
            continue
    return None


def normalize_product(product, marketplace):
    if marketplace == "Ozon":
        name = product.get("name") or product.get("title") or "Без названия"
        article = product.get("sku") or product.get("product_id") or ""
        url = product.get("url") or product.get("product_url") or product.get("link")
        if not url and article:
            url = "https://www.ozon.ru/search/?text=" + quote(str(article))
    elif marketplace == "Wildberries":
        name = product.get("title") or product.get("name") or "Без названия"
        article = product.get("product_id") or product.get("id") or ""
        url = product.get("url")
        if not url and article:
            url = f"https://www.wildberries.ru/catalog/{article}/detail.aspx"
    else:
        name = product.get("name") or product.get("title") or "Без названия"
        article = (
            product.get("sku_id")
            or product.get("product_id")
            or product.get("model_id")
            or ""
        )
        url = product.get("url") or product.get("product_url") or product.get("link")
        if not url and article:
            url = "https://market.yandex.ru/search?text=" + quote(str(article))

    return {
        "name": str(name),
        "price": parse_price(product, marketplace),
        "article": str(article),
        "market": marketplace,
        "url": url or "",
    }


def search_marketplace(marketplace, query):
    if not API_KEYS:
        return [], f"{marketplace}: не добавлены API-ключи в .env"

    url = API_ENDPOINTS[marketplace]
    last_error = "Неизвестная ошибка"

    for key in API_KEYS:
        payload = {"query": query}
        if marketplace in ("Ozon", "Яндекс Маркет"):
            payload["sort"] = "price_asc"

        try:
            response = requests.post(
                url,
                headers={
                    "x-api-key": key,
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=60,
            )
            try:
                result = response.json()
            except ValueError:
                last_error = f"{marketplace}: сервис вернул некорректный ответ"
                continue

            error = result.get("error") if isinstance(result, dict) else None
            error_text = str(error).upper()
            if (
                "QUOTA_EXCEEDED" in error_text
                or "INSUFFICIENT_CREDITS" in error_text
                or response.status_code == 402
            ):
                last_error = f"{marketplace}: закончились кредиты API"
                continue

            if not response.ok or not isinstance(result, dict) or not result.get("ok"):
                if isinstance(error, dict):
                    last_error = str(error.get("message") or error.get("code") or "ошибка API")
                else:
                    last_error = f"{marketplace}: ошибка API ({response.status_code})"
                break

            data = result.get("data", {})
            products = extract_products(data)
            return [normalize_product(p, marketplace) for p in products if isinstance(p, dict)], None

        except requests.RequestException as exc:
            last_error = f"{marketplace}: не удалось подключиться к API"
            break

    return [], last_error


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/search")
def api_search():
    print("КНОПКА ПОИСКА НАЖАТА")
    body = request.get_json(silent=True) or {}
    query = str(body.get("query", "")).strip()

    if not query:
        return jsonify({"error": "Введи название товара."}), 400
    if len(query) > 160:
        return jsonify({"error": "Слишком длинный поисковый запрос."}), 400
    if not API_KEYS:
        return jsonify({
            "error": "Не найдены API-ключи. Создай файл .env по примеру .env.example и добавь ключ Reef API."
        }), 400

    products = []
    errors = []

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(search_marketplace, market, query): market
            for market in API_ENDPOINTS
        }
        for future in as_completed(futures):
            try:
                found, error = future.result()
                products.extend(found)
                if error:
                    errors.append(error)
            except Exception:
                errors.append(f"{futures[future]}: внутренняя ошибка поиска")

    products.sort(key=lambda item: item["price"] if item["price"] is not None else float("inf"))
    return jsonify({"products": products, "errors": errors})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
