#!/usr/bin/env python3
"""
Базовый класс для Telegram операций
"""

import os
import asyncio
from dotenv import load_dotenv
from pyrogram import Client
from pyrogram.enums import ParseMode

load_dotenv()

class TelegramClient:
    """Базовый класс для работы с Telegram"""

    def __init__(self, session_name="cleanup"):
        API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
        API_HASH = os.getenv("TELEGRAM_API_HASH", "")

        if API_ID == 0 or not API_HASH:
            print("❌ ОШИБКА: Не указаны TELEGRAM_API_ID или TELEGRAM_API_HASH")
            exit(1)

        # Путь к сессии - абсолютный в Docker или относительный локально
        session_path = f"/app/sessions/{session_name}"
        if not os.path.exists("/app"):
            # Локальный запуск
            session_path = f"../sessions/{session_name}"

        self.client = Client(session_path, API_ID, API_HASH)
        self.api_id = API_ID
        self.api_hash = API_HASH

    async def __aenter__(self):
        await self.client.start()
        # Устанавливаем глобальный parse mode для HTML и Markdown
        self.client.set_parse_mode(ParseMode.DEFAULT)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

    async def get_me(self):
        """Получить информацию о текущем аккаунте"""
        return await self.client.get_me()

    async def get_chat(self, chat_id):
        """Получить информацию о чате"""
        return await self.client.get_chat(chat_id)

    async def get_dialogs(self):
        """Получить список всех диалогов"""
        async for dialog in self.client.get_dialogs():
            yield dialog

    async def get_chat_history(self, chat_id, limit=None, offset_id=0, reverse=False):
        """Получить историю сообщений чата"""
        async for message in self.client.get_chat_history(chat_id, limit, offset_id, reverse):
            yield message

    async def delete_messages(self, chat_id, message_ids, revoke=None):
        """Удалить сообщения по ID

        Args:
            chat_id: ID чата
            message_ids: ID или список ID сообщений
            revoke: Если True - удалить для всех, если False/None - только у себя
        """
        if revoke is None:
            return await self.client.delete_messages(chat_id, message_ids)
        return await self.client.delete_messages(chat_id, message_ids, revoke=revoke)

    async def get_messages(self, chat_id, message_ids):
        """Получить сообщения по ID"""
        return await self.client.get_messages(chat_id, message_ids)

    def run(self, coroutine):
        """Запустить асинхронную функцию"""
        asyncio.run(coroutine)
