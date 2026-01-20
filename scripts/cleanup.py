#!/usr/bin/env python3
"""
Очистка сообщений по паттерну

Удаляет сообщения содержащие все указанные паттерны
"""

import os
import sys
from datetime import datetime, timedelta
from dotenv import load_dotenv
from telegram_client import TelegramClient

load_dotenv()

client = TelegramClient()

async def find_and_delete(chat_id, hours_back=24, patterns=None, dry_run=False):
    """
    Найти и удалить сообщения по паттерну

    Параметры:
    - chat_id: ID чата
    - hours_back: за сколько часов искать (по умолчанию 24)
    - patterns: список паттернов для поиска (по умолчанию Watchtower ошибки)
    - dry_run: только показать, не удалять (по умолчанию False)
    """

    if patterns is None:
        patterns = [
            "Watchtower updates on",
            "Error response from daemon",
            "client version 1.25 is too old"
        ]

    async with client:
        me = await client.get_me()
        print(f"✅ Подключились как: {me.first_name} (@{me.username})")
        if hasattr(me, 'phone'):
            print(f"📱 Телефон: {me.phone}\n")

        # Получаем информацию о чате
        try:
            chat = await client.get_chat(chat_id)
            print(f"🔍 Чат: {chat.title or chat.first_name}")
            print(f"📊 ID: {chat.id}\n")
        except Exception as e:
            print(f"❌ Не удалось найти чат {chat_id}: {e}")
            print("💡 Запустите list_chats.py чтобы найти правильный ID")
            sys.exit(1)

        # Пороговое время
        threshold = datetime.now() - timedelta(hours=hours_back)
        print(f"⏰ Ищем сообщения за последние {hours_back} часов")
        print(f"📅 С {threshold.strftime('%Y-%m-%d %H:%M:%S')}\n")

        print(f"🔍 Паттерны для поиска:")
        for i, pattern in enumerate(patterns, 1):
            print(f"   {i}. {pattern}")
        print()

        if dry_run:
            print("⚠️  РЕЖИМ ПРЕДПРОСМОТРА (не удаляем)\n")

        deleted_count = 0
        checked_count = 0
        batch_ids = []

        print("🔎 Поиск сообщений...\n")

        try:
            async for message in client.get_chat_history(chat.id):
                checked_count += 1

                # Пропускаем сообщения старше порога
                if message.date < threshold:
                    print(f"⏹️  Достигнуто сообщение старше {hours_back}ч, остановка")
                    break

                # Проверяем только текстовые сообщения
                if not message.text:
                    continue

                # Проверяем наличие всех паттернов
                text = message.text
                if all(pattern in text for pattern in patterns):
                    batch_ids.append(message.id)
                    print(f"✅ Найдено: [{message.id}] {text[:50]}...")

                    # Удаляем пачками по 50 (если не dry_run)
                    if len(batch_ids) >= 50:
                        if not dry_run:
                            await client.delete_messages(chat.id, batch_ids)
                        deleted_count += len(batch_ids)
                        action = "🗑️  Удалено" if not dry_run else "👁️  Нашли"
                        print(f"{action} пачку: {len(batch_ids)} сообщений (всего: {deleted_count})")
                        batch_ids = []

            # Удаляем оставшиеся
            if batch_ids:
                if not dry_run:
                    await client.delete_messages(chat.id, batch_ids)
                deleted_count += len(batch_ids)
                action = "🗑️  Удалено" if not dry_run else "👁️  Нашли"
                print(f"{action} финальную пачку: {len(batch_ids)} сообщений")

        except Exception as e:
            print(f"❌ Ошибка при обработке: {e}")

        print(f"\n{'='*60}")
        if dry_run:
            print(f"👁️  Dry run завершен!")
        else:
            print(f"✅ Готово!")
        print(f"📊 Проверено сообщений: {checked_count}")
        print(f"🗑️  Удалено сообщений: {deleted_count}")
        print(f"{'='*60}")

if __name__ == "__main__":
    import asyncio

    if len(sys.argv) < 2:
        print("Использование: python cleanup.py <CHAT_ID> [OPTIONS]")
        print("\nПараметры:")
        print("  CHAT_ID              - ID чата (обязательно)")
        print("  --hours N            - за сколько часов искать (по умолчанию 24)")
        print("  --patterns txt1,txt2 - паттерны для поиска (через запятую)")
        print("  --dry-run            - только показать, не удалять")
        print("\nПримеры:")
        print("  # Удалить Watchtower ошибки за последние 24 часа")
        print("  python cleanup.py 8153513988")
        print("")
        print("  # За последние 7 дней")
        print("  python cleanup.py 8153513988 --hours 168")
        print("")
        print("  # Свои паттерны")
        print("  python cleanup.py 8153988 --patterns 'error,fatal,exception'")
        print("")
        print("  # Предпросмотр (не удалять)")
        print("  python cleanup.py 8153988 --dry-run")
        sys.exit(1)

    chat_id = sys.argv[1]

    # Парсим аргументы
    hours_back = 24
    patterns = None
    dry_run = False

    i = 2
    while i < len(sys.argv):
        if sys.argv[i] == '--hours' and i + 1 < len(sys.argv):
            hours_back = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == '--patterns' and i + 1 < len(sys.argv):
            patterns = sys.argv[i + 1].split(',')
            i += 2
        elif sys.argv[i] == '--dry-run':
            dry_run = True
            i += 1
        else:
            print(f"❌ Неизвестный параметр: {sys.argv[i]}")
            sys.exit(1)

    asyncio.run(find_and_delete(chat_id, hours_back, patterns, dry_run))
