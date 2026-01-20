# Контекст проекта Telegram Manager

**Дата обновления:** 2026-01-20
**Язык общения:** Русский

## Описание проекта

Проект для управления Telegram через CLI скрипты и REST API. Основная цель - удаление сообщений по паттернам (например, ошибки Watchtower).

## Структура

```
telegram/
├── scripts/
│   ├── telegram_client.py    # Базовый класс для Telegram (обёртка над Pyrogram)
│   ├── cleanup.py            # Удаление по паттерну
│   ├── list_chats.py         # Список чатов с ID
│   ├── read_messages.py      # Чтение сообщений
│   ├── delete_by_id.py       # Удаление по ID
│   ├── show_old_messages.py  # Самые старые сообщения
│   └── test_connection.py    # Тест подключения
├── sessions/                 # Telegram сессии (создаётся автоматически)
├── app.py                    # REST API на Flask
├── requirements.txt          # Python зависимости
├── Dockerfile                # Docker образ
├── docker-compose.yml        # Docker сервисы
├── .env                      # Конфигурация (API credentials)
├── .env.example              # Шаблон .env
└── README.md                 # Документация
```

## Ключевые файлы

### [scripts/telegram_client.py](scripts/telegram_client.py)
- **Класс `TelegramClient`**: обёртка над Pyrogram `Client`
- **Session path**: `/app/sessions/{session_name}` в Docker, `../sessions/{session_name}` локально
- **Методы**:
  - `get_me()`, `get_chat()`, `get_dialogs()`, `get_chat_history()`, `delete_messages()`
  - `__aenter__` / `__aexit__`: async context manager для `client.start()`

### [app.py](app.py)
- **Порт**: 5001 (5000 занят ControlCenter на macOS)
- **Авторизация**: Bearer token через `Authorization` header
- **Блокировка**: `_client_lock` + `threaded=False` для предотвращения race conditions
- **Подключение**: `ensure_client_started()` вызывает `client.client.start()` один раз

### [.env](.env)
```
TELEGRAM_API_ID=ваш_id
TELEGRAM_API_HASH=ваш_hash
API_SECRET_KEY=токен_for_API
```

## Docker сервисы

| Сервис | Команда | Описание |
|--------|---------|----------|
| list-chats | `python scripts/list_chats.py` | Показать все чаты с ID |
| cleanup | `python scripts/cleanup.py CHAT_ID` | Удалить по паттерну |
| read-messages | `python scripts/read_messages.py CHAT_ID` | Читать сообщения |
| delete-by-id | `python scripts/delete_by_id.py CHAT_ID IDS...` | Удалить по ID |
| show-old-messages | `python scripts/show_old_messages.py CHAT_ID N` | Старые сообщения |
| test-connection | `python scripts/test_connection.py` | Проверить подключение |
| telegram-api | `python app.py` | REST API (port 5001) |

## REST API endpoints

Все endpoints (кроме `/health`) требуют `Authorization: Bearer <API_SECRET_KEY>`

### GET /health
Проверка здоровья API

### GET /api/chats
Список всех чатов

### GET /api/messages/{chat_id}
Сообщения из чата
- Query: `limit`, `offset`, `from` (YYYY-MM-DD), `to` (YYYY-MM-DD)

### POST /api/messages/{chat_id}/delete-by-pattern
Удалить по паттерну
- Body: `{"hours": 24, "patterns": [...], "dry_run": false}`

### POST /api/messages/{chat_id}/delete
Удалить по ID
- Body: `{"message_ids": [...]}`

### GET /api/messages/{chat_id}/old
N самых старых сообщений
- Query: `count` (default 5)

### GET /api/messages/{chat_id}/{message_id}/download
Скачать медиа файл из сообщения
- Возвращает файл как attachment
- Автоматически определяет тип медиа и имя файла

### POST /api/messages/{chat_id}/send
Отправить текстовое сообщение
- Body: `{"text": "...", "disable_web_page_preview": bool, "disable_notification": bool, "reply_to_message_id": int}`
- **Форматирование**: По умолчанию включены Markdown и HTML одновременно
- **Поддерживаемые HTML теги**: `<b>`, `<i>`, `<u>`, `<s>`, `<spoiler>`, `<a href="">`, `<code>`, `<pre>`
- **НЕ поддерживаются**: `<blockquote>`, `<ul>`, `<li>` и другие нестандартные теги

### POST /api/messages/{chat_id}/send-document
Отправить документ/файл
- Form data (multipart): `file`, `caption`, `file_name`, `disable_notification`, `reply_to_message_id`

