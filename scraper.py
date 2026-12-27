import re

import requests

from stores import find_store

HEADERS = {"User-Agent": "price-monitor/0.1"}

def clean_price(price_text: str) -> float:
    first_line = price_text.strip().split('\n')[0]
    clean_text = re.sub(r'[^\d.,]', '', first_line)
    
    if ',' in clean_text and '.' in clean_text:
        clean_text = clean_text.replace('.', '').replace(',', '.')
    elif ',' in clean_text:
        clean_text = clean_text.replace(',', '.')
    elif re.fullmatch(r'\d{1,3}(\.\d{3})+', clean_text):
        # doar puncte, urmate de cate 3 cifre: separatori de mii (1.299 = 1299)
        clean_text = clean_text.replace('.', '')
    return float(clean_text)

def scrape_product_price(url: str) -> float:
    store = find_store(url)
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    return store.get_price(response.text)
