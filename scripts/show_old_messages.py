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

async def show_old_messages(chat_id, limit=5):
    """Показать N самых старых сообщений"""

    async with client:
        try:
            chat = await client.get_chat(chat_id)
            print(f"🔍 Чат: {chat.title or chat.first_name}")
            print(f"📊 ID: {chat.id}\n")
            print("="*60)
            print(f"📋 {limit} самых старых сообщений:")
            print("="*60)

            count = 0
            # Получаем историю в обратном порядке (от старых к новым)
            async for message in client.get_chat_history(chat.id, reverse=True):
                if count >= limit:
                    break

                count += 1

                # Заголовок сообщения
                date_str = message.date.strftime('%Y-%m-%d %H:%M:%S')
                print(f"\n[{count}] ID: {message.id} | {date_str}")

                # Текст сообщения
                if message.text:
                    text = message.text
                    if len(text) > 200:
                        text = text[:200] + "..."
                    print(f"📝 {text}")
                elif message.caption:
                    caption = message.caption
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
