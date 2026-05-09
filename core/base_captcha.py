"""验证码解决器基类 — 具体实现已迁移到 providers/captcha/"""
from abc import ABC, abstractmethod


class BaseCaptcha(ABC):
    @abstractmethod
    def solve_turnstile(self, page_url: str, site_key: str) -> str:
        """返回 Turnstile token"""
        ...

    @abstractmethod
    def solve_image(self, image_b64: str) -> str:
        """返回图片验证码文字"""
        ...


# ---------------------------------------------------------------------------
# Lazy re-exports for backward compatibility
# (concrete classes now live under providers/captcha/)
# ---------------------------------------------------------------------------
_LAZY_IMPORTS = {
    "YesCaptcha": "providers.captcha.yescaptcha",
    "TwoCaptcha": "providers.captcha.twocaptcha",
    "ManualCaptcha": "providers.captcha.manual",
    "LocalSolverCaptcha": "providers.captcha.local_solver",
}


def __getattr__(name: str):
    module_path = _LAZY_IMPORTS.get(name)
    if module_path is not None:
        import importlib
        mod = importlib.import_module(module_path)
        return getattr(mod, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _definition_auth_fields(definition) -> list[str]:
    if not definition:
        return []
    return [
        str(field.get("key") or "")
        for field in definition.get_fields()
        if str(field.get("category") or "") == "auth" and str(field.get("key") or "")
    ]


def has_captcha_configured(provider_key: str, extra: dict | None = None) -> bool:
    from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
    from infrastructure.provider_settings_repository import ProviderSettingsRepository

    key = str(provider_key or "").strip()
    if key == "manual":
        return True

    definition = ProviderDefinitionsRepository().get_by_key("captcha", key)
    if not definition or not definition.enabled:
        return False

    merged = ProviderSettingsRepository().resolve_runtime_settings("captcha", key, extra or {})
    auth_fields = _definition_auth_fields(definition)
    if not auth_fields:
        return True
    return any(str(merged.get(field_key, "")).strip() for field_key in auth_fields)


def create_captcha_solver(provider_key: str, extra: dict | None = None) -> BaseCaptcha:
    from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
    from infrastructure.provider_settings_repository import ProviderSettingsRepository
    from providers.captcha.local_solver import LocalSolverCaptcha
    from providers.captcha.manual import ManualCaptcha
    from providers.captcha.twocaptcha import TwoCaptcha
    from providers.captcha.yescaptcha import YesCaptcha
    from providers.captcha.nopecha import NopeCHA

    key = str(provider_key or "").strip().lower()
    if key == "manual":
        return ManualCaptcha()

    definition = ProviderDefinitionsRepository().get_by_key("captcha", key)
    if not definition or not definition.enabled:
        raise RuntimeError(f"验证码 provider 不存在或未启用: {key}")
    merged = ProviderSettingsRepository().resolve_runtime_settings("captcha", key, extra or {})
    driver_type = (definition.driver_type if definition else key).lower()

    if driver_type == "local_solver":
        return LocalSolverCaptcha(str(merged.get("solver_url", "") or ""))
    if driver_type == "yescaptcha_api":
        client_key = str(merged.get("yescaptcha_key", "") or "")
        if not client_key:
            raise RuntimeError("YesCaptcha Key 未配置，无法继续协议注册")
        return YesCaptcha(client_key)
    if key in ("two_captcha", "two_captcha_api"):
        api_key = str(merged.get("two_captcha_api_key") or merged.get("api_key") or "")
        if not api_key:
            raise RuntimeError("2Captcha需要API密钥")
        return TwoCaptchaProvider(api_key=api_key)
    if key in ("ai_captcha_bypass", "ai_captcha_bypass_api"):
        from providers.captcha.ai_captcha_bypass import AiCaptchaBypassProvider
        proxy = str(merged.get("captcha_proxy") or merged.get("proxy") or "") or None
        return AiCaptchaBypassProvider(proxy=proxy)
    if key in ("nopecha_free", "nopecha_free_api"):
        from providers.captcha.nopecha_free import NopechaFreeProvider
        proxy = str(merged.get("captcha_proxy") or merged.get("proxy") or "") or None
        return NopechaFreeProvider(proxy=proxy)
    if key in ("buster_free", "buster_free_api"):
        from providers.captcha.buster_free import BusterFreeProvider
        proxy = str(merged.get("captcha_proxy") or merged.get("proxy") or "") or None
        return BusterFreeProvider(proxy=proxy)
    if key in ("captcha_harvester_free", "captcha_harvester_free_api"):
        from providers.captcha.captcha_harvester_free import CaptchaHarvesterFreeProvider
        proxy = str(merged.get("captcha_proxy") or merged.get("proxy") or "") or None
        return CaptchaHarvesterFreeProvider(proxy=proxy)
    if key in ("image_captcha_solver_free", "image_captcha_solver_free_api"):
        from providers.captcha.image_captcha_solver_free import ImageCaptchaSolverFreeProvider
        proxy = str(merged.get("captcha_proxy") or merged.get("proxy") or "") or None
        return ImageCaptchaSolverFreeProvider(proxy=proxy)
    if driver_type == "nopecha_api":
        api_key = str(merged.get("nopecha_api_key", "") or "")
        if not api_key:
            raise RuntimeError("NopeCHA API Key 未配置")
        proxy = str(merged.get("nopecha_proxy") or merged.get("proxy") or "") or None
        return NopeCHA(api_key=api_key, proxy=proxy)
    if driver_type == "solvecaptcha_api":
        api_key = str(merged.get("solvecaptcha_api_key", "") or "")
        if not api_key:
            raise RuntimeError("SolveCaptcha API Key 未配置")
        proxy = str(merged.get("solvecaptcha_proxy") or merged.get("proxy") or "") or None
        return SolveCaptcha(api_key=api_key, proxy=proxy)
    if driver_type == "capmonster_api":
        api_key = str(merged.get("capmonster_api_key", "") or "")
        if not api_key:
            raise RuntimeError("CapMonster API Key 未配置")
        proxy = str(merged.get("capmonster_proxy") or merged.get("proxy") or "") or None
        return CapMonster(api_key=api_key, proxy=proxy)
    if driver_type == "anti_captcha_api":
        api_key = str(merged.get("anti_captcha_api_key", "") or "")
        if not api_key:
            raise RuntimeError("Anti-Captcha API Key 未配置")
        proxy = str(merged.get("anti_captcha_proxy") or merged.get("proxy") or "") or None
        return AntiCaptcha(api_key=api_key, proxy=proxy)
    if driver_type == "two_captcha_api":
        api_key = str(merged.get("two_captcha_api_key", "") or "")
        if not api_key:
            raise RuntimeError("2Captcha API Key 未配置")
        proxy = str(merged.get("two_captcha_proxy") or merged.get("proxy") or "") or None
        return TwoCaptcha(api_key=api_key, proxy=proxy)
    raise ValueError(f"未知验证码解决器: {provider_key}")
