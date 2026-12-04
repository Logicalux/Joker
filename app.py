import requests
from bs4 import BeautifulSoup
import json
import re
from pathlib import Path

# Создаём папки с будующими файлами.
dir_path_html = Path("html")
dir_path_html.mkdir(exist_ok=True)
dir_path_html_pages = Path("html/pages")
dir_path_html_pages.mkdir(exist_ok=True)
dir_path_json = Path("json")
dir_path_json.mkdir(exist_ok=True)
dir_path_data = Path("data")
dir_path_data.mkdir(exist_ok=True)

# Вводим адрес и заголовки. Последнее для имитации пользователя.
url = "https://black-humor.ru/anecdots/anecdots01.shtml"
headers = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/154.0.0.0 YaBrowser/26.11.0.0 Safari/537.36"
    }

# Делаем get-запрос на сайт и сохраняем возврат в виде файла.
req = requests.get(url=url, headers=headers)
req.encoding = "cp1251" # Критически важная строка для раскодировки с windows-1251.
src = req.text
with open("html/index.html", "w") as file:
    file.write(src)
    
# Работаем с самим файлом.
with open("html/index.html") as file:
    src = file.read()
    
# Создаём объект BeautifulSoup для работы с ним. АААААААААААААААА, НЕ ХОЧУ RE!!!
    soup = BeautifulSoup(src, "lxml")
    pattern = re.compile(r"^anecdots\d*\.shtml$")
    dict_of_pages = {}
    
# Перебираем всё через паттерн re, чтобы найти только нужные элементы (система тегов и классов страдает у исходника).
    for a in soup.find_all("a", href=pattern):
        text = a.text.strip()
        if not text: # Фикс: Среди тегов <a> есть такой, который содержит повторно ссылку, но без текста. Избыточный.
            continue
        href = a.get("href")
        full_url = "https://black-humor.ru/anecdots/" + href
        dict_of_pages[text] = full_url
    
# Создаём json-файл для сброса полученных url нужных страниц и продолжаем работу с ним.
with open("json/dict_of_pages.json", "w") as file:
    json.dump(dict_of_pages, file, indent=4, ensure_ascii=True)
with open("json/dict_of_pages.json") as file:
    all_pages = json.load(file)

# Начинаем работу с страницами. Перебор через for каждой страницы и операции с ней.
# Счётчик для удобства. Паузы для стабильности.
count = len(all_pages)
for all_pages_name, all_pages_href in all_pages.items():
    req = requests.get(url=all_pages_href, headers=headers)
    req.encoding = "cp1251"
    src = req.text
    with open(f"html/pages/page_{count}.html", "w") as file:
        file.write(src)
    with open(f"html/pages/page_{count}.html", ) as file:
        src = file.read()
            
# Готовим суп из шуток.
    soup = BeautifulSoup(src, "lxml")
    all_jokes = soup.find("div")
    jokes = []
    for j in all_jokes.find_all("p"):
        text = j.get_text(strip=True)
        if not text or text == "&nbsp;":
            continue
        if text.startswith("[") and text.endswith("]"):
            continue
        if "Пластилинов" in text or "2001-2012" in text or "Черный юмор" in text:
            continue
        jokes.append(f"# {text}")
    
    with open(f"data/jokes_{count}.txt", "w") as file:
        file.write("\n\n".join(jokes))
    count -= 1