#!/usr/bin/env python3
"""
Telegram MCP Server - Model Context Protocol сервер для управления Telegram

Позволяет LLM взаимодействовать с Telegram через MCP protocol.
"""
import asyncio
import os
import sys
from typing import Any
from datetime import datetime, timedelta
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
)

# PYTHONPATH=/app/scripts задается в telegram-mcp.yaml
from telegram_client import TelegramClient
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Логирование в stderr для отладки
def log_debug(msg):
    print(f"[MCP DEBUG] {msg}", file=sys.stderr, flush=True)

# Глобальный клиент
_client = None
_client_lock = asyncio.Lock()


_auth_required_message = """🔐 ТРЕБУЕТСЯ АВТОРИЗАЦИЯ В TELEGRAM

Похоже, что сессия Telegram еще не авторизована. Это нужно сделать один раз.

📋 Что нужно сделать:

1️⃣ Запустите REST API (это авторизует сессию):
   docker-compose up telegram-api

2️⃣ Следуйте инструкциям в терминале:
   - Введите номер телефона (с кодом страны, например: +79991234567)
   - Введите код подтверждения из Telegram

3️⃣ После успешной авторизации остановите API (Ctrl+C) и повторите ваш запрос.

💾 Сессия сохранится и MCP сможет её использовать.
📍 Сессия: sessions/cleanup.session
"""

async def get_client():
    """Получить или создать Telegram клиент"""
    global _client
    async with _client_lock:
        if _client is None:
            log_debug("Creating new Telegram client...")
            api_id = os.getenv('TELEGRAM_API_ID')
            api_hash = os.getenv('TELEGRAM_API_HASH')
            session_name = os.getenv('TELEGRAM_SESSION_NAME', 'cleanup')

            if not api_id or not api_hash:
                raise ValueError("TELEGRAM_API_ID и TELEGRAM_API_HASH должны быть заданы в .env")

            log_debug(f"Session name: {session_name}")
            _client = TelegramClient(session_name=session_name)

            try:
                # Проверяем, подключен ли уже клиент (из сессии)
                log_debug("Checking if client is connected...")
                if _client.client.is_connected:
                    # Уже подключен, просто используем
                    log_debug("Client already connected")
                else:
                    # Подключаемся с таймаутом
                    log_debug("Starting client connection...")
                    await asyncio.wait_for(_client.client.start(), timeout=30.0)
                    log_debug("Client connected successfully")
            except asyncio.TimeoutError:
                _client = None
                log_debug("Connection timeout!")
                raise TimeoutError("⏱️ Таймаут подключения к Telegram (30с). Проверьте интернет-соединение.")
            except Exception as e:
                log_debug(f"Connection error: {str(e)}")
                error_msg = str(e).lower()
                # Проверяем на ошибки авторизации
                if any(x in error_msg for x in ['phone', 'code', 'auth', 'session', 'unauthorized']):
                    _client = None
                    raise AuthorizationRequiredError(_auth_required_message)
                raise

        return _client


class AuthorizationRequiredError(Exception):
    """Исключение для требования авторизации"""
    pass


async def with_timeout(coro, timeout_seconds=60):
    """Обёртка для выполнения корутины с таймаутом"""
    try:
        return await asyncio.wait_for(coro, timeout=timeout_seconds)
    except asyncio.TimeoutError:
        raise TimeoutError(f"⏱️ Таймаут операции ({timeout_seconds}с). Попробуйте снова.")


# ===== HELPER FUNCTIONS FOR MESSAGE FORMATTING =====

