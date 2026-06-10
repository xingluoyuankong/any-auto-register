"""Local Proxy — 本地代理服务

Local Proxy 是一个本地代理服务，用于管理用户手动配置的代理服务器：
- 支持用户手动输入代理
- 支持本地代理服务器
- 支持系统代理设置
- 无需网络请求

使用示例:
    from providers.proxy.local_proxy import LocalProxyProvider
    
    proxy_manager = LocalProxyManager()
    proxy = proxy_manager.get_proxy()
    print(f"代理: {proxy}")
    
    # 使用代理
    import requests
    proxies = {"http": proxy, "https": proxy}
    response = requests.get("https://httpbin.org/ip", proxies=proxies)
    print(response.json())
"""
from __future__ import annotations

import os
import random
from typing import List, Dict, Optional
from providers.registry import register_provider


@register_provider("proxy", "local_proxy_api")
class LocalProxyManager:
    """本地代理资源管理器"""
    
    def __init__(self, proxy_type: str = "http", timeout: int = 10, max_retries: int = 3):
        """初始化本地代理管理器
        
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
        
        # 初始化本地代理列表
        self._init_local_proxies()
    
    def _init_local_proxies(self) -> None:
        """初始化本地代理列表"""
        # 从环境变量读取代理
        proxy_env_vars = [
            'HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy',
            'ALL_PROXY', 'all_proxy'
        ]
        
        for env_var in proxy_env_vars:
            proxy = os.environ.get(env_var)
            if proxy:
                self._proxy_list.append({
                    "ip": proxy,
                    "port": None,
                    "type": self.proxy_type,
                    "source": "environment",
                    "full_url": proxy
                })
        
        # 从本地代理文件读取
        proxy_files = [
            "proxies.txt",
            "local_proxies.txt", 
            "proxy_list.txt"
        ]
        
        for filename in proxy_files:
            if os.path.exists(filename):
                try:
                    with open(filename, 'r', encoding='utf-8') as f:
                        for line in f:
                            line = line.strip()
                            if line and not line.startswith('#'):
                                if ':' in line:
                                    parts = line.split(':')
                                    if len(parts) >= 2:
                                        ip = parts[0].strip()
                                        port = parts[1].strip()
                                        if port.isdigit():
                                            self._proxy_list.append({
                                                "ip": ip,
                                                "port": int(port),
                                                "type": self.proxy_type,
                                                "source": filename
                                            })
                                elif line.startswith(('http://', 'https://', 'socks4://', 'socks5://')):
                                    self._proxy_list.append({
                                        "ip": line,
                                        "port": None,
                                        "type": self.proxy_type,
                                        "source": filename,
                                        "full_url": line
                                    })
                except Exception:
                    continue
        
        # 去重
        seen = set()
        unique_proxies = []
        for proxy in self._proxy_list:
            key = proxy["ip"]
            if key not in seen:
                seen.add(key)
                unique_proxies.append(proxy)
        
        self._proxy_list = unique_proxies
        print(f"[LocalProxy] 初始化完成，共找到 {len(self._proxy_list)} 个本地代理")
    
    def _test_proxy(self, proxy: str) -> bool:
        """测试代理是否可用"""
        try:
            import requests
            test_url = "http://httpbin.org/ip"
            
            if proxy.startswith(('http://', 'https://', 'socks4://', 'socks5://')):
                proxies = {"http": proxy, "https": proxy}
            else:
                proxies = {"http": f"http://{proxy}", "https": f"http://{proxy}"}
            
            response = requests.get(
                test_url,
                proxies=proxies,
                timeout=self.timeout
            )
            response.raise_for_status()
            return True
            
        except Exception:
            return False
    
    def get_proxy(self, test_connection: bool = False) -> Optional[str]:
        """获取一个可用的代理"""
        if not self._proxy_list:
            print("[LocalProxy] 没有配置本地代理")
            return None
        
        # 过滤代理类型
        filtered_proxies = [
            p for p in self._proxy_list 
            if p["type"] == self.proxy_type or self.proxy_type == "http"
        ]
        
        if not filtered_proxies:
            print(f"[LocalProxy] 没有找到类型为 {self.proxy_type} 的代理")
            return None
        
        # 如果有已验证的可用代理，优先使用
        if self._working_proxies:
            proxy = random.choice(self._working_proxies)
            if not test_connection or self._test_proxy(proxy):
                return proxy
            else:
                self._working_proxies.remove(proxy)
                proxy_key = proxy.split(':')[0] + ':' + proxy.split(':')[1] if ':' in proxy else proxy
                self._failed_proxies.add(proxy_key)
        
        # 随机选择并测试代理
        random.shuffle(filtered_proxies)
        
        for proxy_info in filtered_proxies:
            if proxy_info.get("full_url"):
                proxy = proxy_info["full_url"]
            else:
                proxy = f"{proxy_info['ip']}:{proxy_info['port']}" if proxy_info['port'] else proxy_info['ip']
            
            proxy_key = proxy_info['ip']
            
            if proxy_key in self._failed_proxies:
                continue
                
            if test_connection:
                if self._test_proxy(proxy):
                    self._working_proxies.append(proxy)
                    print(f"[LocalProxy] 找到可用代理: {proxy}")
                    return proxy
                else:
                    self._failed_proxies.add(proxy_key)
            else:
                return proxy
        
        if not test_connection:
            # 如果不测试连接，返回第一个可用代理
            proxy_info = filtered_proxies[0]
            if proxy_info.get("full_url"):
                return proxy_info["full_url"]
            else:
                return f"{proxy_info['ip']}:{proxy_info['port']}" if proxy_info['port'] else proxy_info['ip']
        
        print("[LocalProxy] 没有找到可用的代理")
        return None
    
    def get_multiple_proxies(self, count: int = 5, test_connection: bool = False) -> List[str]:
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
        
        return proxies
    
    def remove_proxy(self, proxy: str) -> None:
        """移除无效代理"""
        if proxy in self._working_proxies:
            self._working_proxies.remove(proxy)
        proxy_key = proxy.split(':')[0] + ':' + proxy.split(':')[1] if ':' in proxy else proxy
        self._failed_proxies.add(proxy_key)
    
    def get_proxy_info(self) -> Dict:
        """获取代理信息"""
        # 统计不同类型的代理
        type_counts = {}
        source_counts = {}
        
        for proxy in self._proxy_list:
            proxy_type = proxy["type"]
            source = proxy["source"]
            
            type_counts[proxy_type] = type_counts.get(proxy_type, 0) + 1
            source_counts[source] = source_counts.get(source, 0) + 1
        
        return {
            "total_proxies": len(self._proxy_list),
            "working_proxies": len(self._working_proxies),
            "failed_proxies": len(self._failed_proxies),
            "proxy_type": self.proxy_type,
            "type_distribution": type_counts,
            "source_distribution": source_counts,
            "sources": list(source_counts.keys()),
            "is_local": True
        }
    
    def refresh_proxies(self) -> None:
        """刷新代理列表"""
        self._proxy_list = []
        self._working_proxies = []
        self._failed_proxies.clear()
        self._init_local_proxies()
    
    def add_proxy(self, proxy: str) -> None:
        """手动添加代理"""
        if proxy.startswith(('http://', 'https://', 'socks4://', 'socks5://')):
            self._proxy_list.append({
                "ip": proxy,
                "port": None,
                "type": self.proxy_type,
                "source": "manual",
                "full_url": proxy
            })
        elif ':' in proxy:
            parts = proxy.split(':')
            if len(parts) >= 2:
                ip = parts[0].strip()
                port = parts[1].strip()
                if port.isdigit():
                    self._proxy_list.append({
                        "ip": ip,
                        "port": int(port),
                        "type": self.proxy_type,
                        "source": "manual"
                    })
        
        print(f"[LocalProxy] 手动添加代理: {proxy}")
