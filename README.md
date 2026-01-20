# Telegram Manager

Управление Telegram через CLI и REST API.

## 📁 Структура проекта

```
telegram/
├── scripts/                # Все скрипты
│   ├── telegram_client.py  # Базовый класс для Telegram
│   ├── cleanup.py          # Очистка по паттерну
│   ├── list_chats.py       # Список чатов
│   ├── read_messages.py    # Чтение сообщений
│   ├── delete_by_id.py     # Удаление по ID
│   ├── show_old_messages.py# Старые сообщения
│   └── test_connection.py  # Тест подключения
├── sessions/               # Telegram сессии (автосоздание)
├── app.py                  # REST API приложение
├── requirements.txt        # Python зависимости
├── Dockerfile              # Docker образ
├── docker-compose.yml      # Docker сервисы
├── .env                    # Конфигурация (из .env.example)
└── README.md
```

## 🚀 Быстрый старт

### 1. Настройка

```bash
# Скопируйте шаблон настроек
cp .env.example .env

# Отредактируйте .env
vi .env
```
Заполните в `.env`:
```bash
TELEGRAM_API_ID=ваш_id
TELEGRAM_API_HASH=ваш_hash
```

### 2. Использование CLI скриптов
## 🛠️ Скрипты

### list-chats
Выводит список всех чатов пользователя и покаыызвает их id
```bash
# Получить все чаты и id из аккаунта
docker-compose run --rm list-chats
```

### cleanup
Удаляет сообщения по паттерну за период или за посление часы
```bash
# Очистить сообщения по паттерну (24 часа, паттерны по умолчанию) содержит все через "и"
#    "Watchtower updates on",
#    "Error response from daemon",
#    "client version 1.25 is too old"
docker-compose run --rm cleanup python scripts/cleanup.py 8153513988

# Очистить за 7 дней
docker-compose run --rm cleanup python scripts/cleanup.py 8153513988 --hours 168

# Свои паттерны
docker-compose run --rm cleanup python scripts/cleanup.py 8153988 --patterns 'error,fatal'

# Предпросмотр без удаления
docker-compose run --rm cleanup python scripts/cleanup.py 8153988 --dry-run
```

### list_chats.py
Показывает все чаты с их ID.

```bash
docker-compose run --rm list-chats
```

### read_messages.py
Читает сообщения из чата (получить ID для удаления).

```bash
# Последние 10 сообщений
docker-compose run --rm read-messages python scripts/read_messages.py 8153513988

# 20 сообщений
docker-compose run --rm read-messages python scripts/read_messages.py 8153513988 --limit 20

# Со сдвигом (пропустить 50, показать 10)
docker-compose run --rm read-messages python scripts/read_messages.py 8153513988 --offset 50 --limit 10

# Фильтр по дате (март 2024)
docker-compose run --rm read-messages python scripts/read_messages.py 8153513988 --from 2024-03-01 --to 2024-03-31

# С даты и количество
docker-compose run --rm read-messages python scripts/read_messages.py 8153513988 --from 2024-03-01 --limit 50
```

### delete_by_id.py
Удаляет сообщения по их ID.

```bash
docker-compose run --rm delete-by-id python scripts/delete_by_id.py 8153513988 258251 258250 258249
```

### cleanup.py
Удаляет сообщения по паттерну.

```bash
# Удалить Watchtower ошибки за последние 24 часа (паттерны по умолчанию)
docker-compose run --rm cleanup python scripts/cleanup.py 8153513988

# За последние 7 дней
docker-compose run --rm cleanup python scripts/cleanup.py 8153513988 --hours 168

# Свои паттерны (удалять сообщения содержащие ВСЕ указанные паттерны)
docker-compose run --rm cleanup python scripts/cleanup.py 8153513988 --patterns 'error,fatal,exception'

# Предпросмотр (не удалять, только показать что найдёт)
docker-compose run --rm cleanup python scripts/cleanup.py 8153513988 --dry-run
```

### show_old_messages.py
Показывает N самых старых сообщений в чате.

```bash
docker-compose run --rm show-old-messages python scripts/show_old_messages.py 8153513988 5
```

### test_connection.py
Проверяет подключение к Telegram и наличие TgCrypto.

```bash
docker-compose run --rm test-connection
```

## 🔌 REST API

### Запуск API