def parse_message_ids(ids_input):
    """Парсит message_ids - поддерживает числа, строки с диапазонами и списки

    Примеры:
        123 -> [123]
        "123-125" -> [123, 124, 125]
        "125-123" -> [123, 124, 125] (автопереворот диапазона)
        "123,125,127" -> [123, 125, 127]
        [123, "125-127"] -> [123, 125, 126, 127]
    """
    result = []

    if isinstance(ids_input, int):
        return [ids_input]

    if isinstance(ids_input, list):
        for item in ids_input:
            result.extend(parse_message_ids(item))
        return result

    if isinstance(ids_input, str):
        # Проверка на диапазон вида "258284-258276"
        if '-' in ids_input:
            try:
                start, end = ids_input.split('-')
                start_id = int(start.strip())
                end_id = int(end.strip())

                # Автопереворот если начало больше конца
                if start_id > end_id:
                    start_id, end_id = end_id, start_id

                result.extend(range(start_id, end_id + 1))
            except ValueError:
                pass
        else:
            # Обработка запятых в строке
            parts = ids_input.split(',')
            for part in parts:
                part = part.strip()
                if part:
                    try:
                        result.append(int(part))
                    except ValueError:
                        # Если это не число и не диапазон, пробуем рекурсивно
                        result.extend(parse_message_ids(part))

    return result


def format_sender_info(message):
    """Форматирует информацию об отправителе"""
    if message.from_user:
        name = message.from_user.first_name or ''
        if message.from_user.last_name:
            name += f" {message.from_user.last_name}"
        username = f"@{message.from_user.username}" if message.from_user.username else ""
        return f"{name.strip()} {username}".strip()
    elif message.from_chat:
        return message.from_chat.title or "Chat"
    elif message.sender_chat:
        return message.sender_chat.title or "Channel"
    return "System"


def format_forward_info(message):
    """Форматирует информацию о пересылке"""
    if not message.forward_date:
        return None

    parts = []
    parts.append(f"📤 Переслано: {message.forward_date.strftime('%Y-%m-%d %H:%M')}")

    if message.forward_from:
        name = message.forward_from.first_name or ''
        if message.forward_from.last_name:
            name += f" {message.forward_from.last_name}"
        username = f" @{message.forward_from.username}" if message.forward_from.username else ""
        parts.append(f"   от: {name.strip()}{username} (ID: {message.forward_from.id})")
    elif message.forward_from_chat:
        title = message.forward_from_chat.title or 'Unknown'
        username = f" @{message.forward_from_chat.username}" if message.forward_from_chat.username else ""
        parts.append(f"   канал: {title}{username} (ID: {message.forward_from_chat.id})")

    # Добавляем ID оригинального сообщения если есть
    if hasattr(message, 'forward_from_message_id') and message.forward_from_message_id:
        parts.append(f"   оригинальный ID сообщения: {message.forward_from_message_id}")

    return "\n".join(parts) if parts else None


def format_media_info(message):
    """Форматирует информацию о медиа"""
    if not message.media:
        return None

    media_type = type(message.media).__name__.replace('Message', '')

    info = f"📎 {media_type}"

    # Добавляем детали для разных типов медиа
    if hasattr(message.media, 'video') and message.media.video:
        if hasattr(message.media.video, 'width'):
            info += f" ({message.media.video.width}x{message.media.video.height})"
        if hasattr(message.media.video, 'duration'):
            info += f" {message.media.video.duration}s"
    elif hasattr(message.media, 'photo') and message.media.photo:
        info += " 📷"
    elif hasattr(message.media, 'document') and message.media.document:
        if hasattr(message.media.document, 'file_name'):
            info += f" 📄 {message.media.document.file_name}"
    elif hasattr(message.media, 'audio') and message.media.audio:
        if hasattr(message.media.audio, 'title'):
            info += f" 🎵 {message.media.audio.title}"

    return info


def format_message_text(message):
    """Форматирует полное сообщение с всей информацией"""
    msg_date = message.date.strftime('%Y-%m-%d %H:%M:%S') if message.date else 'N/A'
    sender = format_sender_info(message)

    lines = []

    # Заголовок с датой, ID и отправителем
    header = f"[{msg_date}] [ID: {message.id}] 📤 {sender}"

    # Информация о пересылке
    forward_info = format_forward_info(message)
    if forward_info:
        lines.append(forward_info)

    # Ответ на сообщение
    if hasattr(message, 'reply_to_message_id') and message.reply_to_message_id:
        lines.append(f"💬 Ответ на: {message.reply_to_message_id}")

    # Редактирование
    if hasattr(message, 'edit_date') and message.edit_date:
        lines.append(f"✏️ Отредактировано: {message.edit_date.strftime('%Y-%m-%d %H:%M')}")

    # Просмотры
    if hasattr(message, 'views') and message.views:
        lines.append(f"👁️ Просмотров: {message.views}")

    # Контент сообщения
    content = ""
    if message.text:
        content = message.text
    elif message.caption:
        media_info = format_media_info(message)
        if media_info:
            lines.append(media_info)
        content = message.caption
    elif message.media:
        lines.append(format_media_info(message) or "Медиа")

    # Собираем всё вместе
    result = header
    if lines:
        result = "\n   ".join([result] + lines)
    if content:
        result += f"\n   {content}"

    return result


