#!/usr/bin/env python3
"""
REST API для управления Telegram скриптов
Использует одно постоянное соединение с Telegram
"""

from flask import Flask, request, jsonify, send_file
from functools import wraps
import os
import asyncio
from datetime import datetime, timedelta
from threading import Lock, Thread
from werkzeug.utils import secure_filename

from telegram_client import TelegramClient

app = Flask(__name__)

API_SECRET_KEY = os.getenv('API_SECRET_KEY', 'change-me-in-production')

# Глобальный клиент, блокировка и event loop
_client = None
_client_lock = Lock()
_client_started = False
_loop = None
_loop_thread = None


def require_auth(f):
    """Проверка API ключа"""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Missing or invalid Authorization header'}), 401
        token = auth_header.split(' ')[1]
        if token != API_SECRET_KEY:
            return jsonify({'error': 'Invalid API key'}), 403
        return f(*args, **kwargs)
    return decorated


def get_client():
    """Получить глобальный клиент (singleton)"""
    global _client, _client_started
    if _client is None:
        _client = TelegramClient()
        _client_started = False
    return _client


async def ensure_client_started():
    """Убедиться что клиент запущен"""
    global _client_started
    client = get_client()
    if not _client_started:
        await client.client.start()
        _client_started = True
    return client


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


