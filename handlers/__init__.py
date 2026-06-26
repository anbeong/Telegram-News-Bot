"""Handlers module — Telegram command and message handlers."""

from handlers.commands import register_command_handlers
from handlers.queries import register_query_handlers

__all__ = ["register_command_handlers", "register_query_handlers"]