```bash
# Запустить API сервис
docker-compose up -d telegram-api

# Проверить статус
docker-compose ps

# Логи
docker-compose logs -f telegram-api

# Остановить
docker-compose stop telegram-api
```

API доступно на `http://localhost:5001`

### Авторизация

Все API endpoints (кроме `/health`) требуют авторизацию через header:

```
Authorization: Bearer ваш_API_SECRET_KEY_из_.env
```

### Endpoints

#### GET /health
Проверка здоровья API

**Response:**
```json
{
  "status": "ok",
  "timestamp": "2024-01-20T12:00:00"
}
```

#### GET /api/chats
Получить список всех чатов

**Response:**
```json
{
  "success": true,
  "chats": [
    {
      "id": 8153513988,
      "name": "My Chat",
      "type": "SUPERGROUP",
      "username": "mychat"
    }
  ]
}
```

#### GET /api/messages/{chat_id}
Получить сообщения из чата

**Query параметры:**
- `limit` - количество сообщений (по умолчанию 10)
- `offset` - пропустить N сообщений (по умолчанию 0)
- `from` - фильтр от даты YYYY-MM-DD
- `to` - фильтр до даты YYYY-MM-DD

**Пример:**
```bash
curl -H "Authorization: Bearer ваш_ключ" \
  "http://localhost:5000/api/messages/8153513988?limit=20"
```

**Response:**
```json
{
  "success": true,
  "messages": [
    {
      "id": 258251,
      "date": "2024-01-20T12:00:00",
      "text": "Сообщение",
      "caption": null
    }
  ]
}
```

#### POST /api/messages/{chat_id}/delete-by-pattern
Удалить сообщения по паттерну

**JSON body:**
```json
{
  "hours": 24,
  "patterns": ["error", "fatal"],
  "dry_run": false
}
```

**Параметры:**
- `hours` - за сколько часов искать (по умолчанию 24)
- `patterns` - массив паттернов (по умолчанию Watchtower ошибки)
- `dry_run` - только показать, не удалять (по умолчанию false)

**Пример:**
```bash
curl -X POST \
  -H "Authorization: Bearer ваш_ключ" \
  -H "Content-Type: application/json" \
  -d '{"hours": 168, "dry_run": true}' \
  http://localhost:5000/api/messages/8153513988/delete-by-pattern
```

**Response:**
```json
{
  "success": true,
  "result": {
    "deleted": 150,
    "checked": 500,
    "dry_run": false
  }
}
```

#### POST /api/messages/{chat_id}/delete
Удалить сообщения по ID

**JSON body:**
```json
{
  "message_ids": [258251, 258250, 258249]
}
```

**Пример:**
```bash
curl -X POST \
  -H "Authorization: Bearer ваш_ключ" \
  -H "Content-Type: application/json" \
  -d '{"message_ids": [258251, 258250]}' \
  http://localhost:5000/api/messages/8153513988/delete
```

#### GET /api/messages/{chat_id}/old
Получить N самых старых (первых по дате) сообщений

**Query параметры:**
- `count` - количество сообщений (по умолчанию 5)

**Пример:**
```bash
curl -H "Authorization: Bearer ваш_ключ" \
  "http://localhost:5000/api/messages/8153513988/old?count=10"
```

#### GET /api/messages/{chat_id}/{message_id}/download
Скачать медиа файл из сообщения

**Пример:**
```bash
curl -H "Authorization: Bearer ваш_ключ" \
  "http://localhost:5000/api/messages/8153513988/256811/download" \
  --output downloaded_file.txt
```

Файл скачивается с оригинальным именем (если оно есть у документа) или сгенерированным именем на основе типа медиа.

**Поддерживаемые типы медиа:**
- Документы (с оригинальным именем файла)
- Фото (сохраняются как .jpg)
- Видео (с оригинальным именем или .mp4)
- Аудио файлы
- Голосовые сообщения
- Стикеры
- Видео-кружочки

#### POST /api/messages/{chat_id}/send
Отправить текстовое сообщение

**JSON body:**
```json
{
  "text": "Привет, мир!",
  "parse_mode": "Markdown",
  "disable_web_page_preview": false,
  "disable_notification": false,
  "reply_to_message_id": 12345
}
```

**Параметры:**
- `text` - текст сообщения (обязательный)
- `disable_web_page_preview` - отключить preview ссылок (опционально)
- `disable_notification` - отправить без уведомления (опционально)
- `reply_to_message_id` - ID сообщения для ответа (опционально)