### POST /api/messages/{chat_id}/send-photo
Отправить фото
- Form data (multipart): `file`, `caption`, `disable_notification`, `reply_to_message_id`

### POST /api/messages/{chat_id}/send-video
Отправить видео
- Form data (multipart): `file`, `caption`, `duration`, `width`, `height`, `disable_notification`, `reply_to_message_id`

## Формат медиа информации в ответе

Сообщения с медиа содержат поле `media` с подробной информацией:

**Документы:**
- `type` - тип медиа (например, "DOCUMENT")
- `media_type` - "document"
- `file_id` - ID файла
- `file_ref` - ссылка на файл
- `file_name` - имя файла
- `mime_type` - MIME тип
- `file_size` - размер в байтах
- `file_date` - дата файла

**Фото:**
- `type` - тип медиа
- `media_type` - "photo"
- `file_size` - размер в байтах

**Видео:**
- `type` - тип медиа
- `media_type` - "video"
- `width` - ширина
- `height` - высота
- `duration` - длительность в секундах
- `file_name` - имя файла

**Аудио:**
- `media_type` - "audio"
- `duration` - длительность
- `file_name` - имя файла

**Голосовые:**
- `media_type` - "voice"
- `duration` - длительность

## Важные детали реализации

### ВАЖНО: Чтение request данных до async
В Flask нельзя вызывать `request.get_json()` или `request.args` внутри async функций - это вызывает "Event loop is closed". Всегда читай данные запроса ПЕРЕД определением async функции:

```python
# ПРАВИЛЬНО:
@app.route('/api/messages/<int:chat_id>', methods=['GET'])
def get_messages(chat_id):
    limit = request.args.get('limit', 10)  # <-- ДО async
    async def fetch():
        client = await ensure_client_started()
        # ... использовать limit
    return run_async(fetch())

# НЕПРАВИЛЬНО:
@app.route('/api/messages/<int:chat_id>', methods=['GET'])
def get_messages(chat_id):
    async def fetch():
        limit = request.args.get('limit', 10)  # <-- ВНУТРИ async - ОШИБКА
    return run_async(fetch())
```

### Singleton клиент в API

```python
_client = None
_client_lock = Lock()
_client_started = False
_loop = None  # Постоянный event loop
_loop_thread = None

def run_async(coro):
    """Запустить async код в постоянном event loop"""
    global _loop, _loop_thread

    # Создаём loop в отдельном потоке при первом вызове
    if _loop is None:
        _loop = asyncio.new_event_loop()
        _loop_thread = Thread(target=_loop.run_forever, daemon=True)
        _loop_thread.start()

    # Запускаем корутину в loop
    future = asyncio.run_coroutine_threadsafe(coro, _loop)
    return future.result()
```

**ВАЖНО**: Pyrogram клиент привязан к event loop. Нельзя закрывать loop после каждого запроса, иначе клиент станет недоступен. Используем один постоянный loop в отдельном демоне-потоке.

### Блокировка запросов
- `threaded=False` в `app.run()` - Flask обрабатывает по одному запросу
- `with _client_lock:` - дополнительная блокировка для безопасности (защита race conditions)

### Session файлы
- Pyrogram хранит сессию в SQLite
- Локация: `sessions/cleanup.session`
- Проблема: "database is locked" если несколько процессов
- Решение: singleton + блокировки

## Типичные проблемы

1. **Port 5000 occupied** → Используем 5001
2. **Database locked** → Singleton клиент
3. **Event loop errors** → `asyncio.run()` внутри `with _client_lock:`

## Известные чаты

- Watchtower Bot: ID `8153513988`
- Используется для тестирования cleanup по паттерну

## Полная документация Pyrogram методов

### 1. get_dialogs() - Получить список диалогов

```python
async def get_dialogs(
    limit: int = None,           # Лимит диалогов (None = все)
    offset_date: datetime = None, # Смещение по дате
    offset_id: int = 0,           # Смещение по ID
    offset_peer: Peer = None      # Смещение по peer
)
```

**Возвращает:** `AsyncGenerator[Dialog]`

**Поля Dialog:**
- `dialog.id` - ID чата
- `dialog.chat` - объект Chat (подробнее ниже)
- `dialog.unread_count` - количество непрочитанных
- `dialog.unread_mark` - отмечен ли как непрочитанный
- `dialog.is_pinned` - закреплен ли

**Пример:**
```python
async for dialog in client.get_dialogs(limit=100):
    chat = dialog.chat
    print(f"{chat.title or chat.first_name} - {chat.id}")
```

---

### 2. get_chat() - Получить информацию о чате

