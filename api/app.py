#!/usr/bin/env python3
"""
REST API для управления Telegram скриптов
Использует одно постоянное соединение с Telegram
"""

from fastapi import FastAPI, HTTPException, Depends, Header, File, UploadFile, Form
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import asyncio
import os
import logging

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/tmp/api_debug.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

from telegram_client import TelegramClient

API_SECRET_KEY = os.getenv('API_SECRET_KEY', 'change-me-in-production')

# Глобальный клиент
_client = None
_client_started = False
# Semaphore ограничивает параллельные операции с Telegram
# Pyrogram сам умеет управлять очередью, но Semaphore защищает от flood control
_telegram_semaphore = asyncio.Semaphore(10)  # max 10 параллельных операций


# Pydantic модели для запросов
class MessageDelete(BaseModel):
    message_ids: List[int] | int | str = Field(
        ...,
        description="ID сообщений: 123, [123,456], или '258284-258276' для диапазона",
        examples=[
            [123, 124, 125],
            "258280-258290",
            123
        ]
    )
    revoke: bool | None = Field(
        None,
        description="Удалить для всех участников (True) или только у себя (False/None)",
        examples=[True, False, None]
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "message_ids": [123, 124, 125],
                    "revoke": True
                },
                {
                    "message_ids": "258280-258290",
                    "revoke": False
                },
                {
                    "message_ids": 123
                }
            ]
        }
    }

class DeleteByPattern(BaseModel):
    hours: int = Field(
        24,
        description="Период в часах для поиска сообщений",
        examples=[24, 48, 168]
    )
    patterns: List[str] = Field(
        default_factory=lambda: [
            "Watchtower updates on",
            "Error response from daemon",
            "client version 1.25 is too old"
        ],
        description="Список паттернов для поиска (все должны совпадать)",
        examples=[
            ["Watchtower updates on", "Error response from daemon"],
            ["spam", "advertisement"],
            ["error"]
        ]
    )
    dry_run: bool = Field(
        False,
        description="Только показать, не удалять (тестовый режим)",
        examples=[True, False]
    )
    revoke: bool | None = Field(
        None,
        description="Удалить для всех участников (True) или только у себя (False/None)",
        examples=[True, False, None]
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "hours": 24,
                    "patterns": ["Watchtower updates on", "Error response from daemon"],
                    "dry_run": False,
                    "revoke": True
                },
                {
                    "hours": 48,
                    "patterns": ["spam", "advertisement"],
                    "dry_run": True,
                    "revoke": False
                },
                {
                    "hours": 24,
                    "patterns": ["error"],
                    "dry_run": False
                }
            ]
        }
    }

class SendMessage(BaseModel):
    text: str
    disable_web_page_preview: Optional[bool] = None
    disable_notification: Optional[bool] = None
    reply_to_message_id: Optional[int] = None

# Модели для авторизации
class AuthSendCode(BaseModel):
    phone: str = Field(..., description="Номер телефона с кодом страны (например: +79991234567)")

class AuthSignIn(BaseModel):
    code: str = Field(..., description="Код из Telegram")
    password: Optional[str] = Field(None, description="Двухфакторная аутентификация (если включена)")


# Глобальное состояние авторизации
_auth_client = None
_auth_phone = None


# Lifespan manager для async клиента
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global _client
    _client = TelegramClient()
    yield
    # Shutdown
    global _client_started
    if _client_started:
        await _client.client.stop()


app = FastAPI(
    title="Telegram Manager API",
    description="REST API для управления Telegram",
    version="2.0.0",
    lifespan=lifespan
)


async def get_client():
    """Получить глобальный клиент (singleton)"""
    global _client, _client_started
    if _client is None:
        _client = TelegramClient()
        _client_started = False
    return _client


async def ensure_client_started():
    """Убедиться что клиент запущен"""
    global _client_started
    client = await get_client()
    if not _client_started:
        await client.client.start()
        _client_started = True
    return client


