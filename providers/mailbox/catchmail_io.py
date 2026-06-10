"""Catchmail.io — register into unified registry."""
from core.base_mailbox import CatchmailIoMailbox
from providers.registry import register_provider

register_provider("mailbox", "catchmail_io_api")(CatchmailIoMailbox)