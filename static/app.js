const form = document.getElementById("search-form");
const input = document.getElementById("query");
const button = document.getElementById("search-button");
const statusBox = document.getElementById("status");
const resultsBox = document.getElementById("results");
const errorsBox = document.getElementById("errors");
const filter = document.getElementById("market-filter");
const count = document.getElementById("result-count");
const sortOrder = document.getElementById("sort-order");

let products = [];

function setStatus(title, subtitle, loading = false) {
  statusBox.className = "status" + (loading ? " loading" : "");
  statusBox.innerHTML = `<div class="status-icon">${loading ? "◌" : "✦"}</div><strong>${title}</strong><span>${subtitle}</span>`;
  statusBox.style.display = "flex";
}

function money(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "Цена не указана";
  return new Intl.NumberFormat("ru-RU", {maximumFractionDigits: 0}).format(value) + " ₽";
}

function renderProducts() {
  const selected = filter.value;

const visible = products
    .filter(p => selected === "Все" || p.market === selected)
    .sort((a, b) => {
        if (a.price == null) return 1;
        if (b.price == null) return -1;

        if (sortOrder.value === "price-desc") {
            return Number(b.price) - Number(a.price);
        }

        return Number(a.price) - Number(b.price);
    });
  count.textContent = `${visible.length} ${visible.length === 1 ? "товар" : "товаров"}`;
  resultsBox.innerHTML = "";

  if (!visible.length) {
    setStatus(products.length ? "В этой категории ничего нет" : "Ничего не найдено", products.length ? "Выбери другой маркетплейс." : "Попробуй изменить поисковый запрос.");
    return;
  }

  statusBox.style.display = "none";
  for (const product of visible) {
    const card = document.createElement("article");
    card.className = "product-card";

    const left = document.createElement("div");
    const name = document.createElement("div");
    name.className = "product-name";
    name.textContent = product.name || "Без названия";

    const meta = document.createElement("div");
    meta.className = "product-meta";
    const market = document.createElement("span");
    market.className = "market-tag";
    market.textContent = product.market;
    meta.appendChild(market);
    if (product.article) {
      const article = document.createElement("span");
      article.textContent = "Артикул: " + product.article;
      meta.appendChild(article);
    }
    left.append(name, meta);

    const right = document.createElement("div");
    right.className = "product-right";
    const price = document.createElement("div");
    price.className = "price";
    price.textContent = money(product.price);
    right.appendChild(price);

    if (product.url) {
      const link = document.createElement("a");
      link.className = "open-link";
      link.href = product.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Открыть товар ↗";
      right.appendChild(link);
    }
    card.append(left, right);
    resultsBox.appendChild(card);
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const query = input.value.trim();
  if (!query) {
    input.focus();
    setStatus("Введи название товара", "Например: смартфон, кроссовки или наушники.");
    return;
  }

  button.disabled = true;
  button.textContent = "Ищем...";
  resultsBox.innerHTML = "";
  errorsBox.textContent = "";
  setStatus("Ищем товары...", "Проверяем Ozon, Wildberries и Яндекс Маркет.", true);

  try {
    const response = await fetch("/api/search", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({query})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Не удалось выполнить поиск.");

    products = data.products || [];
    products.sort((a, b) => {
      if (a.price == null) return 1;
      if (b.price == null) return -1;
      return a.price - b.price;
    });
    errorsBox.textContent = (data.errors || []).join(" • ");
    renderProducts();
  } catch (error) {
    products = [];
    count.textContent = "0 товаров";
    setStatus("Не получилось выполнить поиск", error.message);
  } finally {
    button.disabled = false;
    button.innerHTML = "<span>⚡</span> Найти";
  }
});

filter.addEventListener("change", renderProducts);
sortOrder.addEventListener("change", renderProducts);
