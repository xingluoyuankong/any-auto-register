"""Mail.gw — register into unified registry."""
from core.base_mailbox import MailTmMailbox
from providers.registry import register_provider


class MailGwMailbox(MailTmMailbox):
    """mail.gw uses an API shape highly compatible with mail.tm."""
    DEFAULT_API_BASE = "https://api.mail.gw"


register_provider("mailbox", "mail_gw_api")(MailGwMailbox)