**Форматирование:** По умолчанию поддерживаются оба стиля - Markdown и HTML одновременно. Можно использовать:
- **Markdown**: `**bold**`, `__italic__`, `--underline--`, `~~strike~~`, `||spoiler||`, `[текст](URL)`, `` `код` ``, ```блок кода```
- **HTML**: `<b>bold</b>`, `<i>italic</i>`, `<u>underline</u>`, `<s>strike</s>`, `<spoiler>спойлер</spoiler>`, `<a href="URL">текст</a>`, `<code>код</code>`, `<pre>блок кода</pre>`

⚠️ **Важно:** HTML теги `<`, `>` и `&` должны быть экранированы как `&lt;`, `&gt;` и `&amp;`, если они не часть тега. Не поддерживаются `<blockquote>`, `<ul>`, `<li>` и другие нестандартные теги.

**Пример:**
```bash
curl -X POST \
  -H "Authorization: Bearer ваш_ключ" \
  -H "Content-Type: application/json" \
  -d '{"text": "Привет, мир!"}' \
  http://localhost:5000/api/messages/8153513988/send
```

**Пример с HTML форматированием:**
```bash
curl -X POST \
  -H "Authorization: Bearer ваш_ключ" \
  -H "Content-Type: application/json" \
  -d '{"text": "<b>Жирный текст</b> и <a href=\"https://example.com\">ссылка</a>"}' \
  http://localhost:5000/api/messages/8153513988/send
```

**Response:**
```json
{
  "success": true,
  "result": {
    "message_id": 258252,
    "date": "2026-01-20T12:00:00",
    "text": "Привет, мир!"
  }
}
```

#### POST /api/messages/{chat_id}/send-document
Отправить документ/файл

**Form data (multipart/form-data):**
- `file` - файл (обязательный)
- `caption` - подпись к файлу (опционально)
- `file_name` - имя файла (опционально)
- `disable_notification` - без уведомления (опционально)
- `reply_to_message_id` - ID сообщения для ответа (опционально)

**Пример:**
```bash
curl -X POST \
  -H "Authorization: Bearer ваш_ключ" \
  -F "file=@/path/to/document.pdf" \
  -F "caption=Мой документ" \
  http://localhost:5000/api/messages/8153513988/send-document
```

**Response:**
```json
{
  "success": true,
  "result": {
    "message_id": 258253,
    "date": "2026-01-20T12:00:00",
    "caption": "Мой документ"
  }
}
```

#### POST /api/messages/{chat_id}/send-photo
Отправить фото

**Form data (multipart/form-data):**
- `file` - файл фото (обязательный)
- `caption` - подпись к фото (опционально)
- `disable_notification` - без уведомления (опционально)
- `reply_to_message_id` - ID сообщения для ответа (опционально)

**Пример:**
```bash
curl -X POST \
  -H "Authorization: Bearer ваш_ключ" \
  -F "file=@/path/to/photo.jpg" \
  -F "caption=Красивое фото" \
  http://localhost:5000/api/messages/8153513988/send-photo
```

#### POST /api/messages/{chat_id}/send-video
Отправить видео

**Form data (multipart/form-data):**
- `file` - файл видео (обязательный)
- `caption` - подпись к видео (опционально)
- `duration` - длительность в секундах (опционально)
- `width` - ширина видео (опционально)
- `height` - высота видео (опционально)
- `disable_notification` - без уведомления (опционально)
- `reply_to_message_id` - ID сообщения для ответа (опционально)

**Пример:**
```bash
curl -X POST \
  -H "Authorization: Bearer ваш_ключ" \
  -F "file=@/path/to/video.mp4" \
  -F "caption=Мое видео" \
  -F "duration=60" \
  -F "width=1920" \
  -F "height=1080" \
  http://localhost:5000/api/messages/8153513988/send-video
```

---

## 📦 Формат ответа с медиа

Сообщения с медиа файлами содержат дополнительное поле `media`:

**Пример с документом:**
```json
{
  "id": 256811,
  "date": "2026-01-20T00:08:16",
  "text": null,
  "caption": "✅ Импорт завершён успешно",
  "media": {
    "type": "DOCUMENT",
    "media_type": "document",
    "file_id": "...",
    "file_ref": "...",
    "file_name": "import_log.txt",
    "mime_type": "text/plain",
    "file_size": 12345,
    "file_date": "2026-01-20T00:08:16"
  }
}
```

