# Telegram Manager

**MTProto Transport Layer** — REST API and MCP server for Telegram management via user account.

**[🇬🇧 English](#english) | [🇷🇺 Русский](#русский)**

---

<a name="english"></a>
## English

## Overview

Telegram Manager provides a transport layer that bridges HTTP-based applications with Telegram's native MTProto protocol. Unlike Bot API, this solution operates with full user account capabilities.

**Architecture:**
```
┌─────────────┐     HTTP      ┌──────────────┐    MTProto    ┌────────────────┐
│   Client    │ ───────────▶  │   Pyrogram   │ ───────────▶  │ Telegram Cloud │
│ (REST/MCP)  │               │  Transport   │               │                │
└─────────────┘               └──────────────┘               └────────────────┘
```

**Key Capabilities:**
- Full user account access (messages, chats, files, channels)
- REST API for standard integrations
- MCP (Model Context Protocol) for LLM applications
- No Bot API limitations

**Use Cases:**
- Enterprise messaging integration
- Automated message processing and cleanup
- AI/LLM-powered Telegram assistants
- Custom Telegram management tools

## Project Structure

```
telegram/
├── api/                    # REST API service
│   ├── Dockerfile
│   ├── app.py              # FastAPI application
│   └── requirements.txt    # API dependencies
├── mcp/                    # MCP server for LLM
│   ├── Dockerfile
│   ├── telegram_mcp_server.py
│   └── requirements.txt    # MCP dependencies
├── scripts/
│   └── telegram_client.py  # Base Telegram client
├── sessions/               # Telegram sessions (auto-created)
├── docker-compose.yml      # Docker services
├── .env                    # Configuration (create from .env.example)
└── README.md
```

## Quick Start - API

### Z.AI API (Optional)

If you want to use Z.AI models in OpenWebUI:

```bash
# Add to .env (get key from Claude Desktop Cursor settings)
ZAI_API_KEY=your_zai_api_key
ZAI_API_BASE_URL=https://openai.z.ai/v1
```

Then in OpenWebUI:
- Settings → Connections → OpenAI
- Base URL: `https://openai.z.ai/v1`
- API Key: your Z.AI API key

## Quick Start - API

```bash
# 1. Copy configuration template
cp .env.example .env

# 2. Edit .env
vi .env
```

Configure in `.env`:
```bash
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
API_SECRET_KEY=random_secret_key_for_api
TELEGRAM_SESSION_NAME=cleanup  # Optional, default: cleanup
```

```bash
# 3. Start API
docker-compose up -d

# 4. Check status
docker-compose ps

# 5. View API logs
docker-compose logs -f telegram-api
```

API available at `http://localhost:5001`

## Quick Start - MCP

```bash
# 1. Create MCP catalog directory (first time only)
mkdir -p ~/.docker/mcp/catalogs

# 2. Copy catalog file
cp mcp/telegram-mcp.yaml ~/.docker/mcp/catalogs/

# 3. Build MCP image
docker build -f mcp/Dockerfile -t telegram-telegram-mcp:latest .

# 4. Enable server in Docker MCP Toolkit
docker mcp server enable telegram-mcp

# 5. Set credentials
docker mcp secret set telegram.api_id your_api_id
docker mcp secret set telegram.api_hash your_api_hash

# 6. Restart Docker Desktop and MCP client
```

**Note:** First-time Telegram authorization is only available through the API (Swagger UI at http://localhost:5001/docs). Use `/auth/send-code` and `/auth/sign-in` endpoints.

## REST API

### Interactive Documentation (Swagger UI)

FastAPI automatically generates interactive documentation:

- **Swagger UI**: http://localhost:5001/docs
- **ReDoc**: http://localhost:5001/redoc
- **OpenAPI JSON**: http://localhost:5001/openapi.json

**Swagger UI features:**
- Browse all endpoints
- Test API directly in browser
- View request/response schemas
- Auto-insert Authorization header

### Authentication

All API endpoints (except `/health`, `/auth/*`) require authorization:

```
Authorization: Bearer your_API_SECRET_KEY_from_.env
```

### Main Endpoints

#### Authentication
```
POST /auth/send-code     # Step 1: Send code to phone
POST /auth/sign-in       # Step 2: Enter code (and password if 2FA)
GET  /auth/check         # Check authorization status
DELETE /auth/reset       # Delete session
```

#### Chat Operations
```
GET    /api/chats                    # List all chats
GET    /api/messages/{chat_id}        # Get messages
POST   /api/messages/{chat_id}/send    # Send text
POST   /api/messages/{chat_id}/send-document  # Send file
POST   /api/messages/{chat_id}/send-photo     # Send photo
POST   /api/messages/{chat_id}/send-video    # Send video
```

#### Message Deletion
```
POST   /api/messages/{chat_id}/delete           # Delete by IDs
POST   /api/messages/{chat_id}/delete-by-pattern  # Delete by pattern
GET    /api/messages/{chat_id}/old               # Oldest messages
GET    /api/messages/{chat_id}/{id}/download    # Download media
```

#### Information
```
GET    /api/messages/{chat_id}/{id}      # Message info
GET    /api/messages/{chat_id}/old       # N oldest messages
```

See Swagger UI for usage examples.

## Management

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# Rebuild images
docker-compose build

# View API logs
docker-compose logs -f telegram-api

# Restart service
docker-compose restart telegram-api
```

## Resource Usage

| Service | RAM (idle) | Disk | Notes |
|---------|------------|------|-------|
| telegram-api | ~68 MB | 156 MB | REST API, 1 worker |
| telegram-mcp | ~68 MB | 163 MB | MCP server, ephemeral (runs only during requests) |

## Security

- API protected by `API_SECRET_KEY` from `.env`
- Telegram sessions stored in `sessions/` (gitignored)
- Use HTTPS in production
- Change `API_SECRET_KEY` before deployment

## Additional Resources

- [Pyrogram Documentation](https://docs.pyrogram.org/)
- [Telegram API](https://core.telegram.org/api)
- [MCP Protocol](https://modelcontextprotocol.io/)

---

<a name="русский"></a>
## Русский

## Обзор

Telegram Manager — это транспортный слой для взаимодействия HTTP-приложений с нативным протоколом Telegram MTProto. В отличие от Bot API, это решение работает с полными возможностями пользовательского аккаунта.

**Архитектура:**
```
┌─────────────┐     HTTP      ┌──────────────┐    MTProto    ┌────────────────┐
│   Клиент    │ ───────────▶  │   Pyrogram   │ ───────────▶  │ Telegram Cloud │
│ (REST/MCP)  │               │  Транспорт   │               │                │
└─────────────┘               └──────────────┘               └────────────────┘
```

**Ключевые возможности:**
- Полный доступ к аккаунту (сообщения, чаты, файлы, каналы)
- REST API для стандартных интеграций
- MCP (Model Context Protocol) для LLM приложений
- Без ограничений Bot API

**Сценарии использования:**
- Корпоративные мессенджер-интеграции
- Автоматизация обработки и очистки сообщений
- AI/LLM-ассистенты для Telegram
- Кастомные инструменты управления Telegram

## Структура проекта

```
telegram/
├── api/                    # REST API сервис
│   ├── Dockerfile
│   ├── app.py              # FastAPI приложение
│   └── requirements.txt    # Зависимости API
├── mcp/                    # MCP сервер для LLM
│   ├── Dockerfile
│   ├── telegram_mcp_server.py
│   └── requirements.txt    # Зависимости MCP
├── scripts/
│   └── telegram_client.py  # Базовый Telegram клиент
├── sessions/               # Telegram сессии (автосоздание)
├── docker-compose.yml      # Docker сервисы
├── .env                    # Конфигурация (создать из .env.example)
└── README.md
```

## Быстрый старт - API

```bash
# 1. Скопируйте шаблон конфигурации
cp .env.example .env

# 2. Отредактируйте .env
vi .env
```

Заполните в `.env`:
```bash
TELEGRAM_API_ID=ваш_api_id
TELEGRAM_API_HASH=ваш_api_hash
API_SECRET_KEY=случайный_секретный_ключ
TELEGRAM_SESSION_NAME=cleanup  # Опционально, по умолчанию: cleanup
```

### 2. Z.AI API (Опционально)

Для использования Z.AI моделей в OpenWebUI:

```bash
# Добавить в .env (ключ из настроек Claude Desktop Cursor)
ZAI_API_KEY=ваш_zai_api_key
ZAI_API_BASE_URL=https://openai.z.ai/v1
```

Затем в OpenWebUI:
- Settings → Connections → OpenAI
- Base URL: `https://openai.z.ai/v1`
- API Key: ваш Z.AI API key

```bash
# 3. Запустить API
docker-compose up -d

# 4. Проверить статус
docker-compose ps

# 5. Просмотреть логи API
docker-compose logs -f telegram-api
```

API доступно по адресу `http://localhost:5001`

## Быстрый старт - MCP

```bash
# 1. Создать каталог MCP (первый раз)
mkdir -p ~/.docker/mcp/catalogs

# 2. Скопировать файл каталога
cp mcp/telegram-mcp.yaml ~/.docker/mcp/catalogs/

# 3. Собрать MCP образ
docker build -f mcp/Dockerfile -t telegram-telegram-mcp:latest .

# 4. Включить сервер в Docker MCP Toolkit
docker mcp server enable telegram-mcp

# 5. Установить credentials
docker mcp secret set telegram.api_id ваш_api_id
docker mcp secret set telegram.api_hash ваш_api_hash

# 6. Перезапустите Docker Desktop и MCP клиент
```

**Примечание:** Первичная авторизация в Telegram доступна только через API (Swagger UI по адресу http://localhost:5001/docs). Используйте endpoints `/auth/send-code` и `/auth/sign-in`.

## REST API

### Интерактивная документация (Swagger UI)

FastAPI автоматически генерирует интерактивную документацию:

- **Swagger UI**: http://localhost:5001/docs
- **ReDoc**: http://localhost:5001/redoc
- **OpenAPI JSON**: http://localhost:5001/openapi.json

**Возможности Swagger UI:**
- Просмотр всех endpoints
- Тестирование API прямо в браузере
- Просмотр схем запросов/ответов
- Автоматическая вставка Authorization header

### Авторизация

Все API endpoints (кроме `/health`, `/auth/*`) требуют авторизацию:

```
Authorization: Bearer ваш_API_SECRET_KEY_из_.env
```

### Основные endpoints

#### Авторизация
```
POST /auth/send-code     # Шаг 1: Отправить код на телефон
POST /auth/sign-in       # Шаг 2: Ввести код (и пароль если 2FA)
GET  /auth/check         # Проверить статус авторизации
DELETE /auth/reset       # Удалить сессию
```

#### Работа с чатами
```
GET    /api/chats                    # Список всех чатов
GET    /api/messages/{chat_id}        # Получить сообщения
POST   /api/messages/{chat_id}/send    # Отправить текст
POST   /api/messages/{chat_id}/send-document  # Отправить файл
POST   /api/messages/{chat_id}/send-photo     # Отправить фото
POST   /api/messages/{chat_id}/send-video    # Отправить видео
```

#### Удаление сообщений
```
POST   /api/messages/{chat_id}/delete           # Удалить по ID
POST   /api/messages/{chat_id}/delete-by-pattern  # Удалить по паттерну
GET    /api/messages/{chat_id}/old               # Самые старые сообщения
GET    /api/messages/{chat_id}/{id}/download    # Скачать медиа
```

#### Информация
```
GET    /api/messages/{chat_id}/{id}      # Информация о сообщении
GET    /api/messages/{chat_id}/old       # N самых старых
```

Примеры использования смотрите в Swagger UI.

## Управление

```bash
# Запустить все сервисы
docker-compose up -d

# Остановить все сервисы
docker-compose down

# Пересобрать образы
docker-compose build

# Просмотреть логи API
docker-compose logs -f telegram-api

# Перезапустить сервис
docker-compose restart telegram-api
```

## Использование ресурсов

| Сервис | RAM (idle) | Диск | Заметки |
|---------|------------|------|---------|
| telegram-api | ~68 MB | 156 MB | REST API, 1 worker |
| telegram-mcp | ~68 MB | 163 MB | MCP сервер, временный (работает только во время запросов) |

## Безопасность

- API защищён `API_SECRET_KEY` из `.env`
- Telegram сессии сохраняются в `sessions/` (в gitignore)
- Используйте HTTPS в production
- Измените `API_SECRET_KEY` перед деплоем

## Дополнительные ресурсы

- [Документация Pyrogram](https://docs.pyrogram.org/)
- [Telegram API](https://core.telegram.org/api)
- [MCP Protocol](https://modelcontextprotocol.io/)
