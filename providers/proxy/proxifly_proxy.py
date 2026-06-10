"""Proxifly Proxy — Proxifly免费代理资源管理器

Proxifly Proxy 是一个基于Proxifly GitHub仓库的免费代理资源管理器：
- 完全免费，无需API Key
- 从Proxifly官方仓库获取代理
- 自动验证和清洗
- 支持HTTP/HTTPS/SOCKS4/SOCKS5
- 实时健康检查

数据源:
- github.com/proxifly/free-proxy-list

使用示例:
    from providers.proxy.proxifly_proxy import ProxiflyProxy
    
    proxy_manager = ProxiflyProxy()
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
from typing import List, Dict, Optional, Union
import requests
from providers.registry import register_provider


@register_provider("proxy", "proxifly_proxy_api")
class ProxiflyProxy:
    """Proxifly免费代理资源管理器"""
    
    def __init__(self, proxy_type: str = "http", timeout: int = 10, max_retries: int = 3):
        """初始化Proxifly代理管理器
        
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
        self._update_interval = 300  # 5分钟更新一次
        
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        })
    
    def _fetch_from_proxifly_all(self) -> List[Dict]:
        """从 proxifly/free-proxy-list 获取所有代理"""
        try:
            url = "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/all/data.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:500]:  # 限制数量
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) >= 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "http",
                                "source": "proxifly/all"
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxiflyProxy] 从 proxifly/all 获取失败: {e}")
            return []
    
    def _fetch_from_proxifly_http(self) -> List[Dict]:
        """从 proxifly/free-proxy-list 获取HTTP代理"""
        try:
            url = "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:300]:  # 限制数量
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) >= 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "http",
                                "source": "proxifly/http"
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxiflyProxy] 从 proxifly/http 获取失败: {e}")
            return []
    
    def _fetch_from_proxifly_https(self) -> List[Dict]:
        """从 proxifly/free-proxy-list 获取HTTPS代理"""
        try:
            url = "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/https/data.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:300]:  # 限制数量
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) >= 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "https",
                                "source": "proxifly/https"
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxiflyProxy] 从 proxifly/https 获取失败: {e}")
            return []
    
    def _fetch_from_proxifly_socks4(self) -> List[Dict]:
        """从 proxifly/free-proxy-list 获取SOCKS4代理"""
        try:
            url = "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks4/data.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:300]:  # 限制数量
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) >= 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "socks4",
                                "source": "proxifly/socks4"
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxiflyProxy] 从 proxifly/socks4 获取失败: {e}")
            return []
    
    def _fetch_from_proxifly_socks5(self) -> List[Dict]:
        """从 proxifly/free-proxy-list 获取SOCKS5代理"""
        try:
            url = "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks5/data.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:300]:  # 限制数量
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) >= 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "socks5",
                                "source": "proxifly/socks5"
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxiflyProxy] 从 proxifly/socks5 获取失败: {e}")
            return []
    
    def _update_proxy_list(self) -> None:
        """更新代理列表"""
        current_time = time.time()
        if current_time - self._last_update < self._update_interval and self._proxy_list:
            return
        
        print("[ProxiflyProxy] 更新代理列表...")
        all_proxies = []
        
        # 从Proxifly不同协议源获取代理
        all_proxies.extend(self._fetch_from_proxifly_all())
        all_proxies.extend(self._fetch_from_proxifly_http())
        all_proxies.extend(self._fetch_from_proxifly_https())
        all_proxies.extend(self._fetch_from_proxifly_socks4())
        all_proxies.extend(self._fetch_from_proxifly_socks5())
        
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
        print(f"[ProxiflyProxy] 更新完成，共获取 {len(self._proxy_list)} 个代理")
    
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
            raise RuntimeError("[ProxiflyProxy] 没有可用的代理")
        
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
        
        for proxy_info in filtered_proxies[:50]:  # 最多测试50个
            proxy = f"{proxy_info['ip']}:{proxy_info['port']}"
            proxy_key = f"{proxy_info['ip']}:{proxy_info['port']}"
            
            if proxy_key in self._failed_proxies:
                continue
                
            if test_connection:
                if self._test_proxy(proxy):
                    self._working_proxies.append(proxy)
                    print(f"[ProxiflyProxy] 找到可用代理: {proxy}")
                    return proxy
                else:
                    self._failed_proxies.add(proxy_key)
            else:
                return proxy
        
        raise RuntimeError("[ProxiflyProxy] 没有找到可用的代理")
    
    def get_multiple_proxies(self, count: int = 5, test_connection: bool = True) -> List[str]:
        """获取多个可用代理"""
        proxies = []
        attempts = 0
        max_attempts = count * 5
        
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
        return {
            "total_proxies": len(self._proxy_list),
            "working_proxies": len(self._working_proxies),
            "failed_proxies": len(self._failed_proxies),
            "proxy_type": self.proxy_type,
            "last_update": self._last_update,
            "sources": [
                "github.com/proxifly/free-proxy-list/all",
                "github.com/proxifly/free-proxy-list/http",
                "github.com/proxifly/free-proxy-list/https",
                "github.com/proxifly/free-proxy-list/socks4",
                "github.com/proxifly/free-proxy-list/socks5"
            ]
        }
    
    def refresh_proxies(self) -> None:
        """强制刷新代理列表"""
        self._last_update = 0
        self._proxy_list = []
        self._working_proxies = []
        self._failed_proxies.clear()
        self._update_proxy_list()
