FROM python:3.11-slim

WORKDIR /app

# Установка зависимостей для компиляции tgcrypto
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Копирование зависимостей
COPY api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копирование кода
COPY scripts ./scripts/
COPY api/app.py .

# Создание папки для сессий
RUN mkdir -p /app/sessions

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "5000", "--workers", "1", "--loop", "uvloop", "--log-level", "info"]
