"""Proxy Rotator — 免费代理轮换管理器

Proxy Rotator 是一个免费的代理轮换管理器：
- 完全免费，无需API Key
- 自动从多个源获取代理
- 智能轮换和故障转移
- 支持多种代理类型
- 自动健康检查

数据源:
- free-proxy-list.net
- proxyscan.io
- github.com/TheSpeedX/PROXY-List
- github.com/clarketm/proxy-list

使用示例:
    from providers.proxy.proxy_rotator import ProxyRotator
    
    proxy_manager = ProxyRotator()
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


@register_provider("proxy", "proxy_rotator_api")
class ProxyRotator:
    """免费代理轮换管理器"""
    
    def __init__(self, proxy_type: str = "http", timeout: int = 10, max_retries: int = 3):
        """初始化代理轮换管理器
        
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
    
    def _fetch_from_free_proxy_list_net(self) -> List[Dict]:
        """从 free-proxy-list.net 获取代理列表"""
        try:
            url = "https://www.free-proxy-list.net/"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            # 简单的IP:PORT格式解析
            import re
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, response.text)
            
            for ip, port in matches[:100]:  # 限制数量
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "http",
                    "source": "free-proxy-list.net"
                })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxyRotator] 从 free-proxy-list.net 获取失败: {e}")
            return []
    
    def _fetch_from_proxyscan(self) -> List[Dict]:
        """从 proxyscan.io 获取代理列表"""
        try:
            url = "https://www.proxyscan.io/api/proxy?last_check=3800&country=fr,us&uptime=50&ping=100&limit=100&type=http,socks4,socks5"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            data = response.json()
            
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        proxies.append({
                            "ip": item.get("Ip", ""),
                            "port": int(item.get("Port", 0)),
                            "type": item.get("Type", "http").lower(),
                            "source": "proxyscan.io"
                        })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxyRotator] 从 proxyscan.io 获取失败: {e}")
            return []
    
    def _fetch_from_github_speedx(self) -> List[Dict]:
        """从 GitHub TheSpeedX/PROXY-List 获取代理列表"""
        try:
            url = "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:100]:  # 限制数量
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) == 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "http",
                                "source": "github/TheSpeedX"
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxyRotator] 从 GitHub TheSpeedX 获取失败: {e}")
            return []
    
    def _fetch_from_github_clarketm(self) -> List[Dict]:
        """从 GitHub clarketm/proxy-list 获取代理列表"""
        try:
            url = "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:100]:  # 限制数量
                line = line.strip()
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) == 2:
                        ip = parts[0].strip()
                        port = parts[1].strip()
                        if port.isdigit():
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "http",
                                "source": "github/clarketm"
                            })
            
            return proxies
            
        except Exception as e:
            print(f"[ProxyRotator] 从 GitHub clarketm 获取失败: {e}")
            return []
    
    def _update_proxy_list(self) -> None:
        """更新代理列表"""
        current_time = time.time()
        if current_time - self._last_update < self._update_interval and self._proxy_list:
            return
        
        print("[ProxyRotator] 更新代理列表...")
        all_proxies = []
        
        # 从多个源获取代理
        all_proxies.extend(self._fetch_from_free_proxy_list_net())
        all_proxies.extend(self._fetch_from_proxyscan())
        all_proxies.extend(self._fetch_from_github_speedx())
        all_proxies.extend(self._fetch_from_github_clarketm())
        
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
        print(f"[ProxyRotator] 更新完成，共获取 {len(self._proxy_list)} 个代理")
    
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
            raise RuntimeError("[ProxyRotator] 没有可用的代理")
        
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
                    print(f"[ProxyRotator] 找到可用代理: {proxy}")
                    return proxy
                else:
                    self._failed_proxies.add(proxy_key)
            else:
                return proxy
        
        raise RuntimeError("[ProxyRotator] 没有找到可用的代理")
    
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
                "free-proxy-list.net",
                "proxyscan.io",
                "github.com/TheSpeedX/PROXY-List",
                "github.com/clarketm/proxy-list"
            ]
        }
    
    def refresh_proxies(self) -> None:
        """强制刷新代理列表"""
        self._last_update = 0
        self._proxy_list = []
        self._working_proxies = []
        self._failed_proxies.clear()
        self._update_proxy_list()