async def verify_auth(authorization: str = Header(...)):
    """Проверка API ключа"""
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=401, detail='Missing or invalid Authorization header')
    token = authorization.split(' ')[1]
    if token != API_SECRET_KEY:
        raise HTTPException(status_code=403, detail='Invalid API key')
    return token


@app.get('/health')
async def health():
    """Проверка здоровья API"""
    return {
        'status': 'ok',
        'timestamp': datetime.now().isoformat()
    }


# ===== Эндпоинты авторизации =====

@app.post('/auth/send-code')
async def auth_send_code(data: AuthSendCode):
    """
    Шаг 1: Отправить код подтверждения на телефон

    Инструкция:
    1. Введите номер телефона с кодом страны (например: +79991234567)
    2. Дождитесь SMS с кодом от Telegram
    3. Перейдите к шагу 2: POST /auth/sign-in
    """
    global _auth_client, _auth_phone

    try:
        # Создаём временный клиент для авторизации
        _auth_client = TelegramClient()
        _auth_phone = data.phone

        # Отправляем код на телефон (connect происходит автоматически)
        sent = await _auth_client.client.send_code(data.phone)

        return {
            'success': True,
            'message': '✅ Код отправлен на телефон',
            'phone': data.phone,
            'instructions': [
                '1. Проверьте SMS от Telegram',
                '2. Скопируйте код из сообщения',
                '3. Вызовите POST /auth/sign-in с кодом',
                '4. Если включена двухфакторная аутентификация, потребуется также ввести пароль'
            ],
            'next_step': 'POST /auth/sign-in с {"code": "12345"}'
        }

    except Exception as e:
        _auth_client = None
        _auth_phone = None
        raise HTTPException(status_code=400, detail=f'Ошибка отправки кода: {str(e)}')


@app.post('/auth/sign-in')
async def auth_sign_in(data: AuthSignIn):
    """
    Шаг 2: Ввести код из Telegram (и пароль если включена 2FA)

    Инструкция:
    1. Введите код из SMS
    2. Если вернулась ошибка 401 - значит включена двухфакторная аутентификация
    3. Повторите запрос, добавив поле password с вашим паролем 2FA
    """
    global _auth_client, _auth_phone

    if not _auth_client or not _auth_phone:
        raise HTTPException(
            status_code=400,
            detail='Сначала нужно отправить код через POST /auth/send-code'
        )

    try:
        # Пытаемся авторизоваться с кодом
        try:
            # Важно: sign_in принимает только код, телефон сохранён глобально
            await _auth_client.client.sign_in(_auth_phone, data.code)

        except Exception as e:
            error_str = str(e).lower()

            # Если нужна двухфакторная аутентификация
            if 'two' in error_str or 'password' in error_str or '2fa' in error_str:
                if not data.password:
                    raise HTTPException(
                        status_code=401,
                        detail={
                            'error': 'ТРЕБУЕТСЯ ДВУХФАКТОРНАЯ АУТЕНТИФИКАЦИЯ',
                            'message': 'На вашем аккаунте включена двухфакторная аутентификация',
                            'instructions': [
                                'Повторите запрос, добавив поле password:',
                                '{"code": "12345", "password": "ваш_пароль_2fa"}'
                            ]
                        }
                    )

                # Авторизуемся с паролем
                await _auth_client.client.sign_in(password=data.password)
            else:
                # Другая ошибка - пробрасываем дальше
                raise

        # Авторизация успешна!
        # Получаем информацию об аккаунте
        me = await _auth_client.client.get_me()

        # Важно: сохраняем сессию на диск
        await _auth_client.client.save_session()

        # Останавливаем временный клиент
        await _auth_client.client.disconnect()

        # Сбрасываем глобальное состояние
        _auth_client = None
        _auth_phone = None

        return {
            'success': True,
            'message': '✅ Авторизация успешна! Сессия сохранена.',
            'account': {
                'id': me.id,
                'first_name': me.first_name,
                'last_name': me.last_name,
                'username': me.username,
                'phone': me.phone_number
            },
            'next': 'Теперь можно использовать все API endpoints'
        }

    except HTTPException:
        raise
    except Exception as e:
        _auth_client = None
        _auth_phone = None
        raise HTTPException(status_code=400, detail=f'Ошибка авторизации: {str(e)}')


