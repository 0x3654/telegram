FROM python:3.11-slim

# Docker MCP Toolkit Labels
LABEL org.opencontainers.image.title="Telegram MCP Server"
LABEL org.opencontainers.image.description="Model Context Protocol server for Telegram integration - manage chats, messages, and automate Telegram"
LABEL org.opencontainers.image.version="1.0.0"
LABEL org.opencontainers.image.authors="Your Name <your@email.com>"
LABEL org.opencontainers.image.license="Apache-2.0"
LABEL org.opencontainers.image.source="https://github.com/yourusername/telegram"
LABEL org.opencontainers.image.documentation="https://github.com/yourusername/telegram#readme"

# MCP-specific labels for Docker MCP Toolkit
LABEL mcp.server.name="telegram-mcp"
LABEL mcp.server.version="1.0.0"
LABEL mcp.server.description="Full-featured Telegram MCP server"
LABEL mcp.server.categories="messaging,social,productivity"
LABEL mcp.server.transport="stdio"
LABEL mcp.server.command="python telegram_mcp_server.py"

WORKDIR /app

# Установка зависимостей для компиляции tgcrypto
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Копирование зависимостей
COPY mcp/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копирование кода
COPY scripts ./scripts/
COPY mcp/telegram_mcp_server.py .

# Копирование сессии Telegram
COPY sessions/cleanup.session /app/sessions/cleanup.session

CMD ["python", "telegram_mcp_server.py"]