**Пример с фото:**
```json
{
  "id": 12345,
  "date": "2026-01-20T10:00:00",
  "text": "Красивое вид",
  "caption": null,
  "media": {
    "type": "MessageMediaPhoto",
    "media_type": "photo",
    "file_size": 524288
  }
}
```

**Пример с видео:**
```json
{
  "id": 12346,
  "date": "2026-01-20T10:05:00",
  "text": null,
  "caption": "Мое видео",
  "media": {
    "type": "MessageMediaVideo",
    "media_type": "video",
    "width": 1920,
    "height": 1080,
    "duration": 60,
    "file_name": "video.mp4"
  }
}
```

---

## 📚 Документация Pyrogram API

### Основные методы

#### get_dialogs() - Получить список всех чатов

```python
async for dialog in client.get_dialogs(limit=100):
    chat = dialog.chat
    print(f"{chat.title or chat.first_name} - ID: {chat.id}")
```

**Параметры:**
- `limit` - лимит диалогов (None = все)
- `offset_date` - смещение по дате
- `offset_id` - смещение по ID

---

#### get_chat_history() - Получить историю сообщений

```python
# Последние 50 сообщений
async for msg in client.get_chat_history(chat_id, limit=50):
    print(f"{msg.id}: {msg.text}")

# Сообщения начиная с ID
async for msg in client.get_chat_history(chat_id, offset_id=1000):
    print(f"{msg.id}: {msg.text}")

# Старые сообщения (reverse=True)
async for msg in client.get_chat_history(chat_id, reverse=True):
    print(f"{msg.id}: {msg.text}")
```

**Параметры:**
- `chat_id` - ID чата
- `limit` - количество (0 = все)
- `offset_id` - ID сообщения с которого начать
- `offset_date` - дата с которой начать
- `reverse` - True = от старых к новым

**Поля Message:**
- `message.id` - ID сообщения
- `message.date` - datetime отправки
- `message.text` - текст сообщения
- `message.caption` - подпись к медиа
- `message.from_user` - от кого
- `message.media` - фото/видео/документ
- `message.views` - просмотры
- `message.forwards` - пересылки

---

#### delete_messages() - Удалить сообщения

```python
# Удалить одно сообщение
await client.delete_messages(chat_id, 12345)

# Удалить несколько сообщений
await client.delete_messages(chat_id, [1, 2, 3])

# Удалить для обоих собеседников (личные чаты)
await client.delete_messages(chat_id, 12345, revoke=True)
```

**Параметры:**
- `chat_id` - ID чата
- `message_ids` - ID или список ID
- `revoke` - True = удалить для обоих (только лички)

---

#### get_messages() - Получить конкретные сообщения

```python
# Одно сообщение
msg = await client.get_messages(chat_id, 12345)

# Несколько сообщений
msgs = await client.get_messages(chat_id, [1, 2, 3])

# С reply-цепочкой
msg_with_reply = await client.get_messages(chat_id, 12345, replies=1)
```

**Параметры:**
- `chat_id` - ID чата
- `message_ids` - ID или список ID
- `replies` - уровень reply (1 = первый reply)

---

### Методы поиска и фильтрации

#### search_messages() - Поиск сообщений

```python
# Поиск по тексту
async for msg in client.search_messages(chat_id, query="текст"):
    print(msg.text)

# Только фото
async for msg in client.search_messages(
    chat_id,
    filter=MessagesFilter.photos
):
    print(msg.photo)

# От конкретного пользователя
async for msg in client.search_messages(
    chat_id,
    query="документ",
    from_user=user_id
):
    print(msg.text)
```

**Параметры:**
- `chat_id` - ID чата
- `query` - текст поиска
- `limit` - количество (0 = все)
- `filter` - тип медиа (photos, videos, documents, url, voice, audio)
- `from_user` - от кого искать

---

### Работа с участниками

#### get_chat_members() - Участники чата

```python
async for member in client.get_chat_members(chat_id, limit=100):
    print(f"{member.user.first_name} - {member.status}")
```