@app.get('/auth/check')
async def auth_check():
    """
    Проверить статус авторизации сессии

    Возвращает информацию о текущем аккаунте, если сессия авторизована
    """
    try:
        # Создаём временный клиент для проверки
        test_client = TelegramClient()

        # Проверяем, авторизованы ли мы (подключение без запроса кода)
        await test_client.client.connect()

        is_authorized = await test_client.client.is_authorization_authorized()

        if is_authorized:
            me = await test_client.client.get_me()
            await test_client.client.disconnect()

            return {
                'authorized': True,
                'message': '✅ Сессия авторизована и готова к работе',
                'account': {
                    'id': me.id,
                    'first_name': me.first_name,
                    'last_name': me.last_name,
                    'username': me.username,
                    'phone': me.phone_number
                }
            }
        else:
            await test_client.client.disconnect()
            return {
                'authorized': False,
                'message': '❌ Сессия не авторизована',
                'instructions': [
                    '1. Вызовите POST /auth/send-code с вашим номером телефона',
                    '2. Введите код из SMS через POST /auth/sign-in'
                ]
            }

    except Exception as e:
        return {
            'authorized': False,
            'error': str(e),
            'message': '❌ Сессия не найдена или повреждена',
            'instructions': [
                'Пройдите авторизацию заново:',
                '1. POST /auth/send-code',
                '2. POST /auth/sign-in'
            ]
        }