# ===== MCP TOOLS =====

async def list_chats_handler(arguments: dict) -> list[TextContent]:
    """Получить список всех чатов"""
    try:
        client = await get_client()
        chats = []

        async def fetch_chats():
            # Используем Pyrogram напрямую
            async for dialog in client.client.get_dialogs(limit=100):
                chat = dialog.chat
                chat_info = {
                    "id": chat.id,
                    "title": chat.title or (f"{chat.first_name} {chat.last_name or ''}".strip()),
                    "type": chat.type.value if hasattr(chat.type, 'value') else str(chat.type),
                    "username": getattr(chat, 'username', None),
                }
                chats.append(chat_info)

        await with_timeout(fetch_chats(), timeout_seconds=30)

        result = "\n".join([
            f"📢 {chat['title']} (ID: {chat['id']}, Type: {chat['type']})"
            for chat in chats
        ])

        return [TextContent(
            type="text",
            text=f"📋 Список чатов ({len(chats)}):\n\n{result}"
        )]
    except AuthorizationRequiredError as e:
        return [TextContent(type="text", text=str(e))]
    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка: {str(e)}")]


async def get_messages_handler(arguments: dict) -> list[TextContent]:
    """Получить сообщения из чата

    Arguments:
        chat_id: ID чата
        limit: количество сообщений (default: 10)
    """
    try:
        client = await get_client()
        chat_id = arguments.get('chat_id')
        limit = arguments.get('limit', 10)

        if not chat_id:
            return [TextContent(type="text", text="❌ Не указан chat_id")]

        messages_text = []

        async def fetch_messages():
            nonlocal messages_text
            async for message in client.get_chat_history(chat_id, limit=limit):
                # Используем новую функцию для полного форматирования
                formatted = format_message_text(message)
                messages_text.append(formatted)

        await with_timeout(fetch_messages(), timeout_seconds=30)

        return [TextContent(
            type="text",
            text=f"📨 Сообщения из чата {chat_id}:\n\n" + "\n\n".join(messages_text)
        )]
    except AuthorizationRequiredError as e:
        return [TextContent(type="text", text=str(e))]
    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка: {str(e)}")]


async def send_message_handler(arguments: dict) -> list[TextContent]:
    """Отправить текстовое сообщение

    Arguments:
        chat_id: ID чата
        text: текст сообщения
        parse_mode: режим форматирования (Markdown, MarkdownV2, HTML, None)
        disable_web_page_preview: отключить превью ссылок
        disable_notification: отправить без звука
        reply_to_message_id: ответить на сообщение
    """
    try:
        from pyrogram.enums import ParseMode

        client = await get_client()
        chat_id = arguments.get('chat_id')
        text = arguments.get('text')
        parse_mode_str = arguments.get('parse_mode')
        disable_web_page_preview = arguments.get('disable_web_page_preview')
        disable_notification = arguments.get('disable_notification')
        reply_to_message_id = arguments.get('reply_to_message_id')

        if not chat_id or not text:
            return [TextContent(type="text", text="❌ Не указан chat_id или text")]

        # Определяем parse_mode
        # Pyrogram поддерживает: Markdown, HTML, или DEFAULT (оба вместе)
        # Markdown: **bold**, *italic*, `code`, [link](url)
        # HTML: <b>bold</b>, <i>italic</i>, <code>code</code>, <a href='url'>link</a>
        # Примечание: blockquote (> quote) НЕ поддерживается через parse_mode
        parse_mode = None
        if parse_mode_str:
            mode_upper = parse_mode_str.upper()
            if mode_upper == "MARKDOWN":
                parse_mode = ParseMode.MARKDOWN
            elif mode_upper == "HTML":
                parse_mode = ParseMode.HTML
            elif mode_upper == "MARKDOWNV2":
                parse_mode = ParseMode.MARKDOWN  # Pyrogram использует MARKDOWN (без блокquote)

        # Формируем параметры отправки
        send_kwargs = {}
        if parse_mode:
            send_kwargs['parse_mode'] = parse_mode
        if disable_web_page_preview is not None:
            send_kwargs['disable_web_page_preview'] = disable_web_page_preview
        if disable_notification is not None:
            send_kwargs['disable_notification'] = disable_notification
        if reply_to_message_id is not None:
            send_kwargs['reply_to_message_id'] = reply_to_message_id

        message = await with_timeout(
            client.client.send_message(chat_id, text, **send_kwargs),
            timeout_seconds=15
        )

        return [TextContent(
            type="text",
            text=f"✅ Сообщение отправлено (ID: {message.id})"
        )]
    except AuthorizationRequiredError as e:
        return [TextContent(type="text", text=str(e))]
    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка: {str(e)}")]


