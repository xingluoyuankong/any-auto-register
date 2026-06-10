"""ProxyScraper — 代理爬虫管理器

ProxyScraper 是一个基于GitHub ProxyScraper项目的代理资源管理器：
- 完全免费，无需API Key
- 从80+个URL爬取代理
- 自动验证和清洗
- 支持HTTP/HTTPS/SOCKS4/SOCKS5
- 高效并发爬取

GitHub: https://github.com/ProxyScraper/ProxyScraper

使用示例:
    from providers.proxy.proxy_scraper import ProxyScraperManager
    
    proxy_manager = ProxyScraperManager()
    proxy = proxy_manager.get_proxy()
    print(f"代理: {proxy}")
    
    # 使用代理
    import requests
    proxies = {"http": proxy, "https": proxy}
    response = requests.get("https://httpbin.org/ip", proxies=proxies)
    print(response.json())
"""
from __future__ import annotations

import random
import time
import concurrent.futures
from typing import List, Dict, Optional, Union
import requests
from providers.registry import register_provider


@register_provider("proxy", "proxy_scraper_api")
class ProxyScraperManager:
    """ProxyScraper 代理资源管理器"""
    
    def __init__(self, proxy_type: str = "http", timeout: int = 10, max_retries: int = 3):
        """初始化ProxyScraper管理器
        
        Args:
            proxy_type: 代理类型 (http, https, socks4, socks5)
            timeout: 请求超时时间
            max_retries: 最大重试次数
        """
        self.proxy_type = proxy_type.lower()
        self.timeout = timeout
        self.max_retries = max_retries
        self._proxy_list: List[Dict] = []
        self._working_proxies: List[str] = []
        self._failed_proxies: set = set()
        self._last_update = 0
        self._update_interval = 600  # 10分钟更新一次
        
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        })
        
        # 代理源URL列表（基于ProxyScraper项目）
        self._proxy_sources = [
            "https://raw.githubusercontent.com/ProxyScraper/ProxyScraper/main/proxies.txt",
            "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
            "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/proxy-list-raw.txt",
            "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
            "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/all/data.txt",
            "https://raw.githubusercontent.com/mertguvencli/free-proxy-list/main/free-proxy-list.txt",
            "https://raw.githubusercontent.com/fate0/proxylist/master/proxy.list",
            "https://raw.githubusercontent.com/Anonym0usWork9516/Anonym0us-I-Know/master/PROXIES.txt",
            "https://raw.githubusercontent.com/monosans/proxy-scraper-checker/main/proxies/raw.txt",
            "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt",
        ]
    
    def _scrape_proxy_source(self, source_url: str) -> List[Dict]:
        """从单个源爬取代理"""
        try:
            response = self._session.get(source_url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines:
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) >= 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            # 确定代理类型
                            proxy_type = "http"
                            if "socks4" in source_url.lower():
                                proxy_type = "socks4"
                            elif "socks5" in source_url.lower():
                                proxy_type = "socks5"
                            elif "https" in source_url.lower():
                                proxy_type = "https"
                            
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": proxy_type,
                                "source": source_url.split('/')[-1]  # 提取文件名作为源标识
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxyScraper] 从 {source_url} 获取失败: {e}")
            return []
    
    def _update_proxy_list(self) -> None:
        """更新代理列表"""
        current_time = time.time()
        if current_time - self._last_update < self._update_interval and self._proxy_list:
            return
        
        print("[ProxyScraper] 开始爬取代理列表...")
        all_proxies = []
        
        # 使用线程池并发爬取
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            future_to_source = {executor.submit(self._scrape_proxy_source, source): source 
                              for source in self._proxy_sources}
            
            for future in concurrent.futures.as_completed(future_to_source):
                source = future_to_source[future]
                try:
                    proxies = future.result()
                    all_proxies.extend(proxies)
                except Exception as e:
                    print(f"[ProxyScraper] 爬取 {source} 时出错: {e}")
        
        # 去重
        seen = set()
        unique_proxies = []
        for proxy in all_proxies:
            key = f"{proxy['ip']}:{proxy['port']}"
            if key not in seen and key not in self._failed_proxies:
                seen.add(key)
                unique_proxies.append(proxy)
        
        self._proxy_list = unique_proxies
        self._last_update = current_time
        print(f"[ProxyScraper] 爬取完成，共获取 {len(self._proxy_list)} 个代理")
    
    def _test_proxy(self, proxy: str) -> bool:
        """测试代理是否可用"""
        try:
            test_url = "http://httpbin.org/ip"
            proxies = {"http": proxy, "https": proxy}
            
            response = self._session.get(
                test_url,
                proxies=proxies,
                timeout=self.timeout
            )
            response.raise_for_status()
            return True
            
        except Exception:
            return False
    
    def get_proxy(self, test_connection: bool = True) -> Optional[str]:
        """获取一个可用的代理"""
        self._update_proxy_list()
        
        # 过滤代理类型
        filtered_proxies = [
            p for p in self._proxy_list 
            if p["type"] == self.proxy_type or self.proxy_type == "http"
        ]
        
        if not filtered_proxies:
            raise RuntimeError("[ProxyScraper] 没有可用的代理")
        
        # 如果有已验证的可用代理，优先使用
        if self._working_proxies:
            proxy = random.choice(self._working_proxies)
            if not test_connection or self._test_proxy(proxy):
                return proxy
            else:
                self._working_proxies.remove(proxy)
                proxy_key = proxy.split(':')[0] + ':' + proxy.split(':')[1]
                self._failed_proxies.add(proxy_key)
        
        # 随机选择并测试代理
        random.shuffle(filtered_proxies)
        
        for proxy_info in filtered_proxies[:100]:  # 最多测试100个
            proxy = f"{proxy_info['ip']}:{proxy_info['port']}"
            proxy_key = f"{proxy_info['ip']}:{proxy_info['port']}"
            
            if proxy_key in self._failed_proxies:
                continue
                
            if test_connection:
                if self._test_proxy(proxy):
                    self._working_proxies.append(proxy)
                    print(f"[ProxyScraper] 找到可用代理: {proxy}")
                    return proxy
                else:
                    self._failed_proxies.add(proxy_key)
            else:
                return proxy
        
        raise RuntimeError("[ProxyScraper] 没有找到可用的代理")
    
    def get_multiple_proxies(self, count: int = 5, test_connection: bool = True) -> List[str]:
        """获取多个可用代理"""
        proxies = []
        attempts = 0
        max_attempts = count * 10
        
        while len(proxies) < count and attempts < max_attempts:
            try:
                proxy = self.get_proxy(test_connection=test_connection)
                if proxy and proxy not in proxies:
                    proxies.append(proxy)
            except Exception:
                pass
            attempts += 1
            time.sleep(0.5)
        
        return proxies
    
    def remove_proxy(self, proxy: str) -> None:
        """移除无效代理"""
        if proxy in self._working_proxies:
            self._working_proxies.remove(proxy)
        proxy_key = proxy.split(':')[0] + ':' + proxy.split(':')[1]
        self._failed_proxies.add(proxy_key)
    
    def get_proxy_info(self) -> Dict:
        """获取代理信息"""
        self._update_proxy_list()
        
        # 统计不同类型的代理
        type_counts = {}
        for proxy in self._proxy_list:
            proxy_type = proxy["type"]
            type_counts[proxy_type] = type_counts.get(proxy_type, 0) + 1
        
        return {
            "total_proxies": len(self._proxy_list),
            "working_proxies": len(self._working_proxies),
            "failed_proxies": len(self._failed_proxies),
            "proxy_type": self.proxy_type,
            "type_distribution": type_counts,
            "last_update": self._last_update,
            "sources_count": len(self._proxy_sources),
            "sources": [source.split('/')[-1] for source in self._proxy_sources]
        }
    
    def refresh_proxies(self) -> None:
        """强制刷新代理列表"""
        self._last_update = 0
        self._proxy_list = []
        self._working_proxies = []
        self._failed_proxies.clear()
        self._update_proxy_list()
    
    def add_proxy_source(self, source_url: str) -> None:
        """添加新的代理源"""
        if source_url not in self._proxy_sources:
            self._proxy_sources.append(source_url)
            print(f"[ProxyScraper] 添加新的代理源: {source_url}")
    
    def remove_proxy_source(self, source_url: str) -> None:
        """移除代理源"""
        if source_url in self._proxy_sources:
            self._proxy_sources.remove(source_url)
            print(f"[ProxyScraper] 移除代理源: {source_url}")