@app.delete('/auth/reset')
async def auth_reset():
    """Удалить текущую сессию (для повторной авторизации)"""
    import glob

    try:
        # Находим файлы сессии
        session_files = glob.glob('sessions/cleanup.session*')

        # Удаляем
        import os
        for f in session_files:
            os.remove(f)

        return {
            'success': True,
            'message': 'Сессия удалена. Используйте POST /auth/send-code для авторизации',
            'deleted_files': session_files
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Ошибка удаления сессии: {str(e)}')


@app.get('/api/chats')
async def get_chats(auth: str = Depends(verify_auth)):
    """Получить список всех чатов"""
    async with _telegram_semaphore:
        client = await ensure_client_started()
        chats = []

        async for dialog in client.get_dialogs():
            chat = dialog.chat

            if chat.title:
                name = chat.title
            elif chat.first_name:
                name = f"{chat.first_name} {chat.last_name or ''}".strip()
            else:
                name = "Unknown"

            chat_type = str(chat.type).split('.')[-1]

            chat_data = {
                'id': chat.id,
                'name': name,
                'type': chat_type,
                'username': chat.username if hasattr(chat, 'username') and chat.username else None
            }

            if hasattr(chat, 'members_count') and chat.members_count:
                chat_data['members_count'] = chat.members_count

            chats.append(chat_data)

        return {
            'success': True,
            'chats': chats
        }


def extract_media_info(message):
    """Извлечь информацию о медиа файле из сообщения"""
    if not message.media:
        return None

    media_info = {'type': str(message.media).split('.')[-1]}

    # Фото
    if hasattr(message.media, 'photo'):
        media_info['media_type'] = 'photo'
        if message.media.photo and hasattr(message.media.photo, 'file_size'):
            media_info['file_size'] = message.media.photo.file_size

    # Видео/Гифка
    elif hasattr(message.media, 'video'):
        media_info['media_type'] = 'video'
        if message.media.video:
            if hasattr(message.media.video, 'width'):
                media_info['width'] = message.media.video.width
            if hasattr(message.media.video, 'height'):
                media_info['height'] = message.media.video.height
            if hasattr(message.media.video, 'duration'):
                media_info['duration'] = message.media.video.duration
            if hasattr(message.media.video, 'file_name'):
                media_info['file_name'] = message.media.video.file_name
            if hasattr(message.media.video, 'thumb'):
                media_info['has_thumbnail'] = bool(message.media.video.thumb)

    # Документ
    elif hasattr(message.media, 'document'):
        media_info['media_type'] = 'document'
        doc = message.media.document
        if doc:
            if hasattr(doc, 'file_id'):
                media_info['file_id'] = doc.file_id
            if hasattr(doc, 'file_ref'):
                media_info['file_ref'] = doc.file_ref
            if hasattr(doc, 'file_name') and doc.file_name:
                media_info['file_name'] = doc.file_name
            if hasattr(doc, 'mime_type') and doc.mime_type:
                media_info['mime_type'] = doc.mime_type
            if hasattr(doc, 'file_size') and doc.file_size:
                media_info['file_size'] = doc.file_size
            if hasattr(doc, 'date') and doc.date:
                media_info['file_date'] = doc.date.isoformat()
            if hasattr(doc, 'thumb'):
                media_info['has_thumbnail'] = bool(doc.thumb)

    # Аудио
    elif hasattr(message.media, 'audio'):
        media_info['media_type'] = 'audio'
        if message.media.audio:
            if hasattr(message.media.audio, 'duration'):
                media_info['duration'] = message.media.audio.duration
            if hasattr(message.media.audio, 'file_name'):
                media_info['file_name'] = message.media.audio.file_name
            if hasattr(message.media.audio, 'performer'):
                media_info['performer'] = message.media.audio.performer
            if hasattr(message.media.audio, 'title'):
                media_info['title'] = message.media.audio.title

    # Голосовое сообщение
    elif hasattr(message.media, 'voice'):
        media_info['media_type'] = 'voice'
        if message.media.voice and hasattr(message.media.voice, 'duration'):
            media_info['duration'] = message.media.voice.duration

    # Стикер
    elif hasattr(message.media, 'sticker'):
        media_info['media_type'] = 'sticker'
        if message.media.sticker:
            if hasattr(message.media.sticker, 'emoji'):
                media_info['emoji'] = message.media.sticker.emoji
            if hasattr(message.media.sticker, 'set_name'):
                media_info['set_name'] = message.media.sticker.set_name

    # Видео-кружочек
    elif hasattr(message.media, 'video_note'):
        media_info['media_type'] = 'video_note'
        if message.media.video_note and hasattr(message.media.video_note, 'duration'):
            media_info['duration'] = message.media.video_note.duration

    return media_info


def extract_sender_info(message):
    """Извлечь информацию об отправителе"""
    sender = {}

    if message.from_user:
        sender['type'] = 'user'
        sender['id'] = message.from_user.id
        if hasattr(message.from_user, 'first_name') and message.from_user.first_name:
            sender['first_name'] = message.from_user.first_name
        if hasattr(message.from_user, 'last_name') and message.from_user.last_name:
            sender['last_name'] = message.from_user.last_name
        if hasattr(message.from_user, 'username') and message.from_user.username:
            sender['username'] = message.from_user.username
        if hasattr(message.from_user, 'phone') and message.from_user.phone:
            sender['phone'] = message.from_user.phone
    elif message.from_chat:
        sender['type'] = 'chat'
        sender['id'] = message.from_chat.id
        if hasattr(message.from_chat, 'title') and message.from_chat.title:
            sender['title'] = message.from_chat.title
        if hasattr(message.from_chat, 'username') and message.from_chat.username:
            sender['username'] = message.from_chat.username
    elif message.sender_chat:
        sender['type'] = 'channel'
        sender['id'] = message.sender_chat.id
        if hasattr(message.sender_chat, 'title') and message.sender_chat.title:
            sender['title'] = message.sender_chat.title
        if hasattr(message.sender_chat, 'username') and message.sender_chat.username:
            sender['username'] = message.sender_chat.username
    else:
        sender['type'] = 'unknown'

    return sender


def extract_forward_info(message):
    """Извлечь информацию о пересылке"""
    if not message.forward_date:
        return None

    forward_info = {
        'date': message.forward_date.isoformat()
    }

    if message.forward_from:
        forward_info['from'] = {
            'type': 'user',
            'id': message.forward_from.id
        }
        if hasattr(message.forward_from, 'first_name') and message.forward_from.first_name:
            forward_info['from']['first_name'] = message.forward_from.first_name
        if hasattr(message.forward_from, 'last_name') and message.forward_from.last_name:
            forward_info['from']['last_name'] = message.forward_from.last_name
        if hasattr(message.forward_from, 'username') and message.forward_from.username:
            forward_info['from']['username'] = message.forward_from.username

    elif message.forward_from_chat:
        forward_info['from'] = {
            'type': 'chat' if hasattr(message.forward_from_chat, 'members_count') else 'channel',
            'id': message.forward_from_chat.id
        }
        if hasattr(message.forward_from_chat, 'title') and message.forward_from_chat.title:
            forward_info['from']['title'] = message.forward_from_chat.title
        if hasattr(message.forward_from_chat, 'username') and message.forward_from_chat.username:
            forward_info['from']['username'] = message.forward_from_chat.username

    elif message.forward_signature:
        forward_info['signature'] = message.forward_signature

    # Сохраняем оригинальный ID сообщения если есть
    if hasattr(message, 'forward_from_message_id') and message.forward_from_message_id:
        forward_info['original_message_id'] = message.forward_from_message_id

    return forward_info


def extract_message_data(message):
    """Извлечь полную информацию о сообщении"""
    # Текст и caption - проверяем все возможные источники
    text = getattr(message, 'text', None)

    # Caption может быть в разных местах в зависимости от типа медиа
    caption = None
    if hasattr(message, 'caption'):
        caption = message.caption

    # Для некоторых типов медиа caption может быть внутри media объекта
    if not caption and message.media and hasattr(message.media, 'caption'):
        caption = message.media.caption

    # Логирование для отладки
    if message.media:
        logger.debug(f"Message {message.id}: media_type={type(message.media).__name__}, text={repr(text)[:50]}, caption={repr(caption)[:50]}")
        logger.debug(f"  hasattr(message, 'caption')={hasattr(message, 'caption')}")
        if hasattr(message, 'caption'):
            logger.debug(f"  message.caption={repr(message.caption)[:100]}")
        if hasattr(message.media, 'caption'):
            logger.debug(f"  message.media.caption={repr(message.media.caption)[:100]}")

    msg_data = {
        'id': message.id,
        'date': message.date.isoformat() if message.date else None,
        'text': text,
        'caption': caption
    }

    # Отправитель
    sender = extract_sender_info(message)
    if sender.get('type') != 'unknown':
        msg_data['sender'] = sender

    # Информация о пересылке
    if message.forward_date:
        forward_info = extract_forward_info(message)
        if forward_info:
            msg_data['forward'] = forward_info

    # Ответ на сообщение
    if hasattr(message, 'reply_to_message_id') and message.reply_to_message_id:
        msg_data['reply_to_message_id'] = message.reply_to_message_id
        if hasattr(message, 'reply_to_top_message_id') and message.reply_to_top_message_id:
            msg_data['reply_to_top_message_id'] = message.reply_to_top_message_id

    # Редактирование
    if hasattr(message, 'edit_date') and message.edit_date:
        msg_data['edit_date'] = message.edit_date.isoformat()

    # Просмотры и форварды
    if hasattr(message, 'views') and message.views:
        msg_data['views'] = message.views
    if hasattr(message, 'forwards') and message.forwards:
        msg_data['forwards'] = message.forwards

    # Медиа
    media_info = extract_media_info(message)
    if media_info:
        msg_data['media'] = media_info

    # Сущности (entities) - форматирование текста
    if hasattr(message, 'entities') and message.entities:
        msg_data['entities'] = [
            {
                'type': str(e.type).split('.')[-1],
                'offset': e.offset,
                'length': e.length
            }
            for e in message.entities
        ]

    # Caption entities
    if hasattr(message, 'caption_entities') and message.caption_entities:
        msg_data['caption_entities'] = [
            {
                'type': str(e.type).split('.')[-1],
                'offset': e.offset,
                'length': e.length
            }
            for e in message.caption_entities
        ]

    # Отправлен без звука?
    if hasattr(message, 'silent') and message.silent:
        msg_data['silent'] = True

    # Pinned message
    if hasattr(message, 'pinned') and message.pinned:
        msg_data['pinned'] = True

    return msg_data


@app.get('/api/messages/{chat_id}')
async def get_messages(
    chat_id: int,
    limit: int = 10,
    offset: int = 0,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    auth: str = Depends(verify_auth)
):
    """Получить сообщения из чата"""
    async with _telegram_semaphore:
        client = await ensure_client_started()
        chat = await client.get_chat(chat_id)

        from_date = datetime.strptime(date_from, '%Y-%m-%d') if date_from else None
        to_date = datetime.strptime(date_to, '%Y-%m-%d') if date_to else None

        messages = []
        skipped = 0
        shown = 0

        async for message in client.get_chat_history(chat.id):
            if skipped < offset:
                skipped += 1
                continue

            if from_date and message.date < from_date:
                break
            if to_date and message.date > to_date:
                continue

            # Используем новую функцию для полного извлечения данных
            msg_data = extract_message_data(message)
            messages.append(msg_data)
            shown += 1

            if shown >= limit:
                break

        return {
            'success': True,
            'messages': messages
        }


@app.post('/api/messages/{chat_id}/delete-by-pattern')
async def delete_by_pattern(
    chat_id: int,
    data: DeleteByPattern,
    auth: str = Depends(verify_auth)
):
    """Удалить сообщения по паттерну

    Параметр revoke:
    - True: удалить для всех участников
    - False/None: удалить только у себя
    """
    async with _telegram_semaphore:
        client = await ensure_client_started()

        chat = await client.get_chat(chat_id)
        threshold = datetime.now() - timedelta(hours=data.hours)

        deleted_count = 0
        checked_count = 0
        batch_ids = []

        async for message in client.get_chat_history(chat.id):
            checked_count += 1

            if message.date < threshold:
                break

            if not message.text:
                continue

            if all(pattern in message.text for pattern in data.patterns):
                batch_ids.append(message.id)

                if len(batch_ids) >= 50:
                    if not data.dry_run:
                        await client.delete_messages(chat.id, batch_ids, revoke=data.revoke)
                    deleted_count += len(batch_ids)
                    batch_ids = []

        if batch_ids:
            if not data.dry_run:
                await client.delete_messages(chat.id, batch_ids, revoke=data.revoke)
            deleted_count += len(batch_ids)

        return {
            'success': True,
            'result': {
                'deleted': deleted_count,
                'checked': checked_count,
                'dry_run': data.dry_run,
                'revoke': data.revoke
            }
        }


def parse_message_ids(ids_input):
    """Парсит message_ids - поддерживает числа, строки с диапазонами и списки"""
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

                if start_id > end_id:
                    start_id, end_id = end_id, start_id

                result.extend(range(start_id, end_id + 1))
            except ValueError:
                pass
        else:
            try:
                result.append(int(ids_input.strip()))
            except ValueError:
                pass

    return result


@app.post('/api/messages/{chat_id}/delete')
async def delete_messages_endpoint(
    chat_id: int,
    data: MessageDelete,
    auth: str = Depends(verify_auth)
):
    """Удалить сообщения по ID - поддерживает диапазоны через дефис

    Параметр revoke:
    - True: удалить для всех участников
    - False/None: удалить только у себя
    """
    message_ids = parse_message_ids(data.message_ids)

    if not message_ids:
        raise HTTPException(
            status_code=400,
            detail=f'Invalid message_ids format: {data.message_ids}. Use integers, strings like "258284-258276", or arrays'
        )

    async with _telegram_semaphore:
        client = await ensure_client_started()
        chat = await client.get_chat(chat_id)
        await client.delete_messages(chat.id, message_ids, revoke=data.revoke)

        return {
            'success': True,
            'result': {
                'deleted': len(message_ids),
                'message_ids': message_ids,
                'revoke': data.revoke
            }
        }


@app.get('/api/messages/{chat_id}/old')
async def get_old_messages(
    chat_id: int,
    count: int = 5,
    auth: str = Depends(verify_auth)
):
    """Получить N самых старых сообщений"""
    async with _telegram_semaphore:
        client = await ensure_client_started()

        chat = await client.get_chat(chat_id)
        messages = []

        fetched = 0
        async for message in client.get_chat_history(chat.id, reverse=True):
            if fetched >= count:
                break

            # Используем новую функцию для полного извлечения данных
            msg_data = extract_message_data(message)
            messages.append(msg_data)
            fetched += 1

        return {
            'success': True,
            'messages': messages
        }


@app.get('/api/messages/{chat_id}/{message_id}/download')
async def download_media(
    chat_id: int,
    message_id: int,
    auth: str = Depends(verify_auth)
):
    """Скачать медиа файл из сообщения"""
    async with _telegram_semaphore:
        client = await ensure_client_started()

        # Получаем сообщение
        messages = await client.get_messages(chat_id, message_id)

        if not messages:
            raise HTTPException(status_code=404, detail='Message not found')

        message = messages[0] if isinstance(messages, list) else messages

        if not message.media:
            raise HTTPException(status_code=404, detail='No media in message')

        # Создаём папку для downloads если нужно
        download_dir = '/tmp/downloads'
        os.makedirs(download_dir, exist_ok=True)

        # Скачиваем файл
        file_path = await client.client.download_media(
            message,
            file_name=os.path.join(download_dir, f"{chat_id}_{message_id}"),
            in_memory=False
        )

        if not file_path:
            raise HTTPException(status_code=500, detail='Failed to download file')

        # Получаем имя файла из медиа или используем ID сообщения
        if hasattr(message.media, 'document') and message.media.document:
            file_name = getattr(message.media.document, 'file_name', f"file_{message_id}")
        elif hasattr(message.media, 'photo'):
            file_name = f"photo_{message_id}.jpg"
        elif hasattr(message.media, 'video') and message.media.video:
            file_name = getattr(message.media.video, 'file_name', f"video_{message_id}.mp4")
        elif hasattr(message.media, 'audio') and message.media.audio:
            file_name = getattr(message.media.audio, 'file_name', f"audio_{message_id}")
        else:
            file_name = f"file_{message_id}"

        return FileResponse(
            path=file_path,
            filename=file_name,
            media_type='application/octet-stream'
        )


@app.post('/api/messages/{chat_id}/send')
async def send_message(
    chat_id: int,
    data: SendMessage,
    auth: str = Depends(verify_auth)
):
    """Отправить текстовое сообщение"""
    async with _telegram_semaphore:
        client = await ensure_client_started()

        message = await client.client.send_message(
            chat_id,
            data.text,
            disable_web_page_preview=data.disable_web_page_preview,
            disable_notification=data.disable_notification,
            reply_to_message_id=data.reply_to_message_id
        )

        return {
            'success': True,
            'result': {
                'message_id': message.id,
                'date': message.date.isoformat(),
                'text': message.text
            }
        }


@app.post('/api/messages/{chat_id}/send-document')
async def send_document(
    chat_id: int,
    file: UploadFile = File(...),
    caption: Optional[str] = Form(None),
    file_name: Optional[str] = Form(None),
    disable_notification: Optional[bool] = Form(False),
    reply_to_message_id: Optional[int] = Form(None),
    auth: str = Depends(verify_auth)
):
    """Отправить документ"""
    # Сохраняем файл временно
    upload_dir = '/tmp/uploads'
    os.makedirs(upload_dir, exist_ok=True)

    temp_path = os.path.join(upload_dir, file.filename or "document")
    with open(temp_path, 'wb') as f:
        f.write(await file.read())

    try:
        async with _telegram_semaphore:
            client = await ensure_client_started()
            message = await client.client.send_document(
                chat_id,
                temp_path,
                caption=caption,
                file_name=file_name or file.filename,
                disable_notification=disable_notification,
                reply_to_message_id=reply_to_message_id
            )

            # Удаляем временный файл
            try:
                os.remove(temp_path)
            except:
                pass

            return {
                'success': True,
                'result': {
                    'message_id': message.id,
                    'date': message.date.isoformat(),
                    'caption': message.caption
                }
            }
    except Exception as e:
        # Очистка при ошибке
        try:
            os.remove(temp_path)
        except:
            pass
        raise


@app.post('/api/messages/{chat_id}/send-photo')
async def send_photo(
    chat_id: int,
    file: UploadFile = File(...),
    caption: Optional[str] = Form(None),
    disable_notification: Optional[bool] = Form(False),
    reply_to_message_id: Optional[int] = Form(None),
    auth: str = Depends(verify_auth)
):
    """Отправить фото"""
    upload_dir = '/tmp/uploads'
    os.makedirs(upload_dir, exist_ok=True)

    temp_path = os.path.join(upload_dir, file.filename or "photo")
    with open(temp_path, 'wb') as f:
        f.write(await file.read())

    try:
        async with _telegram_semaphore:
            client = await ensure_client_started()
            message = await client.client.send_photo(
                chat_id,
                temp_path,
                caption=caption,
                disable_notification=disable_notification,
                reply_to_message_id=reply_to_message_id
            )

            try:
                os.remove(temp_path)
            except:
                pass

            return {
                'success': True,
                'result': {
                    'message_id': message.id,
                    'date': message.date.isoformat(),
                    'caption': message.caption
                }
            }
    except Exception as e:
        try:
            os.remove(temp_path)
        except:
            pass
        raise


@app.post('/api/messages/{chat_id}/send-video')
async def send_video(
    chat_id: int,
    file: UploadFile = File(...),
    caption: Optional[str] = Form(None),
    duration: Optional[int] = Form(None),
    width: Optional[int] = Form(None),
    height: Optional[int] = Form(None),
    disable_notification: Optional[bool] = Form(False),
    reply_to_message_id: Optional[int] = Form(None),
    auth: str = Depends(verify_auth)
):
    """Отправить видео"""
    upload_dir = '/tmp/uploads'
    os.makedirs(upload_dir, exist_ok=True)

    temp_path = os.path.join(upload_dir, file.filename or "video")
    with open(temp_path, 'wb') as f:
        f.write(await file.read())

    try:
        async with _telegram_semaphore:
            client = await ensure_client_started()
            message = await client.client.send_video(
                chat_id,
                temp_path,
                caption=caption,
                duration=duration,
                width=width,
                height=height,
                disable_notification=disable_notification,
                reply_to_message_id=reply_to_message_id
            )

            try:
                os.remove(temp_path)
            except:
                pass

            return {
                'success': True,
                'result': {
                    'message_id': message.id,
                    'date': message.date.isoformat(),
                    'caption': message.caption
                }
            }
    except Exception as e:
        try:
            os.remove(temp_path)
        except:
            pass
        raise
