#!/usr/bin/env python3
"""
Список всех чатов для поиска ID
"""

from telegram_client import TelegramClient

client = TelegramClient()

async def main():
    async with client:
        me = await client.get_me()
        print(f"✅ Подключились как: {me.first_name}\n")
        print("="*60)
        print("📋 Список чатов:")
        print("="*60)

        async for dialog in client.get_dialogs():
            chat = dialog.chat

            # Название
            if chat.title:
                name = chat.title
            elif chat.first_name:
                name = f"{chat.first_name} {chat.last_name or ''}".strip()
            else:
                name = "Unknown"

            # Тип чата
            chat_type = str(chat.type).split('.')[-1]

            # Участники
            members = ""
            if hasattr(chat, 'members_count') and chat.members_count:
                members = f" ({chat.members_count} members)"

            # Вывод
            print(f"\n{'👤' if chat_type == 'PRIVATE' else '👥' if chat_type == 'GROUP' else '📢'} {name}{members}")
            print(f"   ID: {chat.id}")
            if chat.username:
                print(f"   Username: @{chat.username}")
            print(f"   Type: {chat_type}")

        print("\n" + "="*60)
        print("💡 Скопируйте ID или @username в TARGET_CHAT в .env файле")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
