#!/usr/bin/env python3
"""
Список всех чатов для поиска ID
"""

from telegram_client import TelegramClient

client = TelegramClient()

async def list_all_chats(client):
    """Возвращает список всех чатов"""
    chats = []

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

        chat_data = {
            'id': chat.id,
            'name': name,
            'type': chat_type,
            'username': chat.username if hasattr(chat, 'username') and chat.username else None
        }

        # Участники
        if hasattr(chat, 'members_count') and chat.members_count:
            chat_data['members_count'] = chat.members_count

        chats.append(chat_data)

    return chats


async def main():
    """CLI версия для вывода в консоль"""
    async with client:
        me = await client.get_me()
        print(f"✅ Подключились как: {me.first_name}\n")
        print("="*60)
        print("📋 Список чатов:")
        print("="*60)

        chats = await list_all_chats(client)

        for chat in chats:
            icon = '👤' if chat['type'] == 'PRIVATE' else '👥' if chat['type'] == 'GROUP' else '📢'
            members = f" ({chat['members_count']} members)" if 'members_count' in chat else ""

            print(f"\n{icon} {chat['name']}{members}")
            print(f"   ID: {chat['id']}")
            if chat['username']:
                print(f"   Username: @{chat['username']}")
            print(f"   Type: {chat['type']}")

        print("\n" + "="*60)
        print("💡 Используйте ID для работы с другими скриптами")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