async def delete_messages_handler(arguments: dict) -> list[TextContent]:
    """Удалить сообщения по ID

    Arguments:
        chat_id: ID чата
        message_ids: список ID или диапазон "258284-258276"
        revoke: True - удалить для всех, False/None - только у себя
    """
    try:
        client = await get_client()
        chat_id = arguments.get('chat_id')
        message_ids_input = arguments.get('message_ids')
        revoke = arguments.get('revoke')

        if not chat_id or not message_ids_input:
            return [TextContent(type="text", text="❌ Не указан chat_id или message_ids")]

        # Парсим message_ids (поддержка диапазонов)
        message_ids = parse_message_ids(message_ids_input)

        if not message_ids:
            return [TextContent(type="text", text="❌ Неверный формат message_ids")]

        await with_timeout(client.delete_messages(chat_id, message_ids, revoke=revoke), timeout_seconds=30)

        revoke_text = " для всех участников" if revoke else " только у вас"
        return [TextContent(
            type="text",
            text=f"✅ Удалено {len(message_ids)} сообщений{revoke_text}: {message_ids[:10]}{'...' if len(message_ids) > 10 else ''}"
        )]
    except AuthorizationRequiredError as e:
        return [TextContent(type="text", text=str(e))]
    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка: {str(e)}")]


async def delete_by_pattern_handler(arguments: dict) -> list[TextContent]:
    """Удалить сообщения по паттерну

    Arguments:
        chat_id: ID чата
        patterns: список паттернов для поиска
        hours: за сколько часов искать (default: 24)
        dry_run: только показать, не удалять (default: false)
        revoke: True - удалить для всех, False/None - только у себя
    """
    try:
        client = await get_client()
        chat_id = arguments.get('chat_id')
        patterns = arguments.get('patterns', [])
        hours = arguments.get('hours', 24)
        dry_run = arguments.get('dry_run', False)
        revoke = arguments.get('revoke')

        if not chat_id:
            return [TextContent(type="text", text="❌ Не указан chat_id")]

        if not patterns:
            patterns = ["Watchtower updates on", "Error response from daemon", "client version 1.25 is too old"]

        from datetime import timedelta
        chat = await with_timeout(client.get_chat(chat_id), timeout_seconds=10)
        threshold = datetime.now() - timedelta(hours=hours)

        deleted_count = 0
        checked_count = 0
        batch_ids = []

        async def scan_and_delete():
            nonlocal deleted_count, checked_count, batch_ids
            async for message in client.get_chat_history(chat.id):
                checked_count += 1
                if message.date and message.date < threshold:
                    break

                if message.text:
                    text_lower = message.text.lower()
                    if all(pattern.lower() in text_lower for pattern in patterns):
                        batch_ids.append(message.id)
                        deleted_count += 1

                        if len(batch_ids) >= 100:
                            if not dry_run:
                                await client.delete_messages(chat.id, batch_ids, revoke=revoke)
                            batch_ids = []

            if batch_ids and not dry_run:
                await client.delete_messages(chat.id, batch_ids, revoke=revoke)

        await with_timeout(scan_and_delete(), timeout_seconds=60)

        action = "найдено для удаления" if dry_run else "удалено"
        revoke_text = " для всех" if revoke else " только у вас"
        return [TextContent(
            type="text",
            text=f"✅ {action} {deleted_count} из {checked_count} сообщений{revoke_text} (период: {hours}ч, паттерны: {patterns})"
        )]
    except AuthorizationRequiredError as e:
        return [TextContent(type="text", text=str(e))]
    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка: {str(e)}")]


