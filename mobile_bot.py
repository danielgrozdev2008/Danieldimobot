import json
import os
import re
import time
import requests
from bs4 import BeautifulSoup

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
SEEN_FILE = "seen_ads.json"

MAX_PRICE_EUR = 2500  # Максимална цена в евро (можеш да я сменяш по всяко време)

SEARCHES = [
    {"name": "BMW 3-серия", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/bmw/3-seriya?sort=6", "year_from": 2005, "year_to": 2010},
    {"name": "VW Golf", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/vw/golf?sort=6", "year_from": 2006, "year_to": 2010},
    {"name": "VW Golf Plus", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/vw/golf-plus?sort=6", "year_from": 2006, "year_to": 2010},
    {"name": "VW Passat", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/vw/passat?sort=6", "year_from": 2006, "year_to": 2010},
    {"name": "Toyota Avensis", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/toyota/avensis?sort=6", "year_from": 2005, "year_to": 2009},
    {"name": "Toyota Corolla Verso", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/toyota/corolla-verso?sort=6", "year_from": 2005, "year_to": 2009},
    {"name": "Opel Antara", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/opel/antara?sort=6", "year_from": 2007, "year_to": 2014},
    {"name": "Opel Insignia", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/opel/insignia?sort=6", "year_from": 2007, "year_to": 2014},
    {"name": "Opel Astra", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/opel/astra?sort=6", "year_from": 2011, "year_to": 2014},
    {"name": "Peugeot 407", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/peugeot/407?sort=6", "year_from": 2006, "year_to": 2008},
    {"name": "Peugeot 308", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/peugeot/308?sort=6", "year_from": 2009, "year_to": 2014},
    {"name": "Chevrolet Captiva", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/chevrolet/captiva?sort=6", "year_from": 2007, "year_to": 2010},
    {"name": "Citroen C5", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/citroen/c5?sort=6", "year_from": 2008, "year_to": 2014},
    {"name": "Ford Mondeo", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/ford/mondeo?sort=6", "year_from": 2008, "year_to": 2014},
    {"name": "Ford Focus", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/ford/focus?sort=6", "year_from": 2011, "year_to": 2014},
    {"name": "Ford C-Max", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/ford/c-max?sort=6", "year_from": 2012, "year_to": 2015},
    {"name": "Ford B-Max", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/ford/b-max?sort=6", "year_from": 2012, "year_to": 2015},
    {"name": "Mitsubishi Outlander", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/mitsubishi/outlander?sort=6", "year_from": 2007, "year_to": 2010},
    {"name": "Skoda Octavia", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/skoda/octavia?sort=6", "year_from": 2009, "year_to": 2012},
    {"name": "Skoda Superb", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/skoda/superb?sort=6", "year_from": 2009, "year_to": 2012},
    {"name": "Skoda Fabia", "url": "https://www.mobile.bg/obiavi/avtomobili-dzhipove/skoda/fabia?sort=6", "year_from": 2009, "year_to": 2012},
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "bg-BG,bg;q=0.9,en;q=0.8",
}


def load_seen_ads():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_seen_ads(seen_ids):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen_ids), f, ensure_ascii=False, indent=2)


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    r = requests.post(url, data=payload, timeout=15)
    r.raise_for_status()


def extract_year(text):
    match = re.search(r"\b(19\d{2}|20[0-2]\d)\s*г\.?", text)
    if match:
        return int(match.group(1))
    return None


def parse_number(num_str):
    num_str = re.sub(r"[.,]\d{1,2}$", "", num_str.strip())
    digits = re.sub(r"[^\d]", "", num_str)
    return int(digits) if digits else None


def extract_price_eur(price_text):
    # Търси цена в евро (€, EUR, евро)
    eur_match = re.search(r"(\d[\d\s.,]*)\s*(?:€|eur|евро)", price_text, re.I)
    if eur_match:
        return parse_number(eur_match.group(1))

    # Ако е посочена само в лева, обръща я в евро
    bgn_match = re.search(r"(\d[\d\s.,]*)\s*(?:лв\.?|bgn)", price_text, re.I)
    if bgn_match:
        bgn_val = parse_number(bgn_match.group(1))
        return round(bgn_val / 1.95583) if bgn_val is not None else None

    return None


def fetch_listings(search_url):
    response = requests.get(search_url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    response.encoding = response.apparent_encoding or "utf-8"

    soup = BeautifulSoup(response.text, "html.parser")
    listings = {}

    for a_tag in soup.find_all("a", href=re.compile(r"/obiava-\d+")):
        href = a_tag.get("href", "")
        match = re.search(r"/obiava-(\d+)", href)
        if not match:
            continue

        ad_id = match.group(1)
        if ad_id in listings:
            continue

        full_url = (
            href
            if href.startswith("http")
            else f"https:{href}"
            if href.startswith("//")
            else f"https://www.mobile.bg{href}"
        )

        container = a_tag.find_parent("div", class_=re.compile(r"item", re.I)) or a_tag.parent
        container_text = container.get_text(" ", strip=True) if container else ""

        title = a_tag.get_text(" ", strip=True)
        if not title and container:
            title_tag = container.find("a", class_=re.compile(r"title", re.I))
            title = title_tag.get_text(" ", strip=True) if title_tag else "Нова обява"

        price = "Непосочена цена"
        if container:
            price_tag = container.find(class_=re.compile(r"price", re.I))
            if price_tag:
                price = " ".join(price_tag.get_text(" ", strip=True).split())

        listings[ad_id] = {
            "title": title or "Нова обява",
            "price": price,
            "price_eur": extract_price_eur(price),
            "year": extract_year(container_text),
            "url": full_url,
        }

    return listings


def main():
    seen_ads = load_seen_ads()
    first_run = len(seen_ads) == 0
    new_found = False

    for item in SEARCHES:
        try:
            current_ads = fetch_listings(item["url"])
        except Exception as e:
            print(f"[Грешка при {item['name']}]: {e}")
            time.sleep(1.5)
            continue

        for ad_id, ad in current_ads.items():
            if ad_id in seen_ads:
                continue

            seen_ads.add(ad_id)
            new_found = True

            if first_run:
                continue

            year = ad["year"]
            price_eur = ad["price_eur"]

            if (
                year is not None
                and item["year_from"] <= year <= item["year_to"]
                and price_eur is not None
                and price_eur <= MAX_PRICE_EUR
            ):
                msg = (
                    f"🚗 <b>Нова обява: {item['name']}</b>\n\n"
                    f"<b>{ad['title']}</b>\n"
                    f"📅 Година: {year} г.\n"
                    f"💰 Цена: {ad['price']}\n"
                    f"🔗 {ad['url']}"
                )
                try:
                    send_telegram(msg)
                    time.sleep(0.5)
                except Exception as e:
                    print(f"[Грешка при Telegram]: {e}")

        time.sleep(1.5)

    if first_run:
        save_seen_ads(seen_ads)
        send_telegram(
            f"✅ Ботът за Mobile.bg е активен (до {MAX_PRICE_EUR} €)!\n"
            f"Следя {len(SEARCHES)} модела (записани {len(seen_ads)} текущи обяви)."
        )
    elif new_found:
        save_seen_ads(seen_ads)


if __name__ == "__main__":
    main()
