"""
增强的邮箱服务管理器
适用于所有平台和所有模式的邮箱验证码获取
"""

import json
import time
import random
from typing import Optional, List, Dict, Any, Callable
from pathlib import Path

from core.email.otp_guard import validate_and_record_otp_code
from core.registration.models import RegistrationContext


def _truthy(value: Any, default: bool = True) -> bool:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", "否"}


def _flatten_keywords(value: Any) -> List[str]:
    """Normalize nested/list/comma keywords into a stable string list."""
    result: List[str] = []

    def add(item: Any) -> None:
        if item is None:
            return
        if isinstance(item, (list, tuple, set)):
            for child in item:
                add(child)
            return
        for part in str(item).split(","):
            text = part.strip()
            if text and text not in result:
                result.append(text)

    add(value)
    return result


class EnhancedMailboxManager:
    """增强的邮箱服务管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.providers = config.get('mailbox_providers', {})
        self.fallback_services = config.get('email_settings', {}).get('fallback_services', [])
        self.max_attempts = config.get('email_settings', {}).get('max_attempts', 5)
        self.retry_delay = config.get('email_settings', {}).get('retry_delay', 3)
        self.timeout = config.get('email_settings', {}).get('timeout', 180)
        
    def get_available_providers(self) -> List[str]:
        """获取可用的邮箱服务提供商"""
        available = []
        for service in self.fallback_services:
            if service in self.providers:
                provider_config = self.providers[service]
                if provider_config.get('api_base') and provider_config.get('priority', 999) > 0:
                    available.append(service)
        return sorted(available, key=lambda x: self.providers[x].get('priority', 999))
    
    def create_enhanced_otp_callback(
        self,
        ctx: RegistrationContext,
        *,
        keyword: str = "",
        timeout: Optional[int] = None,
        code_pattern: Optional[str] = None,
        wait_message: str = "等待验证码...",
        success_label: str = "验证码",
        platform_specific: bool = True
    ) -> Optional[Callable]:
        """创建增强的 OTP 回调函数"""
        
        def enhanced_otp_cb():
            ctx.log(wait_message)
            
            # 获取当前邮箱服务实例（不切换服务）
            mailbox = getattr(ctx.platform, "mailbox", None)
            mail_acct = getattr(ctx.identity, "mailbox_account", None)
            
            if not mailbox or not mail_acct:
                ctx.log("[!] 邮箱服务不可用")
                return None
            
            # 获取邮箱服务提供商名称
            provider_name = (mail_acct.extra or {}).get("mailbox_provider_key", "unknown")
            ctx.log(f"[*] 使用邮箱服务: {provider_name}")
            
            # 平台特定的关键词优化
            keywords = self._get_platform_keywords(ctx.platform_name, keyword) if platform_specific else _flatten_keywords(keyword)
            
            # 多种验证码模式
            code_patterns = self._get_code_patterns(ctx.platform_name, code_pattern)
            
            # 使用当前邮箱服务，尝试多种策略
            # Cursor 等平台的主题/正文可能不稳定，不能只试第一个关键词。
            dedup_keywords = _flatten_keywords(keywords)
            ctx.log(f"[*] 验证码关键词候选: {dedup_keywords}")
            ctx.log(f"[*] 验证码匹配模式候选: {code_patterns}")

            keyword_arg: str | list[str] = dedup_keywords if dedup_keywords else ""

            # 先用平台关键词一次性匹配，避免每个关键词都完整等待一次造成超时放大。
            for pattern in code_patterns:
                code = self._try_get_code(ctx, provider_name, keyword_arg, pattern, timeout, success_label)
                if code:
                    return code

            if not (code_pattern and _truthy(ctx.extra.get("otp_disable_unpatterned_fallback_when_pattern_set"), True)):
                code = self._try_get_code(ctx, provider_name, keyword_arg, None, timeout, success_label)
                if code:
                    return code

            # 兜底：关键词可能不准，但 before_ids/时间线才是判断新邮件的核心。
            # 发码后仍没命中时，直接拉全量新邮件尝试提取验证码。
            ctx.log("[*] 关键词匹配未命中，启用新增邮件兜底提取（忽略关键词，仍使用发码前快照）")
            for pattern in code_patterns:
                code = self._try_get_code(ctx, provider_name, "", pattern, timeout, success_label)
                if code:
                    return code
            
            ctx.log(f"[!] 无法从当前邮箱服务获取验证码")
            return None
        
        return enhanced_otp_cb
    
    def _get_platform_keywords(self, platform_name: str, base_keyword: str) -> List[str]:
        """获取平台特定的关键词"""
        platform_keywords = {
            "trae": [
                base_keyword,
                "Trae",
                "trae.ai",
                "verification",
                "verify",
                "code",
                "OTP"
            ],
            "grok": [
                base_keyword,
                "Grok",
                "x.ai",
                "X AI",
                "verification",
                "verify",
                "code",
                "验证码",
                "验证",
                "code",
                "otp",
                "OTP"
            ],
            "cursor": [
                base_keyword,
                "Cursor",
                "cursor.sh",
                "verification",
                "verify",
                "code",
                "验证码",
                "验证",
                "code",
                "otp",
                "OTP"
            ],
            "chatgpt": [
                base_keyword,
                "ChatGPT",
                "OpenAI",
                "verification",
                "verify",
                "code",
                "验证码",
                "验证",
                "code",
                "otp",
                "OTP"
            ],
            "kiro": [
                base_keyword,
                "Kiro",
                "kiro.ai",
                "verification",
                "verify",
                "code",
                "验证码",
                "验证",
                "code",
                "otp",
                "OTP"
            ],
            "windsurf": [
                base_keyword,
                "Windsurf",
                "windsurf.com",
                "verification",
                "verify",
                "code",
                "验证码",
                "验证",
                "code",
                "otp",
                "OTP"
            ],
        }
        
        return platform_keywords.get(platform_name, [base_keyword])
    
    def _get_code_patterns(self, platform_name: str, base_pattern: Optional[str]) -> List[str]:
        """获取平台特定的验证码模式"""
        if base_pattern:
            return [base_pattern]
        
        platform_patterns = {
            "trae": [
                r"(?<!#)(?<!\d)(\d{6})(?!\d)",
            ],
            "grok": [],  # 不使用模式限制，让邮箱服务自己灵活提取
            "cursor": [
                r"\b\d{6}\b",      # 6位数字
                r"\b\d{4,6}\b",    # 4-6位数字
                r"\b[A-Z0-9]{6}\b", # 6位字母数字
            ],
            "chatgpt": [
                r"\b\d{6}\b",      # 6位数字
                r"\b\d{4,6}\b",    # 4-6位数字
                r"\b[A-Z0-9]{6}\b", # 6位字母数字
            ],
            "kiro": [
                r"\b\d{6}\b",      # 6位数字
                r"\b\d{4,6}\b",    # 4-6位数字
                r"\b[A-Z0-9]{6}\b", # 6位字母数字
            ],
            "windsurf": [
                r"\b\d{6}\b",      # 6位数字
                r"\b\d{4,6}\b",    # 4-6位数字
                r"\b[A-Z0-9]{6}\b", # 6位字母数字
            ],
        }
        
        return platform_patterns.get(platform_name, [
            r"\b\d{4,6}\b",      # 默认4-6位数字
            r"\b[A-Z0-9]{4,8}\b", # 字母数字混合
            r"\b\d{3}\b",        # 3位数字
            r"\b\d{8}\b",        # 8位数字
        ])
    
    def _try_get_code(
        self,
        ctx: RegistrationContext,
        provider: str,
        keyword: str,
        pattern: Optional[str],
        timeout: Optional[int],
        success_label: str
    ) -> Optional[str]:
        """尝试获取验证码，返回验证码字符串或None"""
        try:
            # 获取邮箱服务实例
            mailbox = getattr(ctx.platform, "mailbox", None)
            mail_acct = getattr(ctx.identity, "mailbox_account", None)
            
            if not mailbox or not mail_acct:
                return None
            
            # 设置超时时间
            current_timeout = timeout or self.timeout
            
            # 构建参数
            kwargs = {
                "keyword": keyword,
                "timeout": current_timeout,
            }
            before_ids = getattr(getattr(ctx, "identity", None), "before_ids", None)
            if before_ids is not None and _truthy(ctx.extra.get("otp_require_before_ids"), True):
                kwargs["before_ids"] = before_ids
            
            if pattern:
                kwargs["code_pattern"] = pattern
            
            ctx.log(f"[*] 尝试获取验证码 - 服务: {provider}, 关键词: {keyword or '空关键词'}, 模式: {pattern or '无'}")

            # 只输出可排查的信息，不把完整 account_id/session 写进日志。
            ctx.log(
                "[*] 取码参数: "
                f"timeout={kwargs.get('timeout')} "
                f"before_ids={len(kwargs.get('before_ids') or set()) if 'before_ids' in kwargs else '未启用'} "
                f"code_pattern={kwargs.get('code_pattern') or '无'}"
            )
            ctx.log(f"[*] 当前取码邮箱: {getattr(mail_acct, 'email', 'N/A')}")
            
            # 【调试】显示 mailbox 类型信息
            mailbox_class = type(mailbox).__name__
            mailbox_module = type(mailbox).__module__
            has_inner = hasattr(mailbox, 'inner')
            ctx.log(f"[*] 邮箱服务实例: {mailbox_class} ({mailbox_module}), 包装器={has_inner}")
            if has_inner:
                inner_class = type(mailbox.inner).__name__
                ctx.log(f"[*] 实际邮箱服务: {inner_class}")

            # 获取验证码
            code = mailbox.wait_for_code(mail_acct, **kwargs)
            ctx.log(f"🔍 [邮箱增强] 收到验证码: {str(code) if code else '空'}")

            if code:
                # 直接返回验证码，不经过 OTP Guard 验证
                ctx.log(f"{success_label}: {code} (即将返回)")
                return code
            else:
                ctx.log("⚠️ [邮箱增强] 验证码为空，继续尝试兜底策略")

            if keyword and before_ids is not None and _truthy(ctx.extra.get("otp_allow_empty_keyword_fallback", True)):
                fallback_kwargs = dict(kwargs)
                fallback_kwargs["keyword"] = ""
                ctx.log("[*] 关键词未取到验证码，使用发码前快照做空关键词兜底检查")
                code = mailbox.wait_for_code(mail_acct, **fallback_kwargs)
                ctx.log(f"🔍 [邮箱增强] 空关键词兜底收到验证码: {str(code) if code else '空'}")
                if code:
                    ctx.log(f"{success_label}: {code} (空关键词兜底返回)")
                    return code
                
        except Exception as e:
            ctx.log(f"[!] 获取验证码失败 - 服务: {provider}, 关键词: {keyword}, 模式: {pattern}, 错误: {str(e)}")

            before_ids = getattr(getattr(ctx, "identity", None), "before_ids", None)
            if keyword and before_ids is not None and _truthy(ctx.extra.get("otp_allow_empty_keyword_fallback", True)):
                try:
                    fallback_kwargs = {
                        "keyword": "",
                        "timeout": timeout or self.timeout,
                        "before_ids": before_ids,
                    }
                    if pattern:
                        fallback_kwargs["code_pattern"] = pattern
                    ctx.log("[*] 关键词取码异常，使用发码前快照做空关键词兜底检查")
                    code = mailbox.wait_for_code(mail_acct, **fallback_kwargs)
                    ctx.log(f"🔍 [邮箱增强] 空关键词兜底收到验证码: {str(code) if code else '空'}")
                    if code:
                        ctx.log(f"{success_label}: {code} (空关键词兜底返回)")
                        return code
                except Exception as fallback_exc:
                    ctx.log(f"[!] 空关键词兜底获取失败: {fallback_exc}")
            
            # 添加随机延迟避免被限流
            delay = self.retry_delay + random.uniform(0, 2)
            ctx.log(f"[*] 等待 {delay:.1f} 秒后重试...")
            time.sleep(delay)
        
        return None
    
    def create_fallback_mailbox_service(self, ctx: RegistrationContext) -> Optional[Any]:
        """创建备用邮箱服务"""
        available_providers = self.get_available_providers()
        
        for provider in available_providers:
            try:
                provider_config = self.providers[provider]
                
                # 这里可以根据不同的提供商创建不同的邮箱服务实例
                # 由于框架限制，这里只是一个示例
                ctx.log(f"[*] 尝试创建备用邮箱服务: {provider}")
                
                # 实际实现需要根据框架的邮箱服务接口来创建
                # mailbox = create_mailbox_service(provider_config)
                
                return None  # 暂时返回 None，需要根据实际框架实现
                
            except Exception as e:
                ctx.log(f"[!] 创建邮箱服务失败: {provider}, 错误: {str(e)}")
                continue
        
        return None


def create_enhanced_mailbox_manager(config_path: Optional[Path] = None) -> EnhancedMailboxManager:
    """创建增强的邮箱服务管理器"""
    if config_path and config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    else:
        # 默认配置
        config = {
            "email_settings": {
                "timeout": 180,
                "max_attempts": 5,
                "retry_delay": 3,
                "fallback_services": ["gptmail", "tempmail_lol", "moemail"]
            },
            "mailbox_providers": {
                "gptmail": {
                    "api_base": "https://mail.chatgpt.org.uk",
                    "api_key": "",
                    "timeout": 60,
                    "priority": 1
                },
                "tempmail_lol": {
                    "api_base": "https://api.tempmail.lol",
                    "timeout": 60,
                    "priority": 2
                },
                "moemail": {
                    "api_base": "https://api.moemail.net",
                    "timeout": 60,
                    "priority": 3
                }
            }
        }
    
    return EnhancedMailboxManager(config)


def build_enhanced_otp_callback(
    ctx: RegistrationContext,
    *,
    keyword: str = "",
    timeout: Optional[int] = None,
    code_pattern: Optional[str] = None,
    wait_message: str = "等待验证码...",
    success_label: str = "验证码",
    platform_specific: bool = True
) -> Optional[Callable]:
    """构建增强的 OTP 回调函数"""
    # 这里需要从某个地方获取配置
    # 暂时使用默认配置
    manager = create_enhanced_mailbox_manager()
    return manager.create_enhanced_otp_callback(
        ctx,
        keyword=keyword,
        timeout=timeout,
        code_pattern=code_pattern,
        wait_message=wait_message,
        success_label=success_label,
        platform_specific=platform_specific
    )