@app.route('/health', methods=['GET'])
def health():
    """Проверка здоровья API"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat()
    })


@app.route('/api/chats', methods=['GET'])
@require_auth
def get_chats():
    """Получить список всех чатов"""

    async def fetch():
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

        return chats

    try:
        with _client_lock:
            chats = run_async(fetch())
            return jsonify({
                'success': True,
                'chats': chats
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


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

    # Документ
    elif hasattr(message.media, 'document'):
        media_info['media_type'] = 'document'
        doc = message.media.document
        if doc:
            # file_id для скачивания
            if hasattr(doc, 'file_id'):
                media_info['file_id'] = doc.file_id
            # file_ref для скачивания
            if hasattr(doc, 'file_ref'):
                media_info['file_ref'] = doc.file_ref
            # Имя файла
            if hasattr(doc, 'file_name') and doc.file_name:
                media_info['file_name'] = doc.file_name
            # MIME тип
            if hasattr(doc, 'mime_type') and doc.mime_type:
                media_info['mime_type'] = doc.mime_type
            # Размер файла
            if hasattr(doc, 'file_size') and doc.file_size:
                media_info['file_size'] = doc.file_size
            # Дата файла
            if hasattr(doc, 'date') and doc.date:
                media_info['file_date'] = doc.date.isoformat()

    # Аудио
    elif hasattr(message.media, 'audio'):
        media_info['media_type'] = 'audio'
        if message.media.audio:
            if hasattr(message.media.audio, 'duration'):
                media_info['duration'] = message.media.audio.duration
            if hasattr(message.media.audio, 'file_name'):
                media_info['file_name'] = message.media.audio.file_name

    # Голосовое сообщение
    elif hasattr(message.media, 'voice'):
        media_info['media_type'] = 'voice'
        if message.media.voice and hasattr(message.media.voice, 'duration'):
            media_info['duration'] = message.media.voice.duration

    # Стикер
    elif hasattr(message.media, 'sticker'):
        media_info['media_type'] = 'sticker'

    # Видео-кружочек
    elif hasattr(message.media, 'video_note'):
        media_info['media_type'] = 'video_note'

    return media_info


@app.route('/api/messages/<int:chat_id>', methods=['GET'])
@require_auth
def get_messages(chat_id):
    """Получить сообщения из чата"""
    limit = request.args.get('limit', 10, type=int)
    offset = request.args.get('offset', 0, type=int)
    date_from = request.args.get('from')
    date_to = request.args.get('to')

    async def fetch():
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

            msg_data = {
                'id': message.id,
                'date': message.date.isoformat(),
                'text': message.text,
                'caption': message.caption if hasattr(message, 'caption') else None
            }

            # Добавляем информацию о медиа
            media_info = extract_media_info(message)
            if media_info:
                msg_data['media'] = media_info

            messages.append(msg_data)
            shown += 1

            if shown >= limit:
                break

        return messages

    try:
        with _client_lock:
            messages = run_async(fetch())
            return jsonify({
                'success': True,
                'messages': messages
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/delete-by-pattern', methods=['POST'])
@require_auth
def delete_by_pattern(chat_id):
    """Удалить сообщения по паттерну"""
    data = request.get_json() or {}
    hours = data.get('hours', 24)
    patterns = data.get('patterns', [
        "Watchtower updates on",
        "Error response from daemon",
        "client version 1.25 is too old"
    ])
    dry_run = data.get('dry_run', False)

    async def do_delete():
        client = await ensure_client_started()

        chat = await client.get_chat(chat_id)
        threshold = datetime.now() - timedelta(hours=hours)

        deleted_count = 0
        checked_count = 0
        batch_ids = []

        async for message in client.get_chat_history(chat.id):
            checked_count += 1

            if message.date < threshold:
                break

            if not message.text:
                continue

            if all(pattern in message.text for pattern in patterns):
                batch_ids.append(message.id)

                if len(batch_ids) >= 50:
                    if not dry_run:
                        await client.delete_messages(chat.id, batch_ids)
                    deleted_count += len(batch_ids)
                    batch_ids = []

        if batch_ids:
            if not dry_run:
                await client.delete_messages(chat.id, batch_ids)
            deleted_count += len(batch_ids)

        return {
            'deleted': deleted_count,
            'checked': checked_count,
            'dry_run': dry_run
        }

    try:
        with _client_lock:
            result = run_async(do_delete())
            return jsonify({
                'success': True,
                'result': result
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/delete', methods=['POST'])
@require_auth
def delete_messages(chat_id):
    """Удалить сообщения по ID"""
    data = request.get_json()

    if not data or 'message_ids' not in data:
        return jsonify({
            'success': False,
            'error': 'message_ids is required in JSON body'
        }), 400

    message_ids = data['message_ids']

    async def do_delete():
        client = await ensure_client_started()
        chat = await client.get_chat(chat_id)
        await client.delete_messages(chat.id, message_ids)

        return {'deleted': len(message_ids) if isinstance(message_ids, list) else 1}

    try:
        with _client_lock:
            result = run_async(do_delete())
            return jsonify({
                'success': True,
                'result': result
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/old', methods=['GET'])
@require_auth
def get_old_messages(chat_id):
    """Получить N самых старых сообщений"""
    count = request.args.get('count', 5, type=int)

    async def fetch_old():
        client = await ensure_client_started()

        chat = await client.get_chat(chat_id)
        messages = []

        fetched = 0
        async for message in client.get_chat_history(chat.id, reverse=True):
            if fetched >= count:
                break

            msg_data = {
                'id': message.id,
                'date': message.date.isoformat(),
                'text': message.text,
                'caption': message.caption if hasattr(message, 'caption') else None
            }

            # Добавляем информацию о медиа
            media_info = extract_media_info(message)
            if media_info:
                msg_data['media'] = media_info

            messages.append(msg_data)
            fetched += 1

        return messages

    try:
        with _client_lock:
            messages = run_async(fetch_old())
            return jsonify({
                'success': True,
                'messages': messages
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/<int:message_id>/download', methods=['GET'])
@require_auth
def download_media(chat_id, message_id):
    """Скачать медиа файл из сообщения"""

    async def do_download():
        client = await ensure_client_started()

        # Получаем сообщение
        messages = await client.get_messages(chat_id, message_id)

        if not messages:
            return None, "Message not found"

        message = messages[0] if isinstance(messages, list) else messages

        if not message.media:
            return None, "No media in message"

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
            return None, "Failed to download file"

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

        return file_path, file_name

    try:
        with _client_lock:
            result = run_async(do_download())

            if result[0] is None:
                return jsonify({
                    'success': False,
                    'error': result[1]
                }), 404

            file_path, file_name = result

            # Отправляем файл
            return send_file(
                file_path,
                as_attachment=True,
                download_name=file_name
            )
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/send', methods=['POST'])
@require_auth
def send_message(chat_id):
    """Отправить текстовое сообщение"""
    data = request.get_json()

    if not data or 'text' not in data:
        return jsonify({
            'success': False,
            'error': 'text is required in JSON body'
        }), 400

    text = data['text']

    # HTML разметка с использованием entities
    # Создаём entities для HTML тегов
    disable_web_page_preview = data.get('disable_web_page_preview')
    disable_notification = data.get('disable_notification')
    reply_to_message_id = data.get('reply_to_message_id')

    async def do_send():
        client = await ensure_client_started()

        # Проверяем, нужен ли blockquote
        entities = None
        if '<blockquote' in text:
            # Извлекаем текст без HTML тегов для blockquote
            # TODO: Нужно парсить HTML и создавать MessageEntityBlockquote
            # Это требует Pyrogram-Mod или raw MTProto
            pass

        # Используем HTML для форматирования
        from pyrogram.enums import ParseMode
        message = await client.client.send_message(
            chat_id,
            text,
            parse_mode=ParseMode.HTML,
            entities=entities,
            disable_web_page_preview=disable_web_page_preview,
            disable_notification=disable_notification,
            reply_to_message_id=reply_to_message_id
        )

        return {
            'message_id': message.id,
            'date': message.date.isoformat(),
            'text': message.text
        }

    try:
        with _client_lock:
            result = run_async(do_send())
            return jsonify({
                'success': True,
                'result': result
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/send-document', methods=['POST'])
@require_auth
def send_document(chat_id):
    """Отправить документ"""
    # Проверяем файл
    if 'file' not in request.files:
        return jsonify({
            'success': False,
            'error': 'No file provided'
        }), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({
            'success': False,
            'error': 'No file selected'
        }), 400

    # Параметры из form data
    caption = request.form.get('caption')
    file_name = request.form.get('file_name', file.filename)
    disable_notification = request.form.get('disable_notification', type=bool)
    reply_to_message_id = request.form.get('reply_to_message_id', type=int)

    # Сохраняем файл временно
    upload_dir = '/tmp/uploads'
    os.makedirs(upload_dir, exist_ok=True)
    safe_filename = secure_filename(file.filename)
    temp_path = os.path.join(upload_dir, safe_filename)
    file.save(temp_path)

    async def do_send():
        client = await ensure_client_started()
        message = await client.client.send_document(
            chat_id,
            temp_path,
            caption=caption,
            file_name=file_name,
            disable_notification=disable_notification,
            reply_to_message_id=reply_to_message_id
        )

        # Удаляем временный файл
        try:
            os.remove(temp_path)
        except:
            pass

        return {
            'message_id': message.id,
            'date': message.date.isoformat(),
            'caption': message.caption
        }

    try:
        with _client_lock:
            result = run_async(do_send())
            return jsonify({
                'success': True,
                'result': result
            })
    except Exception as e:
        # Очистка при ошибке
        try:
            os.remove(temp_path)
        except:
            pass
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/send-photo', methods=['POST'])
@require_auth
def send_photo(chat_id):
    """Отправить фото"""
    # Проверяем файл
    if 'file' not in request.files:
        return jsonify({
            'success': False,
            'error': 'No file provided'
        }), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({
            'success': False,
            'error': 'No file selected'
        }), 400

    # Параметры из form data
    caption = request.form.get('caption')
    disable_notification = request.form.get('disable_notification', type=bool)
    reply_to_message_id = request.form.get('reply_to_message_id', type=int)

    # Сохраняем файл временно
    upload_dir = '/tmp/uploads'
    os.makedirs(upload_dir, exist_ok=True)
    safe_filename = secure_filename(file.filename)
    temp_path = os.path.join(upload_dir, safe_filename)
    file.save(temp_path)

    async def do_send():
        client = await ensure_client_started()
        message = await client.client.send_photo(
            chat_id,
            temp_path,
            caption=caption,
            disable_notification=disable_notification,
            reply_to_message_id=reply_to_message_id
        )

        # Удаляем временный файл
        try:
            os.remove(temp_path)
        except:
            pass

        return {
            'message_id': message.id,
            'date': message.date.isoformat(),
            'caption': message.caption
        }

    try:
        with _client_lock:
            result = run_async(do_send())
            return jsonify({
                'success': True,
                'result': result
            })
    except Exception as e:
        # Очистка при ошибке
        try:
            os.remove(temp_path)
        except:
            pass
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/messages/<int:chat_id>/send-video', methods=['POST'])
@require_auth
def send_video(chat_id):
    """Отправить видео"""
    # Проверяем файл
    if 'file' not in request.files:
        return jsonify({
            'success': False,
            'error': 'No file provided'
        }), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({
            'success': False,
            'error': 'No file selected'
        }), 400

    # Параметры из form data
    caption = request.form.get('caption')
    duration = request.form.get('duration', type=int)
    width = request.form.get('width', type=int)
    height = request.form.get('height', type=int)
    disable_notification = request.form.get('disable_notification', type=bool)
    reply_to_message_id = request.form.get('reply_to_message_id', type=int)

    # Сохраняем файл временно
    upload_dir = '/tmp/uploads'
    os.makedirs(upload_dir, exist_ok=True)
    safe_filename = secure_filename(file.filename)
    temp_path = os.path.join(upload_dir, safe_filename)
    file.save(temp_path)

    async def do_send():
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

        # Удаляем временный файл
        try:
            os.remove(temp_path)
        except:
            pass

        return {
            'message_id': message.id,
            'date': message.date.isoformat(),
            'caption': message.caption
        }

    try:
        with _client_lock:
            result = run_async(do_send())
            return jsonify({
                'success': True,
                'result': result
            })
    except Exception as e:
        # Очистка при ошибке
        try:
            os.remove(temp_path)
        except:
            pass
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=False)
