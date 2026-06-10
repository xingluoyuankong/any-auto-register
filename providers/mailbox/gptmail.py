"""GPTMail (mail.chatgpt.org.uk) — register into unified registry."""
from core.base_mailbox import GptMailMailbox  # noqa: F401
from providers.registry import register_provider

register_provider("mailbox", "gptmail_api")(GptMailMailbox)
