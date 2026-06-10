"""Mailbox provider plugins.

新添加的免费邮箱服务提供商:
- OneSecMailMailbox: 1SecMail 免费临时邮箱
- TempMailSoMailbox: TempMail.so 免费临时邮箱
- FakeMailNetMailbox: FakeMail.net 免费临时邮箱
- NadaEmailMailbox: Nada.email/Getnada 免费临时邮箱
- LinshiGmailMailbox: 中国临时邮箱服务 (linshigmail)
- TempMailOrgMailbox: Temp-Mail.org 免费临时邮箱
- GuerrillaMailMailbox: Guerrilla Mail 免费临时邮箱
- TenMinuteMailFreeProvider: 10 Minute Mail Free 免费临时邮箱
- TempMailApiFreeProvider: TempMail API Free 免费临时邮箱
- AitreMailbox: Aitre 临时邮箱
- DropMailMeMailbox: DropMail.me 免费临时邮箱
- TempMailApiProvider: Temp Mail API 免费临时邮箱
- MaildropCcProvider: MailDrop.cc 免费临时邮箱
- GuerrillaMailFreeProvider: Guerrilla Mail Free 免费临时邮箱
- XiaoPingGuoMailbox: 小苹果邮件服务 (apple.882263.xyz) Outlook 别名邮箱
"""

# Import all mailbox providers to ensure they're registered
from providers.mailbox.ten_minute_mail_free import TenMinuteMailFreeProvider  # noqa: F401
from providers.mailbox.tempmail_api_free import TempMailApiFreeProvider  # noqa: F401
from providers.mailbox.aitre import AitreMailbox  # noqa: F401
from providers.mailbox.dropmail_me import DropMailMeMailbox  # noqa: F401
from providers.mailbox.temp_mail_api import TempMailApiProvider  # noqa: F401
from providers.mailbox.maildrop_cc import MaildropCcProvider  # noqa: F401
from providers.mailbox.guerrilla_mail_free import GuerrillaMailFreeProvider  # noqa: F401
from providers.mailbox.xiaopingguo import XiaoPingGuoMailbox  # noqa: F401