async def get_chat_info_handler(arguments: dict) -> list[TextContent]:
    """Получить информацию о чате

    Arguments:
        chat_id: ID чата
    """
    try:
        client = await get_client()
        chat_id = arguments.get('chat_id')

        if not chat_id:
            return [TextContent(type="text", text="❌ Не указан chat_id")]

        chat = await with_timeout(client.get_chat(chat_id), timeout_seconds=10)

        info = f"""
📢 Информация о чате:
ID: {chat.id}
Название: {chat.title or 'N/A'}
Тип: {chat.type.value if hasattr(chat.type, 'value') else str(chat.type)}
Username: {getattr(chat, 'username', 'N/A')}
Участников: {getattr(chat, 'members_count', 'N/A')}
Описание: {getattr(chat, 'description', 'N/A')[:200] if getattr(chat, 'description', None) else 'N/A'}
        """.strip()

        return [TextContent(type="text", text=info)]
    except AuthorizationRequiredError as e:
        return [TextContent(type="text", text=str(e))]
    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка: {str(e)}")]


# ===== AUTH HANDLERS =====

import json
from pathlib import Path

# Файл для сохранения состояния авторизации между запусками контейнера
_AUTH_STATE_FILE = Path("/app/sessions/.mcp_auth_state.json")


def _save_auth_state(phone: str):
    """Сохранить телефон в файл на volume"""
    _AUTH_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(_AUTH_STATE_FILE, 'w') as f:
        json.dump({'phone': phone, 'timestamp': datetime.now().isoformat()}, f)


def _load_auth_state():
    """Загрузить телефон из файла"""
    if _AUTH_STATE_FILE.exists():
        try:
            with open(_AUTH_STATE_FILE) as f:
                data = json.load(f)
                return data.get('phone')
        except:
            pass
    return None


def _clear_auth_state():
    """Удалить файл состояния"""
    if _AUTH_STATE_FILE.exists():
        _AUTH_STATE_FILE.unlink()


async def auth_check_handler(arguments: dict) -> list[TextContent]:
    """Проверить статус авторизации сессии"""
    try:
        # Создаём временный клиент для проверки
        test_client = TelegramClient(session_name=os.getenv('TELEGRAM_SESSION_NAME', 'cleanup'))

        await test_client.client.connect()
        is_authorized = await test_client.client.is_authorization_authorized()

        if is_authorized:
            me = await test_client.client.get_me()
            await test_client.client.disconnect()

            result = f"""
✅ Сессия авторизована и готова к работе

👤 Аккаунт:
   Имя: {me.first_name} {me.last_name or ''}
   Телефон: {me.phone_number}
   Username: @{me.username if me.username else 'не указан'}

Теперь можно использовать все MCP tools для работы с Telegram!
            """.strip()

            return [TextContent(type="text", text=result)]
        else:
            await test_client.client.disconnect()

            result = """
❌ Сессия не авторизована

Для авторизации выполните следующие шаги:

1. Вызовите auth_send_code с вашим номером телефона
   Пример: "Отправь код на телефон +79991234567"

2. Введите код из SMS через auth_sign_in
   Пример: "Введи код 12345 из Telegram"

3. Если включена двухфакторная аутентификация, повторите с паролем
   Пример: "Введи код 12345 и пароль my_password"
            """.strip()

            return [TextContent(type="text", text=result)]

    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка проверки сессии: {str(e)}")]


