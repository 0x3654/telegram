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