**Типы статусов:**
- `ChatMemberOwner` - владелец
- `ChatMemberAdmin` - админ
- `ChatMemberMember` - участник
- `ChatMemberRestricted` - ограниченный
- `ChatMemberBanned` - забанен

---

#### ban_chat_member() / unban_chat_member()

```python
# Бан навсегда
await client.ban_chat_member(chat_id, user_id)

# Бан на 1 день
from datetime import timedelta, datetime
await client.ban_chat_member(
    chat_id,
    user_id,
    until_date=datetime.now() + timedelta(days=1)
)

# Разбан
await client.unban_chat_member(chat_id, user_id)
```

---

### Отправка сообщений

#### send_message() - Отправить текст

```python
# Простое сообщение
await client.send_message(chat_id, "Привет!")

# С форматированием
await client.send_message(
    chat_id,
    "**Жирный** и `код`",
    parse_mode="markdown"
)

# Ответ на сообщение
await client.send_message(
    chat_id,
    "Ответ",
    reply_to_message_id=12345
)

# Без уведомления
await client.send_message(
    chat_id,
    "Тихое сообщение",
    disable_notification=True
)
```

---

#### send_document() - Отправить файл

```python
# Файл с подписью
await client.send_document(
    chat_id,
    "file.pdf",
    caption="Описание файла"
)

# Из BytesIO
from io import BytesIO
data = BytesIO(b"content")
await client.send_document(
    chat_id,
    data,
    file_name="custom.txt"
)
```

---

#### send_photo() / send_video()

```python
# Фото
await client.send_photo(
    chat_id,
    "photo.jpg",
    caption="Красивое фото"
)

# Видео с метаданными
await client.send_video(
    chat_id,
    "video.mp4",
    caption="Видеоролик",
    duration=60,
    width=1920,
    height=1080
)
```

---

### Медиа операции

#### download_media() - Скачать медиа

```python
# Скачать в файл
await client.download_media(message, "photo.jpg")

# Скачать в память
data = await client.download_media(message, in_memory=True)

# Автоматическое имя
path = await client.download_media(message)
```

---

### Редактирование

#### edit_message_text() - Редактировать текст

```python
await client.edit_message_text(
    chat_id,
    message_id,
    "Новый текст",
    parse_mode="markdown"
)
```

---

### Пересылка

#### forward_messages() - Переслать сообщения

```python
# Переслать одно сообщение
await client.forward_messages(
    target_chat_id,
    source_chat_id,
    12345
)

# Переслать несколько
await client.forward_messages(
    target_chat_id,
    source_chat_id,
    [1, 2, 3]
)

# Без уведомления
await client.forward_messages(
    target_chat_id,
    source_chat_id,
    message_ids,
    disable_notification=True
)
```

---

### Чат операции

#### join_chat() / leave_chat()

```python
# Войти по ссылке
await client.join_chat("https://t.me/joinchat/...")

# Войти по username
await client.join_chat("username")

# Выйти из чата
await client.leave_chat(chat_id)
```

---

### Полезные примеры

#### Удалить все сообщения за период

```python
from datetime import datetime, timedelta

async def delete_since(chat_id, days=7):
    threshold = datetime.now() - timedelta(days=days)
    batch = []

    async for msg in client.get_chat_history(chat_id):
        if msg.date < threshold:
            break

        batch.append(msg.id)

        if len(batch) >= 100:
            await client.delete_messages(chat_id, batch)
            batch = []

    if batch:
        await client.delete_messages(chat_id, batch)
```

#### Скачать все фото из чата

```python
async def download_all_photos(chat_id):
    async for msg in client.search_messages(
        chat_id,
        filter=MessagesFilter.photos
    ):
        path = await client.download_media(msg)
        print(f"Скачано: {path}")
```

#### Экспорт чата в JSON

```python
import json

async def export_chat(chat_id, limit=1000):
    messages = []

    async for msg in client.get_chat_history(chat_id, limit=limit):
        messages.append({
            "id": msg.id,
            "date": msg.date.isoformat(),
            "text": msg.text,
            "from": msg.from_user.id if msg.from_user else None
        })

    with open("chat_export.json", "w") as f:
        json.dump(messages, f)
```

---

## 🔧 Дополнительные ресурсы

- [Pyrogram Documentation](https://docs.pyrogram.org/)
- [Telegram API](https://core.telegram.org/api)
- [Pyrogram GitHub](https://github.com/pyrogram/pyrogram)
