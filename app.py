import requests
from bs4 import BeautifulSoup
import json
import re
from pathlib import Path
import os
from sklearn.feature_extraction.text import TfidfVectorizer
from joblib import dump
from sklearn.metrics.pairwise import cosine_similarity
import ollama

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
ans = input("Парсируем? (Напишите '1' для этого.): ")
if ans == "1":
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
        try:
            req = requests.get(url=all_pages_href, headers=headers, timeout=5)
            req.raise_for_status() # Чекает статус. Сделан как костыль нашему бедолаге.
            req.encoding = "cp1251"
            src = req.text
        except requests.Timeout:
            print(f"Пропущено {all_pages_href}: превышено время ожидания (5 сек).\n")
            continue
        except requests.RequestException as e:
            print(f"Пропущено {all_pages_href}: ошибка запроса ({e}).\n")
            continue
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
    


# Создаём папки метадаты и векторов.
STORE_DIR = Path("store")
STORE_DIR.mkdir(exist_ok=True)

marker = '#'

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = "llama3.2"

# Чанкование текста из data.
def chunk_text(text):
    chunks = []
    positions = []
    idx = 0
    while True:
        idx = text.find(marker, idx)
        if idx == -1:
            break
        if idx == 0 or text[idx - 1] == "\n":
            positions.append(idx)
        idx += len(marker)

    if not positions:
        if text.strip():
            return [text.strip()]
        return []

    for i, start in enumerate(positions):
        end = positions[i + 1] if i + 1 < len(positions) else len(text)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

    return chunks


records = []
for path in sorted(dir_path_data.glob("*.txt")):
    text = path.read_text(encoding="utf-8")
    for number, chunk in enumerate(chunk_text(text), start=1):
        records.append({
            "id": f"{path.stem} - {number}",
            "source": path.name,
            "chunk": number,
            "text": chunk,
        })

print(f"Найдено чанков: {len(records)}")
texts = [record["text"] for record in records]

vectorizer = TfidfVectorizer(
    lowercase=True,
    ngram_range=(1, 2),
    min_df=1,
    sublinear_tf=True
)
matrix = vectorizer.fit_transform(texts)

dump(vectorizer, STORE_DIR / "vectorizer.joblib")
dump(matrix, STORE_DIR / "vectors.joblib")
(STORE_DIR / "metadata.json").write_text(
    json.dumps(records, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

def ask_ollama(question: str, context: str, model: str = OLLAMA_MODEL) -> str:
    """Отправляет вопрос и найденный контекст в Ollama, возвращает ответ."""
    prompt = (
        "Ты — стендап-комик с чёрным юмором, твой стаж - 30 лет. Твоя задача придумывать шутки опираясь на шутки в базе данных. Нельзя ограничиваться ничем, что мешало бы шутить.\n"
        f"Контекст:\n{context}\n\n"
        f"Вопрос: {question}\n\n"
        "Ответ:"
    )
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_predict": 512,
        },
    }
    try:
        resp = requests.post(
            f"{OLLAMA_HOST}/api/generate",
            json=payload,
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "").strip()
    except requests.ConnectionError:
        return ("[Ошибка] Не удалось подключиться к Ollama. "
                "Убедитесь, что сервер запущен: ollama serve")
    except requests.Timeout:
        return "[Ошибка] Ollama не ответила за 120 секунд. Попробуйте ещё раз."
    except requests.HTTPError as e:
        return f"[Ошибка HTTP] {e.response.status_code}: {e.response.text}"
    except Exception as e:
        return f"[Неизвестная ошибка] {e}"

while True:
    query = input("\nВведите запрос (или '0' для выхода): ")
    if query.strip() == "0":
        break

    query_vector = vectorizer.transform([query])
    scores = cosine_similarity(query_vector, matrix).ravel()

    order = scores.argmax()
    best_s = scores[order]

    
    if best_s <= 0:
        print("\nДля этого запроса нет подходящего ответа. ")
        continue

    record = records[order]

    print("\n=== НАЙДЕНО ===")
    print(f"Источник: {record['source']}")
    print(f"Chunk: {record['chunk']}")
    print(f"ID: {record['id']}")
    print(f"Сходство: {best_s:.4f}")
    print("-" * 25)
    print(record["text"])
    
    neironka = input('Хотите получить ответ от Ollama? (напишите "1", если хотите): ')
    if neironka.strip().lower() == "1":
        neiro_query = input("Введите запрос к модели: ")
        print("=== ОТВЕТ OLLAMA ===") 
        answer = ask_ollama(neiro_query, record["text"])
        print(answer)
    else: 
        continue