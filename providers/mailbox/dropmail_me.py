"""DropMail.me — register into unified registry."""
from core.base_mailbox import DropMailMeMailbox
from providers.registry import register_provider

register_provider("mailbox", "dropmail_me_api")(DropMailMeMailbox)
