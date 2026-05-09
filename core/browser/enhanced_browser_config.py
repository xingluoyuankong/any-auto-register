"""
增强的浏览器配置 - 适用于所有平台
集成 Cloudflare 绕过、反检测、邮箱服务强化等功能
"""

import os
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any

from .cloudflare_bypass import CloudflareBypassExtension


class EnhancedBrowserConfig:
    """增强的浏览器配置类"""
    
    def __init__(self, cache_dir: Path, platform_name: str = "default"):
        self.cache_dir = cache_dir
        self.platform_name = platform_name
        self.cloudflare_bypass = CloudflareBypassExtension(cache_dir)
        
    def get_enhanced_options(self, base_options, **kwargs) -> Any:
        """获取增强的浏览器选项"""
        # 1. 添加基础反检测参数
        self._add_anti_detection_params(base_options)
        
        # 2. 添加 Cloudflare 绕过扩展
        self._add_cloudflare_bypass(base_options)
        
        # 3. 添加平台特定配置
        self._add_platform_specific_config(base_options)
        
        # 4. 添加代理配置
        self._add_proxy_config(base_options, kwargs.get('proxy'))
        
        # 5. 添加用户数据目录
        self._add_user_data_dir(base_options)
        
        return base_options
    
    def _add_anti_detection_params(self, options) -> None:
        """添加反检测参数 - 逐步添加，避免一刀切"""
        import random
        
        # 核心反检测参数（必需）
        core_args = [
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-software-rasterizer",
        ]
        
        # 可选反检测参数（根据平台添加）
        optional_args = [
            "--disable-background-networking",
            "--disable-default-apps",
            "--disable-renderer-backgrounding",
            "--disable-popup-blocking",
            "--disable-ipc-flooding-protection",
            "--disable-background-timer-throttling",
            "--disable-client-side-phishing-detection",
            "--disable-sync",
            "--disable-translate",
            "--hide-scrollbars",
            "--mute-audio",
            "--no-first-run",
            "--safebrowsing-disable-auto-update",
            "--password-store=basic",
            "--use-mock-keychain",
        ]
        
        # 获取扩展路径（如果可用）
        extension_path = None
        try:
            if self.cloudflare_bypass.is_available():
                extension_path = self.cloudflare_bypass.get_extension_path()
        except Exception:
            pass
        
        # 先添加核心参数
        for arg in core_args:
            try:
                options.set_argument(arg)
            except Exception as e:
                print(f"[!] 参数 {arg} 添加失败: {e}")
        
        # 根据平台选择性添加可选参数
        platform_optional_args = {
            "grok": [
                "--disable-web-security",
                "--disable-features=VizDisplayCompositor",
                "--disable-features=TranslateUI,BlinkGenPropertyTrees",
                "--enable-automation",
            ],
            "cursor": [
                "--disable-web-security",
                "--disable-features=VizDisplayCompositor",
                "--enable-automation",
            ],
            "chatgpt": [
                "--disable-web-security",
                "--enable-automation",
            ],
            "kiro": [
                "--enable-automation",
            ],
            "windsurf": [
                "--enable-automation",
            ],
        }
        
        # 如果有扩展路径，添加扩展相关参数
        if extension_path:
            try:
                options.set_argument(f"--disable-extensions-except={extension_path}")
            except Exception as e:
                print(f"[!] 扩展参数设置失败: {e}")
        
        # 添加平台特定参数
        platform_args = platform_optional_args.get(self.platform_name, [])
        for arg in platform_args + optional_args:
            try:
                options.set_argument(arg)
            except Exception as e:
                print(f"[!] 可选参数 {arg} 添加失败: {e}")
        
        # 设置用户代理（平台特定）
        user_agents = {
            "grok": [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            ],
            "cursor": [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            ],
            "default": [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            ],
        }
        
        ua_list = user_agents.get(self.platform_name, user_agents["default"])
        try:
            options.set_user_agent(random.choice(ua_list))
        except Exception as e:
            print(f"[!] 用户代理设置失败: {e}")
        
        # 设置视口大小
        viewport_sizes = {
            "grok": [(1920, 1080), (1366, 768)],
            "cursor": [(1920, 1080), (1440, 900)],
            "default": [(1920, 1080), (1366, 768)],
        }
        
        size_list = viewport_sizes.get(self.platform_name, viewport_sizes["default"])
        width, height = random.choice(size_list)
        try:
            options.set_argument(f"--window-size={width},{height}")
        except Exception as e:
            print(f"[!] 窗口大小设置失败: {e}")
        
        # 设置超时 - DrissionPage 的 set_timeouts 只接受 base 参数
        try:
            options.set_timeouts(base=1)
        except Exception as e:
            print(f"[!] 超时设置失败: {e}")
    
    def _add_cloudflare_bypass(self, options) -> None:
        """添加 Cloudflare 绕过扩展"""
        if self.cloudflare_bypass.is_available():
            options.add_extension(self.cloudflare_bypass.get_extension_path())
            print(f"[*] 已加载 Cloudflare 绕过扩展: {self.cloudflare_bypass.get_extension_path()}")
    
    def _add_platform_specific_config(self, options) -> None:
        """添加平台特定配置"""
        platform_configs = {
            "grok": {
                "extra_args": [
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=TranslateUI",
                ],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
            "cursor": {
                "extra_args": [
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=TranslateUI",
                ],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
            "chatgpt": {
                "extra_args": [
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=TranslateUI",
                ],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
            "kiro": {
                "extra_args": [
                    "--disable-blink-features=AutomationControlled",
                ],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
            "windsurf": {
                "extra_args": [
                    "--disable-blink-features=AutomationControlled",
                ],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
        }
        
        config = platform_configs.get(self.platform_name, {})
        
        # 添加平台特定参数
        for arg in config.get("extra_args", []):
            options.set_argument(arg)
        
        # 设置平台特定用户代理
        if config.get("user_agent"):
            options.set_user_agent(config["user_agent"])
    
    def _add_proxy_config(self, options, proxy: Optional[str]) -> None:
        """添加代理配置"""
        if proxy:
            options.set_proxy(proxy)
            print(f"[*] 已配置代理: {proxy}")
    
    def _add_user_data_dir(self, options) -> None:
        """添加用户数据目录"""
        # 创建临时用户数据目录
        temp_dir = tempfile.mkdtemp(
            prefix=f"enhanced_browser_{self.platform_name}_",
            dir=str(self.cache_dir)
        )
        options.set_user_data_path(temp_dir)
        print(f"[*] 用户数据目录: {temp_dir}")


def create_enhanced_browser_options(
    base_options,
    cache_dir: Path,
    platform_name: str = "default",
    proxy: Optional[str] = None,
    **kwargs
) -> Any:
    """创建增强的浏览器选项"""
    enhancer = EnhancedBrowserConfig(cache_dir, platform_name)
    return enhancer.get_enhanced_options(base_options, proxy=proxy, **kwargs)


# 兼容不同浏览器类型的函数
def enhance_camoufox_options(camoufox_options, cache_dir: Path, platform_name: str = "default", **kwargs):
    """增强 Camoufox 选项"""
    enhancer = EnhancedBrowserConfig(cache_dir, platform_name)
    
    # Camoufox 特定的配置
    if hasattr(camoufox_options, 'add_argument'):
        # 添加反检测参数
        anti_detection_args = [
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-software-rasterizer",
            "--disable-background-networking",
            "--disable-default-apps",
            "--disable-renderer-backgrounding",
            "--disable-popup-blocking",
            "--disable-web-security",
            "--disable-features=VizDisplayCompositor",
            "--disable-ipc-flooding-protection",
        ]
        
        for arg in anti_detection_args:
            camoufox_options.add_argument(arg)
        
        # 添加代理
        if kwargs.get('proxy'):
            camoufox_options.add_proxy(kwargs['proxy'])
    
    return camoufox_options


def enhance_drissionpage_options(drission_options, cache_dir: Path, platform_name: str = "default", **kwargs):
    """增强 DrissionPage 选项"""
    enhancer = EnhancedBrowserConfig(cache_dir, platform_name)
    return enhancer.get_enhanced_options(drission_options, **kwargs)
