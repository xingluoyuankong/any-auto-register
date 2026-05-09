"""代理资源基类和工厂函数"""
from abc import ABC, abstractmethod
from typing import Optional, List, Dict


class BaseProxyProvider(ABC):
    """代理提供商基类"""
    
    @abstractmethod
    def get_proxy(self, test_connection: bool = True) -> Optional[str]:
        """获取一个可用的代理"""
        pass
    
    @abstractmethod
    def get_multiple_proxies(self, count: int = 5, test_connection: bool = True) -> List[str]:
        """获取多个可用代理"""
        pass
    
    @abstractmethod
    def remove_proxy(self, proxy: str) -> None:
        """移除无效代理"""
        pass
    
    @abstractmethod
    def get_proxy_info(self) -> Dict:
        """获取代理信息"""
        pass


def create_proxy_provider(provider_key: str, config: dict = None) -> BaseProxyProvider:
    """工厂方法：根据 provider_key 创建对应的代理提供商实例"""
    if config is None:
        config = {}
    
    key = str(provider_key or "").strip().lower()
    
    if key in ("free_proxy_list", "free_proxy_list_api"):
        from providers.proxy.free_proxy_list import FreeProxyList
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return FreeProxyList(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("proxy_rotator", "proxy_rotator_api"):
        from providers.proxy.proxy_rotator import ProxyRotator
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return ProxyRotator(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("free_proxy_scraper", "free_proxy_scraper_api"):
        from providers.proxy.free_proxy_scraper import FreeProxyScraper
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return FreeProxyScraper(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("github_proxy_scraper", "github_proxy_scraper_api"):
        from providers.proxy.github_proxy_scraper import GithubProxyScraper
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return GithubProxyScraper(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("proxifly_proxy", "proxifly_proxy_api"):
        from providers.proxy.proxifly_proxy import ProxiflyProxy
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return ProxiflyProxy(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("proxy_scraper", "proxy_scraper_api"):
        from providers.proxy.proxy_scraper import ProxyScraperManager
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return ProxyScraperManager(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("iplocate_proxy", "iplocate_proxy_api"):
        from providers.proxy.iplocate_proxy import IplocateProxy
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return IplocateProxy(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("thespeedx_proxy", "thespeedx_proxy_api"):
        from providers.proxy.thespeedx_proxy import TheSpeedXProxy
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return TheSpeedXProxy(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("free_proxies_api", "free_proxies_api_api"):
        from providers.proxy.free_proxies_api import FreeProxiesApiProvider
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return FreeProxiesApiProvider(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    if key in ("local_proxy", "local_proxy_api"):
        from providers.proxy.local_proxy import LocalProxyManager
        proxy_type = str(config.get("proxy_type") or "http")
        timeout = int(config.get("proxy_timeout") or 10)
        max_retries = int(config.get("proxy_max_retries") or 3)
        return LocalProxyManager(
            proxy_type=proxy_type,
            timeout=timeout,
            max_retries=max_retries
        )
    
    raise RuntimeError(f"未知的代理服务: {provider_key}")


def has_proxy_configured(provider_key: str, config: dict = None) -> bool:
    """检查代理服务是否已配置"""
    try:
        create_proxy_provider(provider_key, config or {})
        return True
    except Exception:
        return False
