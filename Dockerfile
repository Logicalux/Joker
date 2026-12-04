FROM python:3.11-slim
WORKDIR /ai_joker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "app.py"]