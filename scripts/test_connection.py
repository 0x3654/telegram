#!/usr/bin/env python3
"""
Проверяет подключение к Telegram и наличие TgCrypto
"""

import sys
from telegram_client import TelegramClient

client = TelegramClient()

async def test():
    """Тест подключения"""

    print("="*60)
    print("🔧 Тест подключения Telegram")
    print("="*60)

    # Проверка TgCrypto
    print("\n📦 Проверка TgCrypto...")
    try:
        import tgcrypto
        print("✅ TgCrypto установлен")
        print(f"   Версия: {tgcrypto.__version__ if hasattr(tgcrypto, '__version__') else 'unknown'}")
    except ImportError:
        print("⚠️  TgCrypto НЕ установлен")
        print("   Рекомендация: pip install tgcrypto")
        print("   (скорость шифрования будет ниже)")

    # Подключение
    print("\n🔌 Подключение к Telegram...")
    try:
        async with client:
            me = await client.get_me()
            print(f"✅ Подключение успешно!")
            print(f"   Аккаунт: {me.first_name} (@{me.username})")
            if hasattr(me, 'phone'):
                print(f"   Телефон: {me.phone}")

            # Проверка сессии
            print("\n💾 Информация о сессии:")
            print(f"   Session ID: {me.id}")
            print(f"  .is_bot: {me.is_bot}")
            print(f"   .is_premium: {me.is_premium if hasattr(me, 'is_premium') else 'N/A'}")

    except Exception as e:
        print(f"❌ Ошибка подключения: {e}")
        sys.exit(1)

    print("\n" + "="*60)
    print("✅ Все проверки пройдены!")
    print("="*60)

if __name__ == "__main__":
    import asyncio
    asyncio.run(test())