async def auth_send_code_handler(arguments: dict) -> list[TextContent]:
    """Шаг 1: Отправить код на телефон"""

    try:
        # Проверим - может уже авторизованы?
        try:
            test_client = TelegramClient(session_name=os.getenv('TELEGRAM_SESSION_NAME', 'cleanup'))
            await test_client.client.connect()
            is_authorized = await test_client.client.is_authorization_authorized()
            await test_client.client.disconnect()

            if is_authorized:
                return [TextContent(type="text", text="✅ Вы уже авторизованы! Сессия активна и готова к работе. Используйте auth_check для получения информации об аккаунте.")]
        except:
            pass  # Игнорируем ошибки проверки, пробуем авторизовать

        phone = arguments.get('phone')
        if not phone:
            return [TextContent(type="text", text="❌ Не указан номер телефона. Используйте: auth_send_code(phone='+79991234567')")]

        # Создаём временный клиент для отправки кода
        temp_client = TelegramClient(session_name=os.getenv('TELEGRAM_SESSION_NAME', 'cleanup'))
        await temp_client.client.connect()

        # Отправляем код на телефон
        await temp_client.client.send_code(phone)

        # Сохраняем телефон в файл на volume для следующего запуска контейнера
        _save_auth_state(phone)

        # Отключаем клиент (сессия сохраняется)
        await temp_client.client.disconnect()

        result = f"""
✅ Код отправлен на телефон {phone}

📋 Следующие шаги:

1. Проверьте SMS от Telegram
2. Вызовите auth_sign_in с кодом из сообщения
   Пример: "Введи код 12345 из Telegram"

3. Если включена двухфакторная аутентификация (2FA), вам потребуется также ввести пароль
   Пример: "Введи код 12345 и пароль ваш_пароль_2fa"
        """.strip()

        return [TextContent(type="text", text=result)]

    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка отправки кода: {str(e)}")]


async def auth_sign_in_handler(arguments: dict) -> list[TextContent]:
    """Шаг 2: Ввести код (и пароль если нужна 2FA)"""

    # Загружаем телефон из файла (сохранен из предыдущего запуска контейнера)
    phone = _load_auth_state()
    if not phone:
        return [TextContent(type="text", text="❌ Сначала нужно отправить код через auth_send_code. Пример: \"Отправь код на телефон +79991234567\"")]

    try:
        code = arguments.get('code')
        password = arguments.get('password')

        if not code:
            return [TextContent(type="text", text="❌ Не указан код. Используйте: auth_sign_in(code='12345')")]

        # Создаём клиент и подключаемся к сессии
        auth_client = TelegramClient(session_name=os.getenv('TELEGRAM_SESSION_NAME', 'cleanup'))
        await auth_client.client.connect()

        # Пытаемся авторизоваться с кодом
        try:
            await auth_client.client.sign_in(phone, code)

        except Exception as e:
            error_str = str(e).lower()

            # Если нужна двухфакторная аутентификация
            if 'two' in error_str or 'password' in error_str or '2fa' in error_str:
                if not password:
                    result = """
🔐 ТРЕБУЕТСЯ ДВУХФАКТОРНАЯ АУТЕНТИФИКАЦИЯ

На вашем аккаунте включена двухфакторная аутентификация (дополнительный пароль).

Введите команду в формате:
> Введи код 12345 и пароль мой_пароль_2fa

Или просто:
> 12345 мой_пароль_2fa
                    """.strip()
                    return [TextContent(type="text", text=result)]

                # Авторизуемся с паролем
                await auth_client.client.sign_in(password=password)
            else:
                # Другая ошибка - пробрасываем дальше
                raise

        # Авторизация успешна!
        me = await auth_client.client.get_me()

        # Сохраняем сессию на диск
        await auth_client.client.save_session()
        await auth_client.client.disconnect()

        # Очищаем файл состояния авторизации
        _clear_auth_state()

        result = f"""
🎉 АВТОРИЗАЦИЯ УСПЕШНА!

✅ Сессия сохранена и готова к работе

👤 Вы вошли как:
   Имя: {me.first_name} {me.last_name or ''}
   Телефон: {me.phone_number}
   Username: @{me.username if me.username else 'не указан'}

Теперь можно использовать все MCP tools:
• list_chats - показать все чаты
• get_messages - прочитать сообщения
• send_message - отправить сообщение
• delete_messages - удалить сообщения
• delete_by_pattern - удалить по паттерну
• get_chat_info - информация о чате
        """.strip()

        return [TextContent(type="text", text=result)]

    except Exception as e:
        return [TextContent(type="text", text=f"❌ Ошибка авторизации: {str(e)}")]


