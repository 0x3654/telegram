FROM python:3.11-slim

WORKDIR /app

# Установка зависимостей для компиляции tgcrypto
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Установка Python зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копирование скриптов и API
COPY scripts/ ./scripts/
COPY app.py ./

# Создание папки для сессий
RUN mkdir -p /app/sessions
