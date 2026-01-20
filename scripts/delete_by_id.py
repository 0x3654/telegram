#!/usr/bin/env python3
"""
Удаление сообщений по ID
"""

import os
import sys
from dotenv import load_dotenv
from telegram_client import TelegramClient

load_dotenv()

client = TelegramClient()

async def delete_by_id(chat_id, message_ids):
    """Удалить сообщения по их ID"""

    async with client:
        try:
            chat = await client.get_chat(chat_id)
            print(f"🔍 Чат: {chat.title or chat.first_name}")
            print(f"📊 ID: {chat.id}\n")

            # Удаляем сообщения
            await client.delete_messages(chat.id, message_ids)

            print(f"✅ Удалено сообщений: {len(message_ids)}")
            print(f"📋 ID: {message_ids}")

        except Exception as e:
            print(f"❌ Ошибка: {e}")
            sys.exit(1)

if __name__ == "__main__":
    import asyncio

    if len(sys.argv) < 3:
        print("Использование: python delete_by_id.py <CHAT_ID> <MSG_ID1> <MSG_ID2> ...")
        print("Пример: python delete_by_id.py 8153513988 12345 12346 12347")
        sys.exit(1)

    chat_id = sys.argv[1]
    # Преобразуем все ID в целые числа
    message_ids = [int(msg_id) for msg_id in sys.argv[2:]]

    asyncio.run(delete_by_id(chat_id, message_ids))