# ===== SERVER SETUP =====

async def main():
    """Запуск MCP сервера"""
    server = Server("telegram-mcp-server")

    # Регистрируем tools
    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            Tool(
                name="telegram_list_chats",
                description="List all Telegram chats with IDs",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False
                }
            ),
            Tool(
                name="telegram_get_messages",
                description="Get recent messages from chat",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "chat_id": {
                            "type": "integer",
                            "description": "ID чата (можно получить через list_chats)"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Количество сообщений (по умолчанию 10)",
                            "default": 10
                        }
                    },
                    "required": ["chat_id"],
                    "additionalProperties": False
                }
            ),
            Tool(
                name="telegram_send_message",
                description="Send text message to chat",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "chat_id": {"type": "integer"},
                        "text": {"type": "string"}
                    },
                    "required": ["chat_id", "text"],
                    "additionalProperties": False
                }
            ),
            Tool(
                name="telegram_delete_messages",
                description="Delete messages by ID. Use comma-separated IDs or range like '100-200'",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "chat_id": {"type": "integer"},
                        "message_ids": {"type": "string"}
                    },
                    "required": ["chat_id", "message_ids"],
                    "additionalProperties": False
                }
            ),
            Tool(
                name="telegram_delete_by_pattern",
                description="Delete messages matching patterns from last N hours",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "chat_id": {"type": "integer"},
                        "patterns": {"type": "array", "items": {"type": "string"}},
                        "hours": {"type": "integer", "default": 24}
                    },
                    "required": ["chat_id"],
                    "additionalProperties": False
                }
            ),
            Tool(
                name="telegram_get_chat_info",
                description="Get information about chat",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "chat_id": {
                            "type": "integer",
                            "description": "ID чата"
                        }
                    },
                    "required": ["chat_id"],
                    "additionalProperties": False
                }
            ),
            # ===== AUTH TOOLS =====
            Tool(
                name="telegram_auth_check",
                description="Check if Telegram session is authorized",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False
                }
            ),
            Tool(
                name="telegram_auth_send_code",
                description="Send verification code to phone (authorization step 1)",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "phone": {"type": "string"}
                    },
                    "required": ["phone"],
                    "additionalProperties": False
                }
            ),
            Tool(
                name="telegram_auth_sign_in",
                description="Sign in with code from SMS (authorization step 2)",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "code": {"type": "string"},
                        "password": {"type": "string"}
                    },
                    "required": ["code"],
                    "additionalProperties": False
                }
            )
        ]

    # Обработчик вызова tools
    @server.call_tool()
    async def call_tool(name: str, arguments: dict) -> list[TextContent]:
        log_debug(f"Tool called: {name} with args: {arguments}")
        handlers = {
            "telegram_list_chats": list_chats_handler,
            "telegram_get_messages": get_messages_handler,
            "telegram_send_message": send_message_handler,
            "telegram_delete_messages": delete_messages_handler,
            "telegram_delete_by_pattern": delete_by_pattern_handler,
            "telegram_get_chat_info": get_chat_info_handler,
            "telegram_auth_check": auth_check_handler,
            "telegram_auth_send_code": auth_send_code_handler,
            "telegram_auth_sign_in": auth_sign_in_handler
        }
        handler = handlers.get(name)
        if handler:
            try:
                result = await handler(arguments)
                log_debug(f"Tool {name} completed successfully")
                return result
            except Exception as e:
                log_debug(f"Tool {name} failed: {str(e)}")
                raise
        else:
            return [TextContent(type="text", text=f"Неизвестный tool: {name}")]

    # Запускаем сервер
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())