```python
async def get_chat(
    chat_id: Union[int, str]  # ID, @username или peer
)
```

**Возвращает:** `Chat` объект

**Поля Chat:**
- `chat.id` - уникальный ID
- `chat.type` - "CHAT", "CHANNEL", "SUPERGROUP", "USER", "BOT"
- `chat.title` - название для групп/каналов
- `chat.first_name`, `chat.last_name` - имя пользователя
- `chat.username` - @username если есть
- `chat.description` - описание
- `chat.members_count` - количество участников
- `chat.photo` - объект ChatPhoto
- `chat.dc_id` - ID дата-центра

---

### 3. get_chat_history() - Получить историю сообщений

```python
async def get_chat_history(
    chat_id: Union[int, str],
    limit: int = 0,              # 0 = все сообщения
    offset_id: int = 0,           # ID сообщения с которого начать
    offset_date: datetime = None, # Дата с которой начать
    reverse: bool = False         # True = от старых к новым
)
```

**Возвращает:** `AsyncGenerator[Message]`

**Поля Message:**
- `message.id` - ID сообщения
- `message.date` - datetime отправки
- `message.text` - текст сообщения
- `message.caption` - подпись к медиа
- `message.from_user` - объект User (от кого)
- `message.chat` - объект Chat (где)
- `message.reply_to_message_id` - ID ответа
- `message.media` - объект Media (фото, видео и т.д.)
- `message.entities` - массив entities (ссылки, упоминания)
- `message.views` - просмотры (для каналов)
- `message.forwards` - пересылки
- `message.edited` - дата редактирования

**Типы media:**
- `MessageMediaPhoto` - фото
- `MessageMediaVideo` - видео
- `MessageMediaDocument` - документ
- `MessageMediaAudio` - аудио
- `MessageMediaSticker` - стикер
- `MessageMediaAnimation` - GIF
- `MessageMediaVoice` - голосовое
- `MessageMediaVideoNote` - видео-кружочек
- `MessageMediaContact` - контакт
- `MessageMediaLocation` - локация
- `MessageMediaVenue` - место
- `MessageMediaPoll` - опрос

**Пример:**
```python
# Последние 50 сообщений
async for msg in client.get_chat_history(chat_id, limit=50):
    print(f"{msg.id}: {msg.text}")

# Сообщения начиная с ID 1000
async for msg in client.get_chat_history(chat_id, offset_id=1000):
    print(f"{msg.id}: {msg.text}")

# Старые сообщения (reverse=True)
async for msg in client.get_chat_history(chat_id, reverse=True):
    print(f"{msg.id}: {msg.text}")
```

---

### 4. get_messages() - Получить конкретные сообщения

```python
async def get_messages(
    chat_id: Union[int, str],
    message_ids: Union[int, List[int], str],  # ID или список ID
    replies: int = 0,    # Уровень reply для получения (1 = первый reply)
)
```

**Возвращает:** `Message` или `List[Message]`

**Пример:**
```python
# Одно сообщение
msg = await client.get_messages(chat_id, 12345)

# Несколько сообщений
msgs = await client.get_messages(chat_id, [1, 2, 3])

# С reply
msg_with_reply = await client.get_messages(chat_id, 12345, replies=1)
```

---

### 5. delete_messages() - Удалить сообщения

```python
async def delete_messages(
    chat_id: Union[int, str],
    message_ids: Union[int, List[int]],
    revoke: bool = False  # True = удалить для обоих (только для личок)
)
```

**Возвращает:** `MessagesAffected` объект с полями:
- `.pts_count`
- `.pts`

**Пример:**
```python
# Удалить одно сообщение
await client.delete_messages(chat_id, 12345)

# Удалить несколько
await client.delete_messages(chat_id, [1, 2, 3])

# Удалить для обоих собеседников
await client.delete_messages(chat_id, 12345, revoke=True)
```

---

### 6. get_me() - Информация о текущем аккаунте

```python
async def get_me()
```

**Возвращает:** `User` объект

**Поля User:**
- `user.id` - ID пользователя
- `user.is_self` - True для текущего юзера
- `user.is_bot` - бот или нет
- `user.first_name`, `user.last_name`
- `user.username` - @username
- `user.phone_number` - номер телефона
- `user.status` - статус (онлайн, оффлайн с датой)
- `user.photo` - аватарка

---

### 7. send_message() - Отправить сообщение

```python
async def send_message(
    chat_id: Union[int, str],
    text: str,
    disable_web_page_preview: bool = None,
    disable_notification: bool = None,
    reply_to_message_id: int = None,
    schedule_date: datetime = None,
    parse_mode: str = None,  # "markdown", "html"
    entities: List[MessageEntity] = None,
    reply_markup: ReplyMarkup = None
)
```

