"""Mail.tm — register into unified registry."""
from core.base_mailbox import MailTmMailbox
from providers.registry import register_provider

register_provider("mailbox", "mailtm_api")(MailTmMailbox)
