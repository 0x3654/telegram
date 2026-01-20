#!/usr/bin/env python3
"""
Чтение сообщений из чата для получения ID
"""

import os
import sys
from datetime import datetime
from dotenv import load_dotenv
from telegram_client import TelegramClient

load_dotenv()

client = TelegramClient()

async def read_messages(chat_id, limit=10, offset=0, date_from=None, date_to=None):
    """
    Прочитать сообщения из чата

    Параметры:
    - chat_id: ID чата
    - limit: сколько сообщений прочитать (по умолчанию 10)
    - offset: пропустить N сообщений от начала (по умолчанию 0)
    - date_from: фильтр от даты (формат: YYYY-MM-DD)
    - date_to: фильтр до даты (формат: YYYY-MM-DD)
    """

    async with client:
        try:
            chat = await client.get_chat(chat_id)
            print(f"🔍 Чат: {chat.title or chat.first_name}")
            print(f"📊 ID: {chat.id}\n")
            print("="*60)

            # Формируем заголовок
            title_parts = []
            if offset > 0:
                title_parts.append(f"сдвиг {offset}")
            if date_from:
                title_parts.append(f"от {date_from}")
            if date_to:
                title_parts.append(f"до {date_to}")

            if title_parts:
                print(f"📋 Параметры: {', '.join(title_parts)}")
            print(f"📋 Сообщений: {limit}")
            print("="*60)

            # Преобразуем даты если указаны
            from_date = datetime.strptime(date_from, '%Y-%m-%d') if date_from else None
            to_date = datetime.strptime(date_to, '%Y-%m-%d') if date_to else None

            count = 0
            skipped = 0
            shown = 0

            async for message in client.get_chat_history(chat.id):
                # Пропускаем сообщения (offset)
                if skipped < offset:
                    skipped += 1
                    continue

                # Фильтр по дате
                if from_date and message.date < from_date:
                    break  # Слишком старые, прекращаем
                if to_date and message.date > to_date:
                    continue  # Слишком новые, пропускаем

                count += 1

                # Заголовок сообщения
                date_str = message.date.strftime('%Y-%m-%d %H:%M:%S')
                print(f"\n[{shown + 1}] ID: {message.id} | {date_str}")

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

                shown += 1

                # Ограничиваем количество
                if shown >= limit:
                    break

            print("\n" + "="*60)
            print(f"💡 Используйте ID для удаления через delete_by_id.py")

        except Exception as e:
            print(f"❌ Ошибка: {e}")
            sys.exit(1)

if __name__ == "__main__":
    import asyncio

    if len(sys.argv) < 2:
        print("Использование: python read_messages.py <CHAT_ID> [OPTIONS]")
        print("\nПараметры:")
        print("  CHAT_ID          - ID чата (обязательно)")
        print("  --limit N        - количество сообщений (по умолчанию 10)")
        print("  --offset N       - пропустить N сообщений от начала")
        print("  --from YYYY-MM-DD - фильтр от даты")
        print("  --to YYYY-MM-DD   - фильтр до даты")
        print("\nПримеры:")
        print("  python read_messages.py 8153513988")
        print("  python read_messages.py 8153513988 --limit 20")
        print("  python read_messages.py 8153513988 --offset 50 --limit 10")
        print("  python read_messages.py 8153513988 --from 2024-03-01 --to 2024-03-31")
        print("  python read_messages.py 8153513988 --from 2024-03-01 --limit 50")
        sys.exit(1)

    chat_id = sys.argv[1]

    # Парсим аргументы
    limit = 10
    offset = 0
    date_from = None
    date_to = None

    i = 2
    while i < len(sys.argv):
        if sys.argv[i] == '--limit' and i + 1 < len(sys.argv):
            limit = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == '--offset' and i + 1 < len(sys.argv):
            offset = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == '--from' and i + 1 < len(sys.argv):
            date_from = sys.argv[i + 1]
            i += 2
        elif sys.argv[i] == '--to' and i + 1 < len(sys.argv):
            date_to = sys.argv[i + 1]
            i += 2
        else:
            print(f"❌ Неизвестный параметр: {sys.argv[i]}")
            sys.exit(1)

    asyncio.run(read_messages(chat_id, limit, offset, date_from, date_to))
