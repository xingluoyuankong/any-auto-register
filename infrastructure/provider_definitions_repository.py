from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlmodel import Session, select

from core.db import ProviderDefinitionModel, ProviderSettingModel, engine

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


_BUILTIN_DEFINITIONS: list[dict] = [
    # ── mailbox ──────────────────────────────────────────────────────
    {
        "provider_type": "mailbox",
        "provider_key": "cfworker_admin_api",
        "label": "CF Worker（自建域名）",
        "description": "基于 Cloudflare Worker 的自定义域名邮箱，需自行部署 Worker 后端",
        "driver_type": "cfworker_admin_api",
        "default_auth_mode": "token",
        "enabled": True,
        "category": "selfhost",
        "auth_modes": [{"value": "token", "label": "Token 认证"}],
        "fields": [
            {"key": "cfworker_api_url", "label": "API 地址", "placeholder": "https://your-worker.example.com", "category": "connection"},
            {"key": "cfworker_admin_token", "label": "Admin Token", "secret": True, "category": "auth"},
            {"key": "cfworker_domain", "label": "邮箱域名", "placeholder": "example.com", "category": "connection"},
            {"key": "cfworker_fingerprint", "label": "指纹标识（可选）", "placeholder": "", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "moemail_api",
        "label": "MoeMail（sall.cc）",
        "description": "自部署临时邮箱，支持自动注册账号或手动登录已有账号",
        "driver_type": "moemail_api",
        "default_auth_mode": "password",
        "enabled": True,
        "category": "selfhost",
        "auth_modes": [
            {"value": "password", "label": "账号密码"},
            {"value": "token", "label": "Session Token"},
        ],
        "fields": [
            {"key": "moemail_api_url", "label": "API 地址", "placeholder": "https://moemail.example.com", "category": "connection"},
            {"key": "moemail_username", "label": "用户名（可选）", "category": "auth"},
            {"key": "moemail_password", "label": "密码（可选）", "secret": True, "category": "auth"},
            {"key": "moemail_session_token", "label": "Session Token（可选）", "secret": True, "category": "auth"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "tempmail_lol_api",
        "label": "TempMail.lol",
        "description": "免费临时邮箱，开箱即用，无需任何配置",
        "driver_type": "tempmail_lol_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "tempmail_web_api",
        "label": "Temp-Mail.org",
        "description": "免费临时邮箱，需要浏览器环境（Camoufox）",
        "driver_type": "tempmail_web_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "tempmail_web_base_url", "label": "API 地址（可选）", "placeholder": "https://web2.temp-mail.org", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "duckmail_api",
        "label": "DuckMail（自动生成）",
        "description": "自部署邮箱服务，通过 API 自动生成临时邮箱",
        "driver_type": "duckmail_api",
        "default_auth_mode": "bearer",
        "enabled": True,
        "category": "selfhost",
        "auth_modes": [{"value": "bearer", "label": "Bearer Token"}],
        "fields": [
            {"key": "duckmail_api_url", "label": "API 地址", "placeholder": "https://duckmail.example.com", "category": "connection"},
            {"key": "duckmail_provider_url", "label": "Provider URL（可选）", "placeholder": "", "category": "connection"},
            {"key": "duckmail_bearer", "label": "Bearer Token", "secret": True, "category": "auth"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "freemail_api",
        "label": "FreeMail（自动生成）",
        "description": "自部署邮箱服务，支持账号密码或 Admin Token 认证",
        "driver_type": "freemail_api",
        "default_auth_mode": "password",
        "enabled": True,
        "category": "selfhost",
        "auth_modes": [{"value": "password", "label": "账号密码"}, {"value": "token", "label": "Admin Token"}],
        "fields": [
            {"key": "freemail_api_url", "label": "API 地址", "placeholder": "https://freemail.example.com", "category": "connection"},
            {"key": "freemail_admin_token", "label": "Admin Token", "secret": True, "category": "auth"},
            {"key": "freemail_username", "label": "用户名", "category": "auth"},
            {"key": "freemail_password", "label": "密码", "secret": True, "category": "auth"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "testmail_api",
        "label": "Testmail（namespace 邮箱）",
        "description": "Testmail.app 第三方服务，通过 API Key 和 Namespace 自动拼接邮箱",
        "driver_type": "testmail_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "testmail_api_url", "label": "API 地址（可选）", "placeholder": "https://api.testmail.app", "category": "connection"},
            {"key": "testmail_api_key", "label": "API Key", "secret": True, "category": "auth"},
            {"key": "testmail_namespace", "label": "Namespace", "category": "identity"},
            {"key": "testmail_tag_prefix", "label": "Tag 前缀（可选）", "placeholder": "", "category": "identity"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "laoudo_api",
        "label": "Laoudo（固定邮箱）",
        "description": "laoudo.com 固定域名邮箱，使用已有邮箱地址接收验证码",
        "driver_type": "laoudo_api",
        "default_auth_mode": "token",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "token", "label": "JWT Token"}],
        "fields": [
            {"key": "laoudo_auth", "label": "Auth Token", "secret": True, "category": "auth"},
            {"key": "laoudo_email", "label": "邮箱地址", "placeholder": "your@email.com", "category": "identity"},
            {"key": "laoudo_account_id", "label": "Account ID", "category": "identity"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "aitre_api",
        "label": "Aitre 临时邮箱",
        "description": "mail.aitre.cc 免费临时邮箱，需指定一个固定邮箱地址",
        "driver_type": "aitre_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "aitre_email", "label": "邮箱地址", "placeholder": "your@email.com", "category": "identity"},
            {"key": "aitre_api_url", "label": "API 地址（可选）", "placeholder": "https://mail.aitre.cc/api/tempmail", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "gptmail_api",
        "label": "GPTMail（免费用）",
        "description": "mail.chatgpt.org.uk 免费临时邮箱，开箱即用，无需任何配置",
        "driver_type": "gptmail_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "gptmail_api_base", "label": "API 地址（可选）", "placeholder": "https://mail.chatgpt.org.uk", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "guerrillamail_api",
        "label": "Guerrilla Mail（免费用）",
        "description": "guerrillamail.com 完全免费临时邮箱，cookie 会话，无需任何配置",
        "driver_type": "guerrillamail_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "guerrillamail_api_url", "label": "API 地址（可选）", "placeholder": "https://api.guerrillamail.com/ajax.php", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "mailtm_api",
        "label": "Mail.tm（免费用）",
        "description": "mail.tm 完全免费临时邮箱 API，自动创建账户并获取 token，无需任何配置",
        "driver_type": "mailtm_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "mailtm_api_url", "label": "API 地址（可选）", "placeholder": "https://api.mail.tm", "category": "connection"},
            {"key": "mailtm_password", "label": "自定义密码（可选）", "placeholder": "默认随机生成", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "dropmail_me_api",
        "label": "DropMail.me（免费用）",
        "description": "dropmail.me 完全免费 GraphQL API，需要从 dropmail.me/api/ 获取免费 token（af_ 开头）",
        "driver_type": "dropmail_me_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "dropmail_api_token", "label": "DropMail.me Token", "secret": True, "category": "auth", "hint": "从 https://dropmail.me/api/ 免费获取（af_ 开头）"},
            {"key": "dropmail_api_url", "label": "API 地址（可选）", "placeholder": "https://dropmail.me/api/graphql", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "catchmail_io_api",
        "label": "Catchmail.io（免费用）",
        "description": "catchmail.io 完全免费临时邮箱 API，公开端点无需认证，7天自动删除",
        "driver_type": "catchmail_io_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "catchmail_api_url", "label": "API 地址（可选）", "placeholder": "https://api.catchmail.io/api/v1", "category": "connection"},
            {"key": "catchmail_domain", "label": "邮箱域名（可选）", "placeholder": "catchmail.io", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "ddg_email",
        "label": "DuckDuckGo Email",
        "description": "DuckDuckGo Email Protection，生成 @duck.com 别名，通过 IMAP 从转发邮箱读取验证码",
        "driver_type": "ddg_email",
        "default_auth_mode": "bearer",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "bearer", "label": "Bearer Token"}],
        "fields": [
            {"key": "ddg_bearer", "label": "DDG Bearer Token", "secret": True, "category": "auth"},
            {"key": "ddg_imap_host", "label": "IMAP 服务器（可选）", "placeholder": "自动推断", "category": "connection"},
            {"key": "ddg_imap_user", "label": "IMAP 用户名（转发邮箱）", "placeholder": "your@gmail.com", "category": "auth"},
            {"key": "ddg_imap_pass", "label": "IMAP 密码", "secret": True, "category": "auth"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "local_ms_pool",
        "label": "本地微软邮箱池",
        "description": "导入心蓝邮箱助手通用格式账号池，优先使用 Client Id + 刷新令牌通过 Microsoft Graph 收验证码",
        "driver_type": "local_ms_pool",
        "default_auth_mode": "pool",
        "enabled": True,
        "category": "custom",
        "auth_modes": [{"value": "pool", "label": "账号池"}],
        "fields": [
            {
                "key": "local_ms_pool_file",
                "label": "账号池文件路径",
                "placeholder": "/Users/you/ms-mail-pool.txt",
                "category": "connection",
                "hint": "可选；每行一条心蓝邮箱助手通用格式。配置文件路径后无需把账号明文粘贴到设置页。",
            },
            {
                "key": "local_ms_pool_text",
                "label": "账号池文本",
                "type": "textarea",
                "category": "auth",
                "hint": "可选；直接粘贴心蓝邮箱助手通用格式。支持逗号、中文逗号、TAB、---- 分隔。",
            },
            {
                "key": "local_ms_graph_scope",
                "label": "Graph Scope",
                "placeholder": "https://graph.microsoft.com/Mail.Read offline_access",
                "category": "connection",
            },
            {
                "key": "local_ms_pool_state_file",
                "label": "占用状态文件",
                "placeholder": "默认 data/.local_ms_mailbox_pool_state.json",
                "category": "connection",
                "hint": "用于避免同一个邮箱被重复分配；清空该文件可重置账号池占用状态。",
            },
            {
                "key": "local_ms_pool_allow_reuse",
                "label": "允许重复使用邮箱",
                "type": "toggle",
                "category": "connection",
                "hint": "测试时可开启；批量注册建议关闭。",
            },
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "xiaopingguo_api",
        "label": "小苹果邮件服务 (Outlook 别名)",
        "description": "小苹果邮件服务 (apple.882263.xyz) 提供 Outlook 别名邮箱，通过 refresh_token + client_id 收取验证码。支持 INBOX/Junk 双文件夹检查。",
        "driver_type": "xiaopingguo_api",
        "default_auth_mode": "token",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "token", "label": "OAuth Token"}],
        "fields": [
            {"key": "xiaopingguo_email", "label": "Outlook 邮箱地址", "placeholder": "alias@outlook.com", "category": "identity"},
            {"key": "xiaopingguo_client_id", "label": "Client ID", "secret": True, "category": "auth"},
            {"key": "xiaopingguo_refresh_token", "label": "Refresh Token", "secret": True, "category": "auth"},
            {"key": "xiaopingguo_api_base", "label": "API 地址（可选）", "placeholder": "https://apple.882263.xyz", "category": "connection"},
            {"key": "xiaopingguo_send_password", "label": "发送密码（可选）", "secret": True, "category": "auth", "hint": "如果 API 启用了 SEND_PASSWORD 验证则需要填写"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "generic_http_mailbox",
        "label": "通用 HTTP 邮箱",
        "description": "通过配置 HTTP 端点和认证方式对接任意邮箱 API，适合高级用户",
        "driver_type": "generic_http_mailbox",
        "default_auth_mode": "",
        "enabled": True,
        "category": "custom",
        "auth_modes": [],
        "fields": [],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "onesecmail_api",
        "label": "1SecMail (免费)",
        "description": "1SecMail.com 完全免费临时邮箱，6个可选域名，有效期约1小时，无需任何配置",
        "driver_type": "onesecmail_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "onesecmail_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "1secmail.com", "label": "1secmail.com"},
                {"value": "1secmail.org", "label": "1secmail.org"},
                {"value": "1secmail.net", "label": "1secmail.net"},
                {"value": "wwjmp.com", "label": "wwjmp.com"},
                {"value": "xojxe.com", "label": "xojxe.com"},
                {"value": "yoggm.com", "label": "yoggm.com"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "tempmail_so_api",
        "label": "TempMail.so (免费)",
        "description": "TempMail.so 免费临时邮箱，可选 API Key 认证；如果接口不可用会明确失败并交给上层 fallback。",
        "driver_type": "tempmail_so_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "tempmail_so_api_base", "label": "API 地址（可选）", "placeholder": "https://api.tempmail.so", "category": "connection"},
            {"key": "tempmail_so_api_key", "label": "API Key（可选）", "secret": True, "category": "auth", "hint": "免费模式可不填。"},
            {"key": "tempmail_so_domain", "label": "邮箱域名", "placeholder": "自动选择", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "fakemail_net_api",
        "label": "FakeMail.net (免费)",
        "description": "FakeMail.net 完全免费临时邮箱，有效期2周，基于Web爬取，无需任何配置",
        "driver_type": "fakemail_net_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "nada_email_api",
        "label": "Nada.email (免费)",
        "description": "Nada.email / Getnada 完全免费临时邮箱，支持多域名，简单REST API，无需注册",
        "driver_type": "nada_email_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "nada_email_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "getnada.com", "label": "getnada.com"},
                {"value": "nada.email", "label": "nada.email"},
                {"value": "getairmail.com", "label": "getairmail.com"},
                {"value": "grr.la", "label": "grr.la"},
                {"value": "spam4.me", "label": "spam4.me"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "linshigmail_api",
        "label": "临时Gmail (免费)",
        "description": "中国免费临时邮箱服务，支持多个国内临时邮箱网站，适合国内服务注册",
        "driver_type": "linshigmail_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "linshigmail_service", "label": "邮箱服务", "type": "select", "options": [
                {"value": "linshigmail", "label": "临时Gmail (linshigmail.com)"},
                {"value": "tempmail_cn", "label": "中国临时邮箱 (tempmail.cn)"},
            ], "category": "connection"},
            {"key": "linshigmail_domain", "label": "邮箱域名", "placeholder": "gmail.com", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "tempmail_org_api",
        "label": "Temp-Mail.org (免费)",
        "description": "Temp-Mail.org 完全免费临时邮箱，支持多个域名，邮件自动删除，无需注册",
        "driver_type": "tempmail_org_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "tempmail_org_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "1secmail.com", "label": "1secmail.com"},
                {"value": "1secmail.org", "label": "1secmail.org"},
                {"value": "1secmail.net", "label": "1secmail.net"},
                {"value": "wwjmp.com", "label": "wwjmp.com"},
                {"value": "xojxe.com", "label": "xojxe.com"},
                {"value": "yoggm.com", "label": "yoggm.com"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "guerrilla_mail_api",
        "label": "Guerrilla Mail (免费)",
        "description": "Guerrilla Mail 完全免费临时邮箱，8个可选域名，有效期15分钟，支持自定义邮箱地址",
        "driver_type": "guerrilla_mail_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "guerrilla_mail_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "guerrillamail.com", "label": "guerrillamail.com"},
                {"value": "guerrillamail.net", "label": "guerrillamail.net"},
                {"value": "guerrillamail.org", "label": "guerrillamail.org"},
                {"value": "sharklasers.com", "label": "sharklasers.com"},
                {"value": "guerrillamail.de", "label": "guerrillamail.de"},
                {"value": "grr.la", "label": "grr.la"},
                {"value": "guerrillamail.biz", "label": "guerrillamail.biz"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "mailpoof_api",
        "label": "MailPoof (免费)",
        "description": "MailPoof.com 完全免费临时邮箱，支持自定义邮箱地址，有效期30分钟，无需注册",
        "driver_type": "mailpoof_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "mailpoof_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "mailpoof.com", "label": "mailpoof.com"},
                {"value": "mpoof.com", "label": "mpoof.com"},
                {"value": "mailpoof.org", "label": "mailpoof.org"},
                {"value": "mpoof.org", "label": "mpoof.org"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "tempmail_plus_api",
        "label": "TempMail.plus (免费)",
        "description": "TempMail.plus 完全免费临时邮箱，支持自定义邮箱地址，有效期60分钟，无需注册",
        "driver_type": "tempmail_plus_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "tempmail_plus_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "tempmail.plus", "label": "tempmail.plus"},
                {"value": "tmpmail.org", "label": "tmpmail.org"},
                {"value": "10minutemail.org", "label": "10minutemail.org"},
                {"value": "tempmail.org", "label": "tempmail.org"},
                {"value": "temp-mail.org", "label": "temp-mail.org"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "tempmail_io_api",
        "label": "Temp-Mail.io (免费)",
        "description": "Temp-Mail.io 完全免费临时邮箱，支持自定义邮箱地址，多个域名可选，无需注册",
        "driver_type": "tempmail_io_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "tempmail_io_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "temp-mail.io", "label": "temp-mail.io"},
                {"value": "10minutemail.org", "label": "10minutemail.org"},
                {"value": "throwaway.email", "label": "throwaway.email"},
                {"value": "temp-mail.org", "label": "temp-mail.org"},
                {"value": "guerrillamail.org", "label": "guerrillamail.org"},
                {"value": "maildrop.cc", "label": "maildrop.cc"},
            ], "category": "connection"},
        ],
    },
    # ── captcha ──────────────────────────────────────────────────────
    {
        "provider_type": "captcha",
        "provider_key": "yescaptcha_api",
        "label": "YesCaptcha",
        "description": "YesCaptcha 云端验证码识别服务，支持 Turnstile 等类型",
        "driver_type": "yescaptcha_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "yescaptcha_key", "label": "Client Key", "secret": True},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "twocaptcha_api",
        "label": "2Captcha",
        "description": "2Captcha 云端验证码识别服务，支持 Turnstile 等类型",
        "driver_type": "twocaptcha_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "twocaptcha_key", "label": "API Key", "secret": True},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "local_solver",
        "label": "本地验证码求解器",
        "description": "调用本地 api_solver 服务（Camoufox/patchright）解 Turnstile 验证码",
        "driver_type": "local_solver",
        "default_auth_mode": "",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [],
        "fields": [
            {"key": "solver_url", "label": "Solver 地址", "placeholder": "http://localhost:8889"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "manual",
        "label": "人工打码",
        "description": "阻塞等待用户手动输入验证码，适用于调试场景",
        "driver_type": "manual",
        "default_auth_mode": "",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [],
        "fields": [],
    },
    {
        "provider_type": "captcha",
        "provider_key": "nopecha_api",
        "label": "NopeCHA (免费)",
        "description": "NopeCHA 免费AI验证码解决服务，每日免费额度，支持reCAPTCHA、hCaptcha、Turnstile等多种类型",
        "driver_type": "nopecha_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "free",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "nopecha_api_key", "label": "API Key", "secret": True, "category": "auth", "hint": "从 https://nopecha.com 免费注册获取"},
            {"key": "nopecha_proxy", "label": "代理地址 (可选)", "placeholder": "http://127.0.0.1:7890", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "solvecaptcha_api",
        "label": "SolveCaptcha (免费)",
        "description": "SolveCaptcha 免费验证码解决服务，提供免费试用额度，支持多种验证码类型",
        "driver_type": "solvecaptcha_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "free",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "solvecaptcha_api_key", "label": "API Key", "secret": True, "category": "auth", "hint": "从 https://solvecaptcha.com 免费注册获取"},
            {"key": "solvecaptcha_proxy", "label": "代理地址 (可选)", "placeholder": "http://127.0.0.1:7890", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "capmonster_api",
        "label": "CapMonster (免费)",
        "description": "CapMonster Cloud 免费验证码解决服务，AI驱动，响应速度快，支持多种验证码类型",
        "driver_type": "capmonster_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "free",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "capmonster_api_key", "label": "API Key", "secret": True, "category": "auth", "hint": "从 https://capmonster.cloud 免费注册获取"},
            {"key": "capmonster_proxy", "label": "代理地址 (可选)", "placeholder": "http://127.0.0.1:7890", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "anti_captcha_api",
        "label": "Anti-Captcha (免费)",
        "description": "Anti-Captcha.com 免费验证码解决服务，提供免费试用额度，支持多种验证码类型",
        "driver_type": "anti_captcha_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "free",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "anti_captcha_api_key", "label": "API Key", "secret": True, "category": "auth", "hint": "从 https://anti-captcha.com 免费注册获取"},
            {"key": "anti_captcha_proxy", "label": "代理地址 (可选)", "placeholder": "http://127.0.0.1:7890", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "two_captcha_api",
        "label": "2Captcha (免费)",
        "description": "2Captcha.com 免费验证码解决服务，提供免费试用额度，支持多种验证码类型",
        "driver_type": "two_captcha_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "free",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "two_captcha_api_key", "label": "API Key", "secret": True, "category": "auth", "hint": "从 https://2captcha.com 免费注册获取"},
            {"key": "two_captcha_proxy", "label": "代理地址 (可选)", "placeholder": "http://127.0.0.1:7890", "category": "connection"},
        ],
    },
    # ── sms ──────────────────────────────────────────────────────────
    {
        "provider_type": "sms",
        "provider_key": "herosms_api",
        "label": "HeroSMS",
        "description": "HeroSMS 接码平台，支持号码复用和自动重发",
        "driver_type": "herosms_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "herosms_api_key", "label": "API Key", "secret": True, "category": "auth"},
            {"key": "herosms_default_country", "label": "默认国家", "type": "async-select", "asyncUrl": "/sms/herosms/countries", "asyncValueKey": "id", "asyncLabelKey": "chn", "placeholder": "请选择国家..."},
            {"key": "herosms_default_service", "label": "默认服务", "type": "async-select", "asyncUrl": "/sms/herosms/services", "asyncValueKey": "code", "asyncLabelKey": "name", "placeholder": "请选择服务..."},
            {"key": "herosms_max_price", "label": "最大价格 (可选)", "placeholder": "-1"},
            {"key": "herosms_auto_country", "label": "自动选择最优国家", "type": "toggle", "hint": "启用后忽略默认国家，自动选择价格最低且库存充足的国家"},
            {"key": "herosms_auto_country_min_stock", "label": "自动选国最低库存", "placeholder": "20"},
            {"key": "herosms_auto_country_max_price", "label": "自动选国最高价格", "placeholder": "0 (不限)"},
            {"key": "register_phone_extra_max", "label": "号码复用额外上限", "placeholder": "3"},
            {"key": "register_reuse_phone_to_max", "label": "复用号码至最大", "type": "toggle"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "sms_activate_api",
        "label": "SMS-Activate",
        "description": "SMS-Activate 接码平台 (sms-activate.guru)",
        "driver_type": "sms_activate_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "sms_activate_api_key", "label": "API Key", "secret": True},
            {"key": "sms_activate_default_country", "label": "默认国家代码", "placeholder": "ru"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "smsbower_api",
        "label": "SMSBower",
        "description": "SMSBower 接码平台，API 兼容 HeroSMS，支持号码复用和自动重发",
        "driver_type": "smsbower_api",
        "default_auth_mode": "apikey",
        "enabled": True,
        "category": "thirdparty",
        "auth_modes": [{"value": "apikey", "label": "API Key"}],
        "fields": [
            {"key": "smsbower_api_key", "label": "API Key", "secret": True, "category": "auth"},
            {"key": "smsbower_default_country", "label": "默认国家", "type": "async-select", "asyncUrl": "/sms/smsbower/countries", "asyncValueKey": "id", "asyncLabelKey": "chn", "placeholder": "请选择国家..."},
            {"key": "smsbower_default_service", "label": "默认服务", "type": "async-select", "asyncUrl": "/sms/smsbower/services", "asyncValueKey": "code", "asyncLabelKey": "name", "placeholder": "请选择服务..."},
            {"key": "smsbower_max_price", "label": "最大价格 (可选)", "placeholder": "-1"},
            {"key": "smsbower_auto_country", "label": "自动选择最优国家", "type": "toggle", "hint": "启用后忽略默认国家，自动选择价格最低且库存充足的国家"},
            {"key": "register_phone_extra_max", "label": "号码复用额外上限", "placeholder": "3"},
            {"key": "register_reuse_phone_to_max", "label": "复用号码至最大", "type": "toggle"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "free_otp_api",
        "label": "Free OTP API (免费)",
        "description": "Shelex Free OTP API - 聚合7个免费SMS数据源的完全免费接码服务，无需API Key",
        "driver_type": "free_otp_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "free_otp_country", "label": "默认国家", "placeholder": "USA", "category": "connection"},
            {"key": "free_otp_source", "label": "数据源", "type": "select", "options": [
                {"value": "quackr.io", "label": "quackr.io (推荐)"},
                {"value": "smstome.com", "label": "smstome.com"},
                {"value": "anonymsms.com", "label": "anonymsms.com"},
                {"value": "receive-sms-free.cc", "label": "receive-sms-free.cc"},
                {"value": "receivesms.co", "label": "receivesms.co"},
                {"value": "receiveasmsonline.com", "label": "receiveasmsonline.com"},
                {"value": "receive-smss-online.com", "label": "receive-smss-online.com"}
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "free_sms_scraper_api",
        "label": "Free SMS Scraper (免费)",
        "description": "基于Web爬取的免费SMS接码服务，支持smstome.com等网站，无需API Key",
        "driver_type": "free_sms_scraper_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "free_sms_site", "label": "网站", "type": "select", "options": [
                {"value": "smstome.com", "label": "smstome.com"},
            ], "category": "connection"},
            {"key": "free_sms_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "uk", "label": "英国"},
                {"value": "australia", "label": "澳大利亚"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "public_sms_api",
        "label": "Public SMS (免费)",
        "description": "公共SMS网站接码服务，支持7sim.org、receivesms.org等，无需API Key",
        "driver_type": "public_sms_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "public_sms_service", "label": "服务", "type": "select", "options": [
                {"value": "7sim", "label": "7sim.org"},
                {"value": "receivesms", "label": "receivesms.org"},
            ], "category": "connection"},
            {"key": "public_sms_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "temp_number_api",
        "label": "Temp-Number.com (免费)",
        "description": "Temp-Number.com 完全免费SMS接码服务，支持GitHub等热门服务，无需API Key",
        "driver_type": "temp_number_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "temp_number_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "russia", "label": "俄罗斯"},
                {"value": "china", "label": "中国"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "receivesms_fast_api",
        "label": "ReceiveSMSFast.com (免费)",
        "description": "ReceiveSMSFast.com 完全免费SMS接码服务，支持GitHub等热门服务，无需API Key",
        "driver_type": "receivesms_fast_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "receivesms_fast_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "receive_sms_online_api",
        "label": "Receive-SMS-Online (免费)",
        "description": "Receive-SMS-Online.com 完全免费SMS接码服务，支持多个国家，无需API Key",
        "driver_type": "receive_sms_online_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "receive_sms_online_country", "label": "默认国家", "type": "select", "options": [
                {"value": "united-states", "label": "美国"},
                {"value": "united-kingdom", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "sweden", "label": "瑞典"},
                {"value": "netherlands", "label": "荷兰"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "sms_receive_free_api",
        "label": "SMS-Receive-Free (免费)",
        "description": "SMS-Receive-Free.com 完全免费SMS接码服务，支持多个国家，无需API Key",
        "driver_type": "sms_receive_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "sms_receive_free_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "temp_sms_api",
        "label": "Temp-SMS-API (免费)",
        "description": "Temp-SMS-API.com 完全免费SMS接码服务，支持10个国家，无需API Key",
        "driver_type": "temp_sms_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "temp_sms_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
                {"value": "netherlands", "label": "荷兰"},
                {"value": "poland", "label": "波兰"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "receive_sms_cc_api",
        "label": "Receive-SMS.cc (免费)",
        "description": "Receive-SMS.cc 完全免费SMS接码服务，支持12个国家，无需API Key",
        "driver_type": "receive_sms_cc_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "receive_sms_cc_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
                {"value": "netherlands", "label": "荷兰"},
                {"value": "sweden", "label": "瑞典"},
                {"value": "norway", "label": "挪威"},
                {"value": "denmark", "label": "丹麦"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "sms24_me_api",
        "label": "SMS24.me (免费)",
        "description": "SMS24.me 完全免费SMS接码服务，支持15个国家，无需API Key，实时更新号码",
        "driver_type": "sms24_me_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "sms24_me_country", "label": "默认国家", "type": "select", "options": [
                {"value": "us", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
                {"value": "netherlands", "label": "荷兰"},
                {"value": "poland", "label": "波兰"},
                {"value": "sweden", "label": "瑞典"},
                {"value": "norway", "label": "挪威"},
                {"value": "denmark", "label": "丹麦"},
                {"value": "finland", "label": "芬兰"},
                {"value": "belgium", "label": "比利时"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "anonymsms_api",
        "label": "AnonymSMS (免费)",
        "description": "AnonymSMS 完全免费SMS接码服务，支持19个国家，无需API Key，安全匿名，实时更新号码",
        "driver_type": "anonymsms_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "anonymsms_country", "label": "默认国家", "type": "select", "options": [
                {"value": "us", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
                {"value": "netherlands", "label": "荷兰"},
                {"value": "poland", "label": "波兰"},
                {"value": "sweden", "label": "瑞典"},
                {"value": "norway", "label": "挪威"},
                {"value": "denmark", "label": "丹麦"},
                {"value": "finland", "label": "芬兰"},
                {"value": "belgium", "label": "比利时"},
                {"value": "ireland", "label": "爱尔兰"},
                {"value": "austria", "label": "奥地利"},
                {"value": "switzerland", "label": "瑞士"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "free_otp_api_new",
        "label": "Free OTP API (免费)",
        "description": "Free OTP API 完全免费OTP接码服务，支持多个国家，基于GitHub开源项目，无需API Key",
        "driver_type": "free_otp_api_new",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "free_otp_api_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "ukraine", "label": "乌克兰"},
                {"value": "moldova", "label": "摩尔多瓦"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
                {"value": "netherlands", "label": "荷兰"},
                {"value": "poland", "label": "波兰"},
                {"value": "sweden", "label": "瑞典"},
                {"value": "norway", "label": "挪威"},
                {"value": "denmark", "label": "丹麦"},
                {"value": "finland", "label": "芬兰"},
                {"value": "belgium", "label": "比利时"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "ireland", "label": "爱尔兰"},
                {"value": "austria", "label": "奥地利"},
                {"value": "switzerland", "label": "瑞士"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "receivesmsfast_api",
        "label": "ReceiveSMSFast (免费)",
        "description": "ReceiveSMSFast 完全免费SMS接码服务，支持20个国家，快速响应，实时更新号码",
        "driver_type": "receivesmsfast_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "receivesmsfast_country", "label": "默认国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "china", "label": "中国"},
                {"value": "india", "label": "印度"},
                {"value": "russia", "label": "俄罗斯"},
                {"value": "sweden", "label": "瑞典"},
                {"value": "canada", "label": "加拿大"},
                {"value": "france", "label": "法国"},
                {"value": "finland", "label": "芬兰"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "germany", "label": "德国"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
                {"value": "netherlands", "label": "荷兰"},
                {"value": "poland", "label": "波兰"},
                {"value": "japan", "label": "日本"},
                {"value": "south_korea", "label": "韩国"},
                {"value": "brazil", "label": "巴西"},
                {"value": "mexico", "label": "墨西哥"},
            ], "category": "connection"},
        ],
    },
    # ── proxy ────────────────────────────────────────────────────────
    {
        "provider_type": "proxy",
        "provider_key": "api_extract",
        "label": "API 提取代理",
        "description": "通过 HTTP API 动态提取代理 IP 列表，适用于大多数代理商的 API 提取接口",
        "driver_type": "api_extract",
        "default_auth_mode": "",
        "enabled": False,
        "category": "thirdparty",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_api_url", "label": "API 地址", "placeholder": "https://provider.com/api/get_proxy?key=xxx"},
            {"key": "proxy_protocol", "label": "协议", "placeholder": "http / socks5"},
            {"key": "proxy_username", "label": "用户名 (可选)"},
            {"key": "proxy_password", "label": "密码 (可选)", "secret": True},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "rotating_gateway",
        "label": "旋转网关代理",
        "description": "固定入口地址，每次请求自动分配不同出口 IP，适用于 BrightData / Oxylabs / IPRoyal 等",
        "driver_type": "rotating_gateway",
        "default_auth_mode": "",
        "enabled": False,
        "category": "thirdparty",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_gateway_url", "label": "网关地址", "placeholder": "http://user:pass@gate.example.com:7777"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "free_proxy_list_api",
        "label": "免费代理列表",
        "description": "完全免费代理资源管理器，聚合多个免费代理源，支持HTTP/HTTPS/SOCKS4/SOCKS5，自动验证和轮换",
        "driver_type": "free_proxy_list_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "proxy_rotator_api",
        "label": "代理轮换管理器",
        "description": "免费代理轮换管理器，自动从多个源获取代理，智能轮换和故障转移，支持多种代理类型",
        "driver_type": "proxy_rotator_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "free_proxy_scraper_api",
        "label": "免费代理爬虫",
        "description": "免费代理爬虫管理器，自动从多个源爬取代理，智能验证和清洗，支持多种代理类型",
        "driver_type": "free_proxy_scraper_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "github_proxy_scraper_api",
        "label": "GitHub代理爬虫",
        "description": "GitHub代理爬虫管理器，从多个GitHub仓库获取免费代理，智能验证和清洗，支持多种代理类型",
        "driver_type": "github_proxy_scraper_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "proxifly_proxy_api",
        "label": "Proxifly代理",
        "description": "Proxifly官方代理资源管理器，从官方仓库获取代理，支持HTTP/HTTPS/SOCKS4/SOCKS5，智能验证和清洗",
        "driver_type": "proxifly_proxy_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "proxy_scraper_api",
        "label": "代理爬虫管理器",
        "description": "代理爬虫管理器，从80+个URL并发爬取代理，高效并发处理，支持多种代理类型",
        "driver_type": "proxy_scraper_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    # ── captcha ────────────────────────────────────────────────────────
    {
        "provider_type": "captcha",
        "provider_key": "ai_captcha_bypass_api",
        "label": "AI Captcha Bypass (免费)",
        "description": "AI驱动的免费验证码解决服务，基于GitHub开源项目，支持多种验证码类型，无需API Key",
        "driver_type": "ai_captcha_bypass_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "captcha_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "nopecha_free_api",
        "label": "NopeCHA Free (免费)",
        "description": "基于NopeCHA的免费验证码解决服务，支持多种验证码类型，AI驱动解决方案，无需API Key",
        "driver_type": "nopecha_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "captcha_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    # ── mailbox ────────────────────────────────────────────────────────
    {
        "provider_type": "mailbox",
        "provider_key": "temp_mail_api_new",
        "label": "Temp Mail API (免费)",
        "description": "Temp Mail API 完全免费临时邮箱服务，基于GitHub开源项目，支持自定义邮箱地址，实时邮件接收",
        "driver_type": "temp_mail_api_new",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "temp_mail_api_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "temp-mail.org", "label": "temp-mail.org"},
                {"value": "tempmail.org", "label": "tempmail.org"},
                {"value": "10minutemail.com", "label": "10minutemail.com"},
                {"value": "guerrillamail.com", "label": "guerrillamail.com"},
                {"value": "maildrop.cc", "label": "maildrop.cc"},
                {"value": "yopmail.com", "label": "yopmail.com"},
                {"value": "mailinator.com", "label": "mailinator.com"},
                {"value": "tempmail.plus", "label": "tempmail.plus"},
                {"value": "temp-mail.io", "label": "temp-mail.io"},
                {"value": "tempmail.de", "label": "tempmail.de"},
            ], "category": "connection"},
            {"key": "mailbox_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "maildrop_cc_api",
        "label": "MailDrop.cc (免费)",
        "description": "MailDrop.cc 完全免费临时邮箱服务，支持自定义邮箱地址，实时邮件接收，简洁Web界面",
        "driver_type": "maildrop_cc_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "maildrop_cc_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "maildrop.cc", "label": "maildrop.cc"},
                {"value": "maildrop.io", "label": "maildrop.io"},
                {"value": "10minutemail.com", "label": "10minutemail.com"},
                {"value": "tempmail.org", "label": "tempmail.org"},
                {"value": "guerrillamail.com", "label": "guerrillamail.com"},
                {"value": "yopmail.com", "label": "yopmail.com"},
                {"value": "mailinator.com", "label": "mailinator.com"},
            ], "category": "connection"},
            {"key": "mailbox_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "temp_number_com_api",
        "label": "Temp-Number.com (免费)",
        "description": "Temp-Number.com 完全免费SMS接码服务，支持多个平台，实时更新号码，简洁Web界面",
        "driver_type": "temp_number_com_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "temp_number_com_platform", "label": "目标平台", "type": "select", "options": [
                {"value": "github", "label": "GitHub"},
                {"value": "whatsapp", "label": "WhatsApp"},
                {"value": "twitter", "label": "Twitter"},
                {"value": "telegram", "label": "Telegram"},
                {"value": "discord", "label": "Discord"},
                {"value": "instagram", "label": "Instagram"},
                {"value": "facebook", "label": "Facebook"},
                {"value": "google", "label": "Google"},
                {"value": "microsoft", "label": "Microsoft"},
                {"value": "apple", "label": "Apple"},
                {"value": "amazon", "label": "Amazon"},
                {"value": "netflix", "label": "Netflix"},
                {"value": "spotify", "label": "Spotify"},
                {"value": "tiktok", "label": "TikTok"},
                {"value": "snapchat", "label": "Snapchat"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "iplocate_proxy_api",
        "label": "IPLocate代理",
        "description": "IPLocate官方代理资源管理器，从官方仓库获取验证过的代理，支持HTTP/HTTPS/SOCKS4/SOCKS5",
        "driver_type": "iplocate_proxy_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "buster_free_api",
        "label": "Buster Free (免费)",
        "description": "基于Buster的免费验证码解决服务，支持多种验证码类型，浏览器自动化解决方案",
        "driver_type": "buster_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "captcha_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "guerrilla_mail_free_api",
        "label": "Guerrilla Mail Free (免费)",
        "description": "Guerrilla Mail Free 完全免费临时邮箱服务，基于Guerrilla Mail API，支持自定义邮箱地址，高可投递性",
        "driver_type": "guerrilla_mail_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "guerrilla_mail_free_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "guerrillamail.com", "label": "guerrillamail.com"},
                {"value": "guerrillamail.de", "label": "guerrillamail.de"},
                {"value": "guerrillamail.net", "label": "guerrillamail.net"},
                {"value": "sharklasers.com", "label": "sharklasers.com"},
                {"value": "grr.la", "label": "grr.la"},
                {"value": "guerrillamail.biz", "label": "guerrillamail.biz"},
                {"value": "guerrillamail.org", "label": "guerrillamail.org"},
                {"value": "guerrillamail.info", "label": "guerrillamail.info"},
                {"value": "spam4.me", "label": "spam4.me"},
                {"value": "guerrillamail.co", "label": "guerrillamail.co"},
            ], "category": "connection"},
            {"key": "mailbox_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "thespeedx_proxy_api",
        "label": "TheSpeedX代理",
        "description": "TheSpeedX官方代理资源管理器，从官方仓库获取高质量代理，支持HTTP/HTTPS/SOCKS4/SOCKS5",
        "driver_type": "thespeedx_proxy_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "captcha_harvester_free_api",
        "label": "CaptchaHarvester Free (免费)",
        "description": "基于CaptchaHarvester的免费验证码解决服务，支持多种验证码类型，自动化解决方案",
        "driver_type": "captcha_harvester_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "captcha_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "ten_minute_mail_free_api",
        "label": "10 Minute Mail Free (免费)",
        "description": "10 Minute Mail Free 完全免费临时邮箱服务，基于10MinuteMail API，支持自定义邮箱地址，10分钟自动过期",
        "driver_type": "ten_minute_mail_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "ten_minute_mail_free_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "10minutemail.com", "label": "10minutemail.com"},
                {"value": "10minutemail.org", "label": "10minutemail.org"},
                {"value": "10minutemail.net", "label": "10minutemail.net"},
                {"value": "10minutemail.info", "label": "10minutemail.info"},
                {"value": "10minutemail.biz", "label": "10minutemail.biz"},
                {"value": "10minutemail.co", "label": "10minutemail.co"},
                {"value": "10minutemail.xyz", "label": "10minutemail.xyz"},
                {"value": "10minutemail.me", "label": "10minutemail.me"},
                {"value": "10minutemail.us", "label": "10minutemail.us"},
                {"value": "10minutemail.eu", "label": "10minutemail.eu"},
            ], "category": "connection"},
            {"key": "mailbox_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "sms",
        "provider_key": "sms_number_verifier_api",
        "label": "SMS Number Verifier (免费)",
        "description": "SMS Number Verifier 完全免费SMS接码服务，支持多个国家，实时更新号码，简洁Web界面",
        "driver_type": "sms_number_verifier_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "sms_number_verifier_country", "label": "国家", "type": "select", "options": [
                {"value": "usa", "label": "美国"},
                {"value": "uk", "label": "英国"},
                {"value": "canada", "label": "加拿大"},
                {"value": "australia", "label": "澳大利亚"},
                {"value": "germany", "label": "德国"},
                {"value": "france", "label": "法国"},
                {"value": "spain", "label": "西班牙"},
                {"value": "italy", "label": "意大利"},
                {"value": "netherlands", "label": "荷兰"},
                {"value": "poland", "label": "波兰"},
                {"value": "sweden", "label": "瑞典"},
                {"value": "norway", "label": "挪威"},
                {"value": "denmark", "label": "丹麦"},
                {"value": "finland", "label": "芬兰"},
                {"value": "belgium", "label": "比利时"},
                {"value": "ireland", "label": "爱尔兰"},
                {"value": "austria", "label": "奥地利"},
                {"value": "switzerland", "label": "瑞士"},
                {"value": "china", "label": "中国"},
                {"value": "india", "label": "印度"},
                {"value": "russia", "label": "俄罗斯"},
                {"value": "japan", "label": "日本"},
                {"value": "south_korea", "label": "韩国"},
                {"value": "brazil", "label": "巴西"},
                {"value": "mexico", "label": "墨西哥"},
                {"value": "argentina", "label": "阿根廷"},
                {"value": "chile", "label": "智利"},
                {"value": "colombia", "label": "哥伦比亚"},
                {"value": "peru", "label": "秘鲁"},
                {"value": "egypt", "label": "埃及"},
                {"value": "south_africa", "label": "南非"},
                {"value": "turkey", "label": "土耳其"},
                {"value": "israel", "label": "以色列"},
                {"value": "uae", "label": "阿联酋"},
                {"value": "saudi_arabia", "label": "沙特阿拉伯"},
                {"value": "singapore", "label": "新加坡"},
                {"value": "malaysia", "label": "马来西亚"},
                {"value": "thailand", "label": "泰国"},
                {"value": "philippines", "label": "菲律宾"},
                {"value": "indonesia", "label": "印度尼西亚"},
                {"value": "vietnam", "label": "越南"},
                {"value": "pakistan", "label": "巴基斯坦"},
                {"value": "bangladesh", "label": "孟加拉国"},
                {"value": "new_zealand", "label": "新西兰"},
            ], "category": "connection"},
        ],
    },
    {
        "provider_type": "proxy",
        "provider_key": "free_proxies_api_api",
        "label": "Free Proxies API",
        "description": "Free Proxies API 官方代理资源管理器，从GitHub topics获取高质量代理，支持HTTP/HTTPS/SOCKS4/SOCKS5",
        "driver_type": "free_proxies_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "proxy_type", "label": "代理类型", "type": "select", "options": [
                {"value": "http", "label": "HTTP"},
                {"value": "https", "label": "HTTPS"},
                {"value": "socks4", "label": "SOCKS4"},
                {"value": "socks5", "label": "SOCKS5"},
            ], "category": "connection"},
            {"key": "proxy_timeout", "label": "连接超时", "placeholder": "10", "category": "connection"},
            {"key": "proxy_max_retries", "label": "最大重试", "placeholder": "3", "category": "connection"},
        ],
    },
    {
        "provider_type": "captcha",
        "provider_key": "image_captcha_solver_free_api",
        "label": "Image Captcha Solver Free (免费)",
        "description": "基于Image Captcha Solver的免费验证码解决服务，支持多种验证码类型，图像识别解决方案",
        "driver_type": "image_captcha_solver_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "captcha_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
    {
        "provider_type": "mailbox",
        "provider_key": "tempmail_api_free_api",
        "label": "TempMail API Free (免费)",
        "description": "TempMail API Free 完全免费临时邮箱服务，基于TempMail API，支持自定义邮箱地址，高可投递性",
        "driver_type": "tempmail_api_free_api",
        "default_auth_mode": "",
        "enabled": True,
        "category": "free",
        "auth_modes": [],
        "fields": [
            {"key": "tempmail_api_free_domain", "label": "邮箱域名", "type": "select", "options": [
                {"value": "temp-mail.org", "label": "temp-mail.org"},
                {"value": "tempmail.org", "label": "tempmail.org"},
                {"value": "tempmail.io", "label": "tempmail.io"},
                {"value": "temp-mail.io", "label": "temp-mail.io"},
                {"value": "tempmail.dev", "label": "tempmail.dev"},
                {"value": "temp-mail.dev", "label": "temp-mail.dev"},
                {"value": "10minutemail.com", "label": "10minutemail.com"},
                {"value": "10minutemail.org", "label": "10minutemail.org"},
                {"value": "10minutemail.net", "label": "10minutemail.net"},
                {"value": "guerrillamail.com", "label": "guerrillamail.com"},
                {"value": "guerrillamail.org", "label": "guerrillamail.org"},
                {"value": "guerrillamail.net", "label": "guerrillamail.net"},
                {"value": "maildrop.cc", "label": "maildrop.cc"},
                {"value": "maildrop.io", "label": "maildrop.io"},
                {"value": "yopmail.com", "label": "yopmail.com"},
                {"value": "yopmail.net", "label": "yopmail.net"},
                {"value": "yopmail.org", "label": "yopmail.org"},
                {"value": "mailinator.com", "label": "mailinator.com"},
                {"value": "mailinator.org", "label": "mailinator.org"},
                {"value": "mailinator.net", "label": "mailinator.net"},
            ], "category": "connection"},
            {"key": "mailbox_proxy", "label": "代理服务器", "placeholder": "http://proxy:port", "category": "connection"},
        ],
    },
]


class ProviderDefinitionsRepository:

    def ensure_seeded(self) -> None:
        """将内置 provider definition 种子数据写入数据库。

        新增的插入，已存在的更新字段定义（label、description、fields 等），
        确保代码升级后内置 provider 的元数据能同步到数据库。
        """
        with Session(engine) as session:
            existing: dict[str, ProviderDefinitionModel] = {}
            for row in session.exec(select(ProviderDefinitionModel)).all():
                key = f"{row.provider_type}::{row.provider_key}"
                existing[key] = row

            changed = False
            seen_in_seed: set[str] = set()
            for seed in _BUILTIN_DEFINITIONS:
                key = f"{seed['provider_type']}::{seed['provider_key']}"
                item = existing.get(key)

                if key in seen_in_seed:
                    logger.warning("种子数据存在重复 provider_key，后项将覆盖前项: %s", key)
                seen_in_seed.add(key)

                is_new = item is None
                if is_new:
                    # 新增
                    item = ProviderDefinitionModel(
                        provider_type=seed["provider_type"],
                        provider_key=seed["provider_key"],
                        created_at=_utcnow(),
                    )
                    existing[key] = item
                    logger.info("种子数据: 新增 %s/%s", seed["provider_type"], seed["provider_key"])

                # 更新元数据（每次启动都同步，确保代码变更生效）
                item.label = seed.get("label", seed["provider_key"])
                item.description = seed.get("description", "")
                item.driver_type = seed.get("driver_type", seed["provider_key"])
                item.default_auth_mode = seed.get("default_auth_mode", "")
                # 只在新创建时设置默认 enabled 值，不覆盖用户手动设置的状态
                if is_new:
                    item.enabled = seed.get("enabled", True)
                item.is_builtin = True
                item.category = seed.get("category", "")
                item.set_auth_modes(list(seed.get("auth_modes") or []))
                item.set_fields(list(seed.get("fields") or []))
                if not item.get_metadata():
                    # 只在 metadata 为空时写入种子值，避免覆盖用户自定义的 pipeline
                    item.set_metadata(dict(seed.get("metadata") or {}))
                item.updated_at = _utcnow()
                session.add(item)
                changed = True

            if changed:
                session.commit()

    # ── 查询（全部从 DB） ────────────────────────────────────────────

    def list_by_type(self, provider_type: str, *, enabled_only: bool = False) -> list[ProviderDefinitionModel]:
        with Session(engine) as session:
            query = select(ProviderDefinitionModel).where(ProviderDefinitionModel.provider_type == provider_type)
            if enabled_only:
                query = query.where(ProviderDefinitionModel.enabled == True)  # noqa: E712
            return session.exec(query.order_by(ProviderDefinitionModel.id)).all()

    def get_by_key(self, provider_type: str, provider_key: str) -> ProviderDefinitionModel | None:
        with Session(engine) as session:
            return session.exec(
                select(ProviderDefinitionModel)
                .where(ProviderDefinitionModel.provider_type == provider_type)
                .where(ProviderDefinitionModel.provider_key == provider_key)
            ).first()

    def list_driver_templates(self, provider_type: str) -> list[dict]:
        """从 DB 读取：按 driver_type 去重，返回可用驱动模板列表。"""
        with Session(engine) as session:
            definitions = session.exec(
                select(ProviderDefinitionModel)
                .where(ProviderDefinitionModel.provider_type == provider_type)
                .order_by(ProviderDefinitionModel.is_builtin.desc(), ProviderDefinitionModel.id)
            ).all()
        seen: dict[str, dict] = {}
        for d in definitions:
            dt = d.driver_type or ""
            if dt and dt not in seen:
                seen[dt] = {
                    "provider_type": d.provider_type,
                    "provider_key": d.provider_key,
                    "driver_type": dt,
                    "label": d.label,
                    "description": d.description,
                    "default_auth_mode": d.default_auth_mode,
                    "auth_modes": d.get_auth_modes(),
                    "fields": d.get_fields(),
                }
        return list(seen.values())

    def _get_driver_defaults(self, provider_type: str, driver_type: str) -> dict | None:
        """从 DB 中查找同 driver_type 的已有 definition 作为模板。"""
        with Session(engine) as session:
            ref = session.exec(
                select(ProviderDefinitionModel)
                .where(ProviderDefinitionModel.provider_type == provider_type)
                .where(ProviderDefinitionModel.driver_type == driver_type)
                .order_by(ProviderDefinitionModel.is_builtin.desc(), ProviderDefinitionModel.id)
            ).first()
            if not ref:
                return None
            return {
                "default_auth_mode": ref.default_auth_mode,
                "auth_modes": ref.get_auth_modes(),
                "fields": ref.get_fields(),
            }

    # ── 写入 ────────────────────────────────────────────────────────

    def save(
        self,
        *,
        definition_id: int | None,
        provider_type: str,
        provider_key: str,
        label: str,
        description: str,
        driver_type: str,
        enabled: bool,
        default_auth_mode: str = "",
        metadata: dict | None = None,
    ) -> ProviderDefinitionModel:
        defaults = self._get_driver_defaults(provider_type, driver_type)

        with Session(engine) as session:
            if definition_id:
                item = session.get(ProviderDefinitionModel, definition_id)
                if not item:
                    raise ValueError("provider definition 不存在")
            else:
                item = session.exec(
                    select(ProviderDefinitionModel)
                    .where(ProviderDefinitionModel.provider_type == provider_type)
                    .where(ProviderDefinitionModel.provider_key == provider_key)
                ).first()
                if not item:
                    item = ProviderDefinitionModel(
                        provider_type=provider_type,
                        provider_key=provider_key,
                    )
                    item.created_at = _utcnow()

            item.provider_type = provider_type
            item.provider_key = provider_key
            item.label = label or provider_key
            item.description = description or ""
            item.driver_type = driver_type
            item.default_auth_mode = default_auth_mode or item.default_auth_mode or (defaults.get("default_auth_mode", "") if defaults else "")
            item.enabled = bool(enabled)
            if not item.get_auth_modes() and defaults:
                item.set_auth_modes(list(defaults.get("auth_modes") or []))
            if not item.get_fields() and defaults:
                item.set_fields(list(defaults.get("fields") or []))
            item.set_metadata(dict(metadata or {}))
            item.updated_at = _utcnow()
            session.add(item)
            session.commit()
            session.refresh(item)
            return item

    def delete(self, definition_id: int) -> bool:
        with Session(engine) as session:
            item = session.get(ProviderDefinitionModel, definition_id)
            if not item:
                return False
            has_settings = session.exec(
                select(ProviderSettingModel)
                .where(ProviderSettingModel.provider_type == item.provider_type)
                .where(ProviderSettingModel.provider_key == item.provider_key)
            ).first()
            if has_settings:
                raise ValueError("请先删除对应 provider 配置，再删除 definition")
            session.delete(item)
            session.commit()
            return True