**Возвращает:** `Message`

---

### 8. edit_message_text() - Редактировать сообщение

```python
async def edit_message_text(
    chat_id: Union[int, str],
    message_id: int,
    text: str,
    disable_web_page_preview: bool = None,
    reply_markup: ReplyMarkup = None,
    parse_mode: str = None,
    entities: List[MessageEntity] = None
)
```

---

### 9. forward_messages() - Переслать сообщения

```python
async def forward_messages(
    chat_id: Union[int, str],       # Куда
    from_chat_id: Union[int, str],  # Откуда
    message_ids: Union[int, List[int]],
    disable_notification: bool = None,
    schedule_date: datetime = None
)
```

---

### 10. search_messages() - Поиск сообщений

```python
async def search_messages(
    chat_id: Union[int, str],
    query: str = "",           # Текст поиска
    limit: int = 0,            # 0 = все
    offset_date: datetime = None,
    offset_id: int = 0,
    filter: MessagesFilter = None,  # Тип медиа для поиска
    from_user: Union[int, str] = None  # От кого искать
)
```

**Фильтры:**
- `MessagesFilter.photos` - только фото
- `MessagesFilter.videos` - только видео
- `MessagesFilter.documents` - документы
- `MessagesFilter.url` - сообщения с ссылками
- `MessagesFilter.voice` - голосовые
- `MessagesFilter.audio` - аудио
- и т.д.

---

### 11. join_chat() / leave_chat() - Войти/выйти из чата

```python
async def join_chat(
    chat_id: str  # @username или ссылка-приглашение
)

async def leave_chat(
    chat_id: Union[int, str]
)
```

---

### 12. get_chat_members() - Участники чата

```python
async def get_chat_members(
    chat_id: Union[int, str],
    query: str = "",           # Поиск по имени
    limit: int = 200
)
```

**Возвращает:** `AsyncGenerator[ChatMember]`

**Типы ChatMember:**
- `ChatMemberOwner` - владелец
- `ChatMemberAdmin` - админ
- `ChatMemberMember` - участник
- `ChatMemberRestricted` - ограниченный
- `ChatMemberLeft` - вышел
- `ChatMemberBanned` - забанен

---

### 13. ban_chat_member() / unban_chat_member() - Бан/разбан

```python
async def ban_chat_member(
    chat_id: Union[int, str],
    user_id: int,
    until_date: datetime = None  # Если None - навсегда
)

async def unban_chat_member(
    chat_id: Union[int, str],
    user_id: int
)
```

---

### 14. get_chat_member() - Информация об участнике

```python
async def get_chat_member(
    chat_id: Union[int, str],
    user_id: int
)
```

**Возвращает:** `ChatMember` с полями:
- `.status` - статус участника
- `.user` - объект User
- `.joined_date` - дата вступления
- `.until_date` - до когда ограничения

---

### 15. download_media() - Скачать медиа

```python
async def download_media(
    message: Message,          # Сообщение или объект File
    file_name: str = None,     # Куда сохранить
    in_memory: bool = False,   # True = вернуть bytes
    block: bool = True
)
```

**Возвращает:** `str` (путь) или `bytes`

---

## Утилитные методы

### iterate_history() - Итератор с прогрессом

```python
async def iterate_history(
    chat_id: Union[int, str],
    limit: int = 0,
    offset_id: int = 0,
    reverse: bool = False
)
```

**То же что get_chat_history**, но возвращает итератор.

---

## Работа с файлами

```python
# Отправить файл
await client.send_document(
    chat_id,
    file_path,  # путь или BytesIO
    caption="Описание",
    file_name="custom_name.txt"
)

# Отправить фото
await client.send_photo(
    chat_id,
    photo_path,
    caption="Подпись"
)

# Отправить видео
await client.send_video(
    chat_id,
    video_path,
    caption="Описание",
    duration=60,
    width=1280,
    height=720
)
```

---

## Callback Query (для ботов)

```python
# Ответ на callback
await client.answer_callback_query(
    callback_query_id,
    text="Ответ",
    show_alert=False
)

# Редактировать сообщение после callback
await client.edit_message_text(
    chat_id,
    message_id,
    "Новый текст"
)
```

---

## TODO

- [ ] Добавить больше методов в telegram_client.py (send_message, search_messages и т.д.)
- [ ] Добавить CI/CD (тесты?)
- [ ] Логирование API запросов
- [ ] Rate limiting
- [ ] WebSocket для realtime updates?
