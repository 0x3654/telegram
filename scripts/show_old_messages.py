#!/usr/bin/env python3
"""
Показать N самых старых сообщений в чате
"""

import os
import sys
from dotenv import load_dotenv
from telegram_client import TelegramClient

load_dotenv()

client = TelegramClient()

async def get_old_messages(chat_id, limit=5):
    """Возвращает N самых старых сообщений"""
    async with client:
        chat = await client.get_chat(chat_id)
        messages = []

        count = 0
        async for message in client.get_chat_history(chat.id, reverse=True):
            if count >= limit:
                break

            count += 1

            msg_data = {
                'id': message.id,
                'date': message.date.isoformat(),
                'text': message.text if message.text else None,
                'caption': message.caption if hasattr(message, 'caption') and message.caption else None
            }

            messages.append(msg_data)

        return messages


async def show_old_messages(chat_id, limit=5):
    """CLI версия: показать N самых старых сообщений"""

    async with client:
        try:
            chat = await client.get_chat(chat_id)
            print(f"🔍 Чат: {chat.title or chat.first_name}")
            print(f"📊 ID: {chat.id}\n")
            print("="*60)
            print(f"📋 {limit} самых старых сообщений:")
            print("="*60)

            messages = await get_old_messages(chat_id, limit)

            for i, msg in enumerate(messages, 1):
                date_str = msg['date']
                print(f"\n[{i}] ID: {msg['id']} | {date_str}")

                if msg['text']:
                    text = msg['text']
                    if len(text) > 200:
                        text = text[:200] + "..."
                    print(f"📝 {text}")
                elif msg['caption']:
                    caption = msg['caption']
                    if len(caption) > 200:
                        caption = caption[:200] + "..."
                    print(f"🖼️ [Media] {caption}")
                else:
                    print("📎 [Media without caption]")

            print("\n" + "="*60)

        except Exception as e:
            print(f"❌ Ошибка: {e}")
            sys.exit(1)

if __name__ == "__main__":
    import asyncio

    if len(sys.argv) < 2:
        print("Использование: python show_old_messages.py <CHAT_ID> [LIMIT]")
        print("Пример: python show_old_messages.py 8153513988 5")
        sys.exit(1)

    chat_id = sys.argv[1]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    asyncio.run(show_old_messages(chat_id, limit))
