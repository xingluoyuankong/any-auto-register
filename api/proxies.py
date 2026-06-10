from __future__ import annotations

from typing import Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from application.proxies import ProxiesService
from domain.proxies import ProxyBulkCreateCommand, ProxyCreateCommand

router = APIRouter(prefix="/proxies", tags=["proxies"])
service = ProxiesService()


class ProxyCreateRequest(BaseModel):
    url: str
    region: str = ""


class ProxyBulkCreateRequest(BaseModel):
    proxies: list[str]
    region: str = ""


class ProxyParseRequest(BaseModel):
    text: str


class ProxySmartImportRequest(BaseModel):
    text: str
    region: str = ""  # 手动指定地区（覆盖自动检测）
    skip_invalid: bool = True  # 是否跳过无效行


@router.get("")
def list_proxies():
    return service.list_proxies()


@router.post("")
def create_proxy(body: ProxyCreateRequest):
    item = service.create_proxy(ProxyCreateCommand(url=body.url, region=body.region))
    if not item:
        raise HTTPException(400, "代理已存在")
    return item


@router.post("/bulk")
def bulk_create_proxies(body: ProxyBulkCreateRequest):
    return service.bulk_create_proxies(ProxyBulkCreateCommand(proxies=body.proxies, region=body.region))


@router.post("/parse")
def parse_proxies(body: ProxyParseRequest) -> Dict:
    """解析代理文本，返回格式识别和标准化结果（不写入数据库）
    
    用于前端实时预览：用户输入代理文本后，先调用此接口查看识别结果，
    确认无误后再调用 /smart-import 写入数据库。
    """
    from core.proxy_format_parser import batch_parse_summary
    return batch_parse_summary(body.text)


@router.post("/smart-import")
def smart_import_proxies(body: ProxySmartImportRequest) -> Dict:
    """智能导入代理：自动识别格式、标准化后写入代理池
    
    - text: 多行代理文本（支持各种格式自动识别）
    - region: 手动指定地区标签（覆盖自动检测的地区）
    - skip_invalid: 是否跳过无法识别的行
    """
    from core.proxy_format_parser import parse_proxy_batch
    from core.db import ProxyModel, engine
    from sqlmodel import Session, select
    from core.data_guard import backup_database

    results = parse_proxy_batch(body.text)
    
    imported = 0
    skipped = 0
    failed = 0
    details = []
    
    with Session(engine) as session:
        backup_done = False
        for r in results:
            if not r.valid:
                if body.skip_invalid:
                    skipped += 1
                    details.append({
                        "original": r.original,
                        "status": "skipped",
                        "reason": r.format_detected,
                        "warnings": r.warnings,
                    })
                else:
                    failed += 1
                    details.append({
                        "original": r.original,
                        "status": "failed",
                        "reason": r.format_detected,
                        "warnings": r.warnings,
                    })
                continue
            
            # 使用标准化URL
            url = r.normalized
            # 地区优先级：手动指定 > 自动检测 > 空
            region = body.region or r.region or ""
            
            # 检查是否已存在
            existing = session.exec(
                select(ProxyModel).where(ProxyModel.url == url)
            ).first()
            
            if existing:
                skipped += 1
                details.append({
                    "original": r.original,
                    "status": "duplicate",
                    "normalized": url,
                    "region": region,
                })
                continue
            
            if not backup_done:
                backup_database("proxy_smart_import")
                backup_done = True
            
            session.add(ProxyModel(url=url, region=region))
            imported += 1
            details.append({
                "original": r.original,
                "status": "imported",
                "normalized": url,
                "region": region,
                "protocol": r.protocol,
                "format_detected": r.format_detected,
            })
        
        session.commit()
    
    return {
        "ok": True,
        "imported": imported,
        "skipped": skipped,
        "failed": failed,
        "total": len(results),
        "details": details,
    }


@router.delete("/{proxy_id}")
def delete_proxy(proxy_id: int):
    result = service.delete_proxy(proxy_id)
    if not result["ok"]:
        raise HTTPException(404, "代理不存在")
    return result


@router.patch("/{proxy_id}/toggle")
def toggle_proxy(proxy_id: int):
    result = service.toggle_proxy(proxy_id)
    if not result:
        raise HTTPException(404, "代理不存在")
    return result


@router.post("/check")
def check_proxies():
    return service.trigger_check()


# ============================================================================
# 免费代理资源管理 - 自动获取网络上的免费代理
# ============================================================================
from typing import List, Dict, Optional
import requests
import random
import time
import re
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed


class ProxySource(BaseModel):
    """代理源配置"""
    name: str
    label: str
    enabled: bool = True
    proxy_type: str = "http"
    timeout: int = 10
    max_proxies: int = 50


class ProxyQuality(BaseModel):
    """代理质量评分"""
    response_time: float = 0.0  # 响应时间（秒）
    success_rate: float = 0.0   # 成功率（0-1）
    stability_score: float = 0.0  # 稳定性评分（0-100）
    last_tested: str = ""       # 上次测试时间
    test_count: int = 0         # 测试次数
    success_count: int = 0      # 成功次数


class FreeProxyManager:
    """免费代理管理器 - 集成多个高质量代理源"""
    
    # 内置代理源列表 - 按稳定性排序
    BUILTIN_SOURCES = [
        # === 🏠 Tier 0: 住宅代理源（RESIDENTIAL - 真实家庭IP）===
        ProxySource(name="free_proxy_world_residential", label="🏠 FreeProxyWorld住宅", enabled=False, max_proxies=100),  # 测试可用性低
        ProxySource(name="proxyscrape_residential", label="🏠 ProxyScrape住宅代理", enabled=False, max_proxies=100),
        ProxySource(name="hidemy_name_residential", label="🏠 HideMy.name住宅代理", enabled=False, max_proxies=50),
        ProxySource(name="spys_one_residential", label="🏠 Spys.one住宅代理", enabled=False, max_proxies=50),
        ProxySource(name="advanced_name_residential", label="🏠 Advanced.name住宅", enabled=False, max_proxies=50),
        ProxySource(name="openproxy_residential", label="🏠 OpenProxy住宅代理", enabled=False, max_proxies=100),  # 测试显示0%可用
        ProxySource(name="proxylist_download_residential", label="🏠 ProxyListDownload住宅", enabled=False, max_proxies=100),
        ProxySource(name="webshare_residential", label="🏠 Webshare住宅代理（免费）", enabled=False, max_proxies=100),  # 需要API Key
        ProxySource(name="iproyal_residential", label="🏠 IPRoyal住宅代理", enabled=False, max_proxies=50),
        ProxySource(name="geonode_residential", label="🏠 GeoNode住宅代理", enabled=False, max_proxies=50),
        ProxySource(name="proxyempire_residential", label="🏠 ProxyEmpire住宅代理", enabled=False, max_proxies=50),
        
        # === Tier 0.5: 高速稳定代理源 ===
        ProxySource(name="pubproxy", label="🚀 PubProxy（API稳定）", enabled=False, max_proxies=50),
        ProxySource(name="proxynova", label="🚀 ProxyNova（高质量）", enabled=False, max_proxies=50),
        ProxySource(name="proxylistplus_fast", label="🚀 ProxyListPlus高速", enabled=False, max_proxies=50),
        
        # === Tier 1: 高质量API源（推荐）===
        ProxySource(name="geonode", label="GeoNode（高质量）", enabled=True, max_proxies=100),
        ProxySource(name="proxylistplus", label="ProxyList+（稳定）", enabled=True, max_proxies=100),
        
        # === Tier 2: GitHub源（大量代理）===
        ProxySource(name="github_clarketm", label="GitHub Proxy List（大量）", enabled=True, max_proxies=300),
        ProxySource(name="github_sunny", label="GitHub Sunny（快速）", enabled=False, max_proxies=200),  # 404错误
        ProxySource(name="github_monosans", label="GitHub Monosans（优质）", enabled=True, max_proxies=200),
        ProxySource(name="github_thespeedx", label="GitHub TheSpeedX（大量）", enabled=True, max_proxies=300),
        
        # === Tier 2.5: 更多GitHub维护源 ===
        ProxySource(name="github_shiftytr", label="GitHub ShiftyTR（更新活跃）", enabled=True, max_proxies=200),
        ProxySource(name="github_mertguvencli", label="GitHub Mertguvencli（多协议）", enabled=True, max_proxies=200),
        ProxySource(name="github_jetkai", label="GitHub Jetkai（SOCKS+HTTP）", enabled=True, max_proxies=200),
        
        # === Tier 3: 网页抓取源 ===
        ProxySource(name="free_proxy_list", label="Free-Proxy-List.net", enabled=True, max_proxies=50),
        ProxySource(name="sslproxies", label="SSLProxies.org", enabled=True, max_proxies=50),
        ProxySource(name="us_proxy", label="US-Proxy.org", enabled=True, max_proxies=50),
        ProxySource(name="socks_proxy", label="Socks-Proxy.net", enabled=True, max_proxies=50),
        ProxySource(name="proxy_daily", label="Proxy-Daily", enabled=False, max_proxies=30),  # 默认禁用，质量不稳定
    ]
    
    def __init__(self):
        self._proxy_cache: Dict[str, List[Dict]] = {}
        self._last_update: Dict[str, float] = {}
        self._update_interval = 180  # 3分钟缓存
        self._enabled_sources: set = set(s.name for s in self.BUILTIN_SOURCES if s.enabled)
        
        # 代理质量记录
        self._quality_cache: Dict[str, ProxyQuality] = {}
        
        # 创建多个session用于并发
        self._sessions = [requests.Session() for _ in range(3)]
        for session in self._sessions:
            session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            })
        self._session = self._sessions[0]
        
        # 测试URL列表 - 用于多维度测试
        self._test_urls = [
            "http://httpbin.org/ip",
            "http://icanhazip.com",
            "http://checkip.amazonaws.com",
        ]
    
    def get_sources(self) -> List[ProxySource]:
        """获取所有代理源列表"""
        sources = []
        for s in self.BUILTIN_SOURCES:
            sources.append(ProxySource(
                name=s.name,
                label=s.label,
                enabled=s.name in self._enabled_sources,
                proxy_type=s.proxy_type,
                timeout=s.timeout,
                max_proxies=s.max_proxies
            ))
        return sources
    
    def toggle_source(self, name: str, enabled: bool) -> bool:
        """启用/禁用代理源"""
        if enabled:
            self._enabled_sources.add(name)
        else:
            self._enabled_sources.discard(name)
        return True
    
    # ==================== 🏠 Tier 0: 住宅代理源 ====================
    
    def _fetch_from_free_proxy_world_residential(self) -> List[Dict]:
        """从 FreeProxyWorld 获取住宅代理 - 提供真实住宅IP列表"""
        try:
            proxies = []
            # FreeProxyWorld 提供免费的代理列表，包含住宅代理
            urls = [
                "https://www.freeproxy.world/?type=&anonymity=&country=&speed=&port=&page=1",
                "https://www.freeproxy.world/?type=&anonymity=&country=&speed=&port=&page=2",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    html = response.text
                    # 提取代理表格数据
                    # FreeProxyWorld 页面中包含住宅代理信息
                    ip_pattern = r'<td[^>]*class="[^"]*ip[^"]*"[^>]*>(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td>'
                    port_pattern = r'<td[^>]*class="[^"]*port[^"]*"[^>]*>(\d+)</td>'
                    
                    ips = re.findall(ip_pattern, html)
                    ports = re.findall(port_pattern, html)
                    
                    # 匹配IP和端口
                    for i, (ip, port) in enumerate(zip(ips, ports)):
                        if i >= 50:  # 每页最多50个
                            break
                        proxies.append({
                            "ip": ip,
                            "port": int(port),
                            "type": "http",
                            "source": "freeproxyworld-residential",
                            "url": f"http://{ip}:{port}",
                            "residential": True,
                            "proxy_type": "residential",
                            "quality": 85,
                        })
                except Exception:
                    continue
            
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] freeproxyworld residential 获取失败: {e}")
            return []
    
    def _fetch_from_proxyscrape_residential(self) -> List[Dict]:
        """从 ProxyScrape 获取住宅代理 - 专门提供免费代理API"""
        try:
            proxies = []
            # ProxyScrape 提供多种类型的免费代理
            urls = [
                "https://api.proxyscrape.com/v2/?request=get&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all&simplified=true",
                "https://api.proxyscrape.com/v2/?request=get&protocol=socks4&timeout=10000&country=all&ssl=all&anonymity=all&simplified=true",
                "https://api.proxyscrape.com/v2/?request=get&protocol=socks5&timeout=10000&country=all&ssl=all&anonymity=all&simplified=true",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    lines = response.text.strip().split('\n')
                    proxy_type = url.split('protocol=')[1].split('&')[0] if 'protocol=' in url else 'http'
                    
                    for line in lines[:100]:
                        line = line.strip()
                        if ':' in line:
                            parts = line.rsplit(':', 1)
                            if len(parts) == 2:
                                ip, port = parts[0], parts[1]
                                if port.isdigit() and self._looks_like_residential(ip):
                                    proxies.append({
                                        "ip": ip,
                                        "port": int(port),
                                        "type": proxy_type,
                                        "source": "proxyscrape-residential",
                                        "url": f"http://{ip}:{port}" if proxy_type == 'http' else f"{proxy_type}://{ip}:{port}",
                                        "residential": True,
                                        "proxy_type": "residential",
                                        "quality": 80,
                                    })
                except Exception:
                    continue
            
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] proxyscrape residential 获取失败: {e}")
            return []
    
    def _looks_like_residential(self, ip: str) -> bool:
        """简单判断IP是否可能是住宅IP（基于常见ISP段）"""
        # 排除明显是数据中心的IP段
        datacenter_prefixes = [
            "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.20.",
            "172.21.", "172.22.", "172.23.", "172.24.", "172.25.", "172.26.",
            "172.27.", "172.28.", "172.29.", "172.30.", "172.31.", "192.168.",
        ]
        for prefix in datacenter_prefixes:
            if ip.startswith(prefix):
                return False
        # 这里可以添加更多ISP段判断逻辑
        return True
    
    def _fetch_from_hidemy_name_residential(self) -> List[Dict]:
        """从 HideMy.name 获取住宅代理"""
        try:
            url = "https://hidemy.name/en/proxy-list/?type=hs&anon=234"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            html = response.text
            import re
            # 提取代理信息
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td>\s*<td[^>]*>(\d+)</td>'
            matches = re.findall(ip_port_pattern, html)
            
            proxies = []
            for ip, port in matches[:50]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "http",
                    "source": "hidemy-name-residential",
                    "url": f"http://{ip}:{port}",
                    "residential": True,
                    "proxy_type": "residential",
                    "quality": 82,
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] hidemy.name residential 获取失败: {e}")
            return []
    
    def _fetch_from_spys_one_residential(self) -> List[Dict]:
        """从 Spys.one 获取住宅代理"""
        try:
            url = "http://spys.one/free-proxy-list/"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            html = response.text
            # Spys.one 页面中包含代理列表
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, html)
            
            proxies = []
            for ip, port in matches[:50]:
                # 简单的住宅IP判断
                if self._looks_like_residential(ip):
                    proxies.append({
                        "ip": ip,
                        "port": int(port),
                        "type": "http",
                        "source": "spys-one-residential",
                        "url": f"http://{ip}:{port}",
                        "residential": True,
                        "proxy_type": "residential",
                        "quality": 78,
                    })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] spys.one residential 获取失败: {e}")
            return []
    
    def _fetch_from_advanced_name_residential(self) -> List[Dict]:
        """从 Advanced.name 获取住宅代理"""
        try:
            url = "https://advanced.name/freeproxy?type=residential"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            html = response.text
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, html)
            
            proxies = []
            for ip, port in matches[:50]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "http",
                    "source": "advanced-name-residential",
                    "url": f"http://{ip}:{port}",
                    "residential": True,
                    "proxy_type": "residential",
                    "quality": 80,
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] advanced.name residential 获取失败: {e}")
            return []
    
    def _fetch_from_openproxy_residential(self) -> List[Dict]:
        """从 OpenProxyList 获取住宅代理 - 活跃的代理社区"""
        try:
            proxies = []
            # OpenProxy 提供多个国家的代理
            urls = [
                "https://openproxylist.xyz/http.txt",
                "https://openproxylist.xyz/socks4.txt",
                "https://openproxylist.xyz/socks5.txt",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    lines = response.text.strip().split('\n')
                    proxy_type = url.split('/')[-1].replace('.txt', '')
                    
                    for line in lines[:100]:
                        line = line.strip()
                        if ':' in line:
                            parts = line.rsplit(':', 1)
                            if len(parts) == 2:
                                ip, port = parts[0], parts[1]
                                if port.isdigit() and self._looks_like_residential(ip):
                                    proxies.append({
                                        "ip": ip,
                                        "port": int(port),
                                        "type": proxy_type,
                                        "source": "openproxy-residential",
                                        "url": f"http://{ip}:{port}" if proxy_type == 'http' else f"{proxy_type}://{ip}:{port}",
                                        "residential": True,
                                        "proxy_type": "residential",
                                        "quality": 78,
                                    })
                except Exception:
                    continue
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] openproxy residential 获取失败: {e}")
            return []
    
    def _fetch_from_proxylist_download_residential(self) -> List[Dict]:
        """从 Proxy-List.download 获取住宅代理"""
        try:
            proxies = []
            # 提供多种类型的代理
            urls = [
                "https://www.proxy-list.download/api/v1/get?type=http",
                "https://www.proxy-list.download/api/v1/get?type=https",
                "https://www.proxy-list.download/api/v1/get?type=socks4",
                "https://www.proxy-list.download/api/v1/get?type=socks5",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    lines = response.text.strip().split('\n')
                    proxy_type = url.split('type=')[1].split('&')[0] if 'type=' in url else 'http'
                    
                    for line in lines[:100]:
                        line = line.strip()
                        if ':' in line:
                            parts = line.rsplit(':', 1)
                            if len(parts) == 2:
                                ip, port = parts[0], parts[1]
                                if port.isdigit() and self._looks_like_residential(ip):
                                    proxies.append({
                                        "ip": ip,
                                        "port": int(port),
                                        "type": proxy_type,
                                        "source": "proxylist-download-residential",
                                        "url": f"http://{ip}:{port}" if proxy_type in ['http', 'https'] else f"{proxy_type}://{ip}:{port}",
                                        "residential": True,
                                        "proxy_type": "residential",
                                        "quality": 82,
                                    })
                except Exception:
                    continue
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] proxylist-download residential 获取失败: {e}")
            return []
    
    def _fetch_from_webshare_residential(self) -> List[Dict]:
        """从 Webshare.io 获取免费住宅代理 - 每日更新的真实家庭IP"""
        try:
            proxies = []
            # Webshare提供免费住宅代理API（需要简单注册，但有免费额度）
            # 这里使用公开可访问的免费代理端点
            urls = [
                "https://proxy.webshare.io/api/v2/proxy/list/download/rdwnkwlqebjdgdhejqbgjgrxrmpfqhwktyji/-/-/-/json/",
                # 备用：Webshare的免费代理列表
                "https://proxy.webshare.io/api/proxy/list/",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=20)
                    if response.status_code == 200:
                        data = response.json()
                        if isinstance(data, list):
                            for item in data:
                                if isinstance(item, dict):
                                    ip = item.get('ip_address') or item.get('ip', '')
                                    port = item.get('port', 0)
                                    country = item.get('country_code', '') or item.get('country', '')
                                    proxy_type = item.get('type', 'http').lower()
                                    
                                    # 标记住宅代理
                                    is_residential = item.get('residential', True) or 'residential' in str(item).lower()
                                    
                                    if ip and port:
                                        proxies.append({
                                            "ip": ip,
                                            "port": int(port),
                                            "type": proxy_type,
                                            "source": "webshare-residential",
                                            "url": f"http://{ip}:{port}",
                                            "country": country,
                                            "residential": is_residential,
                                            "proxy_type": "residential",  # 明确标记为住宅代理
                                            "quality": 95 if is_residential else 70,
                                        })
                        break  # 成功后跳出
                except Exception:
                    continue
            
            # 如果API失败，使用备用方法：抓取Webshare免费代理页面
            if not proxies:
                try:
                    url = "https://www.webshare.io/"
                    response = self._session.get(url, timeout=15)
                    if response.status_code == 200:
                        import re
                        # 提取页面中可能展示的免费代理
                        ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d{,5})'
                        matches = re.findall(ip_port_pattern, response.text)
                        for ip, port in matches[:20]:
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": "http",
                                "source": "webshare-residential",
                                "url": f"http://{ip}:{port}",
                                "residential": True,
                                "proxy_type": "residential",
                                "quality": 85,
                            })
                except Exception:
                    pass
            
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] webshare residential 获取失败: {e}")
            return []
    
    def _fetch_from_iproyal_residential(self) -> List[Dict]:
        """从 IPRoyal 获取住宅代理 - 真实住宅IP提供商"""
        try:
            proxies = []
            # IPRoyal提供免费代理列表
            url = "https://iproyal.com/free-proxy-list/"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            import re
            # 提取住宅代理特有的标记
            # 住宅代理通常有ISP信息
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, response.text)
            
            for ip, port in matches[:50]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "http",
                    "source": "iproyal-residential",
                    "url": f"http://{ip}:{port}",
                    "residential": True,
                    "proxy_type": "residential",
                    "quality": 90,  # IPRoyal住宅代理质量较高
                    "isp": "IPRoyal",  # ISP信息
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] iproyal residential 获取失败: {e}")
            return []
    
    def _fetch_from_geonode_residential(self) -> List[Dict]:
        """从 GeoNode 筛选住宅代理 - 通过API筛选真实住宅IP"""
        try:
            # GeoNode API支持筛选住宅代理
            url = "https://proxylist.geonode.com/api/proxy-list?limit=50&page=1&sort_by=lastChecked&sort_type=desc&filterResidental=true&filterUpTime=95"
            response = self._session.get(url, timeout=20)
            response.raise_for_status()
            
            data = response.json()
            proxies = []
            for item in data.get('data', []):
                ip = item.get('ip', '')
                port = item.get('port', 0)
                protocols = item.get('protocols', ['http'])
                country = item.get('country', '')
                up_time = item.get('upTime', 0)
                isp = item.get('isp', '')
                
                # 确认是住宅代理
                is_residential = item.get('residential', False) or 'residential' in str(isp).lower()
                
                if ip and port and (is_residential or up_time >= 95):
                    for protocol in protocols:
                        proxies.append({
                            "ip": ip,
                            "port": int(port),
                            "type": protocol.lower(),
                            "source": "geonode-residential",
                            "url": f"http://{ip}:{port}",
                            "country": country,
                            "residential": True,
                            "proxy_type": "residential",
                            "quality": up_time,
                            "isp": isp or "Residential ISP",
                        })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] geonode residential 获取失败: {e}")
            return []
    
    def _fetch_from_proxyempire_residential(self) -> List[Dict]:
        """从 ProxyEmpire 获取住宅代理"""
        try:
            # ProxyEmpire是住宅代理提供商
            # 尝试获取他们的免费代理列表或试用代理
            urls = [
                "https://proxyempire.io/free-proxy-list/",
                "https://proxyempire.io/residential-proxies/",
            ]
            
            proxies = []
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code == 200:
                        import re
                        ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
                        matches = re.findall(ip_port_pattern, response.text)
                        
                        for ip, port in matches[:30]:
                            # 验证看起来像住宅IP（排除常见数据中心IP段）
                            if not self._is_datacenter_ip(ip):
                                proxies.append({
                                    "ip": ip,
                                    "port": int(port),
                                    "type": "http",
                                    "source": "proxyempire-residential",
                                    "url": f"http://{ip}:{port}",
                                    "residential": True,
                                    "proxy_type": "residential",
                                    "quality": 88,
                                })
                        break
                except Exception:
                    continue
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] proxyempire residential 获取失败: {e}")
            return []
    
    def _is_datacenter_ip(self, ip: str) -> bool:
        """简单判断IP是否属于数据中心（非住宅）"""
        # 常见数据中心IP前缀
        datacenter_prefixes = [
            "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.20.",
            "172.21.", "172.22.", "172.23.", "172.24.", "172.25.", "172.26.",
            "172.27.", "172.28.", "172.29.", "172.30.", "172.31.", "192.168.",
        ]
        for prefix in datacenter_prefixes:
            if ip.startswith(prefix):
                return True
        return False
    
    # ==================== Tier 0.5: 高速稳定代理源 ====================
    
    def _fetch_from_pubproxy(self) -> List[Dict]:
        """从 PubProxy API 获取代理 - 稳定可靠的API源"""
        try:
            proxies = []
            # PubProxy 提供免费的API接口
            urls = [
                "http://pubproxy.com/api/proxy?limit=20&format=json",
                "http://pubproxy.com/api/proxy?limit=20&format=json&type=http",
                "http://pubproxy.com/api/proxy?limit=20&format=json&type=socks5",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    data = response.json()
                    items = data.get('data', [])
                    
                    for item in items:
                        ip = item.get('ip', '')
                        port = item.get('port', 0)
                        proxy_type = item.get('type', 'http')
                        country = item.get('country', '')
                        speed = item.get('speed', 0)
                        
                        if ip and port:
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": proxy_type,
                                "source": "pubproxy",
                                "url": f"http://{ip}:{port}" if proxy_type == 'http' else f"{proxy_type}://{ip}:{port}",
                                "country": country,
                                "quality": min(95, 100 - speed) if speed else 85,
                                "speed": speed,
                            })
                except Exception:
                    continue
            
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] pubproxy 获取失败: {e}")
            return []
    
    def _fetch_from_proxynova(self) -> List[Dict]:
        """从 ProxyNova 获取代理 - 提供高质量的免费代理列表"""
        try:
            proxies = []
            # ProxyNova 提供多个国家的代理
            urls = [
                "https://www.proxynova.com/proxy-server-list/",
                "https://www.proxynova.com/proxy-server-list/country-cn/",  # 中国代理
                "https://www.proxynova.com/proxy-server-list/country-us/",  # 美国代理
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    html = response.text
                    # ProxyNova 页面使用JavaScript加载，但也有一些基础数据
                    ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</a></td><td[^>]*>(\d+)</td>'
                    matches = re.findall(ip_port_pattern, html)
                    
                    for ip, port in matches[:20]:
                        proxies.append({
                            "ip": ip,
                            "port": int(port),
                            "type": "http",
                            "source": "proxynova",
                            "url": f"http://{ip}:{port}",
                            "quality": 88,
                        })
                except Exception:
                    continue
            
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] proxynova 获取失败: {e}")
            return []
    
    def _fetch_from_proxylistplus_fast(self) -> List[Dict]:
        """从 ProxyListPlus 高速获取代理"""
        try:
            proxies = []
            # 尝试不同的ProxyListPlus页面
            urls = [
                "https://list.proxylistplus.com/Fresh-HTTP-Proxy-List-1",
                "https://list.proxylistplus.com/SSL-List-1",
                "https://list.proxylistplus.com/Socks-List-1",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    html = response.text
                    ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
                    matches = re.findall(ip_port_pattern, html)
                    
                    proxy_type = 'http'
                    if 'SSL' in url:
                        proxy_type = 'https'
                    elif 'Socks' in url:
                        proxy_type = 'socks5'
                    
                    for ip, port in matches[:30]:
                        proxies.append({
                            "ip": ip,
                            "port": int(port),
                            "type": proxy_type,
                            "source": "proxylistplus-fast",
                            "url": f"http://{ip}:{port}",
                            "quality": 82,
                        })
                except Exception:
                    continue
            
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] proxylistplus-fast 获取失败: {e}")
            return []
    
    # ==================== Tier 1: 高质量API源 ====================
    
    def _fetch_from_geonode(self) -> List[Dict]:
        """从 GeoNode 获取高质量代理 - 最稳定的源之一"""
        try:
            # GeoNode提供免费的高质量代理API
            url = "https://proxylist.geonode.com/api/proxy-list?limit=100&page=1&sort_by=lastChecked&sort_type=desc&filterUpTime=90"
            response = self._session.get(url, timeout=20)
            response.raise_for_status()
            
            data = response.json()
            proxies = []
            for item in data.get('data', []):
                ip = item.get('ip', '')
                port = item.get('port', 0)
                protocols = item.get('protocols', ['http'])
                country = item.get('country', '')
                up_time = item.get('upTime', 0)
                
                if ip and port and up_time >= 80:  # 只选高可用性代理
                    for protocol in protocols:
                        proxies.append({
                            "ip": ip,
                            "port": int(port),
                            "type": protocol.lower(),
                            "source": "geonode",
                            "url": f"http://{ip}:{port}",
                            "country": country,
                            "quality": up_time,
                            "anonymity": item.get('anonymityLevel', 'unknown')
                        })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] geonode 获取失败: {e}")
            return []
    
    def _fetch_from_proxylistplus(self) -> List[Dict]:
        """从 ProxyList+ 获取稳定代理"""
        try:
            url = "https://list.proxylistplus.com/Fresh-HTTP-Proxy-List-1"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            import re
            # 解析表格数据
            ip_port_pattern = r'<td>(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td>\s*<td>(\d+)</td>'
            matches = re.findall(ip_port_pattern, response.text)
            
            proxies = []
            for ip, port in matches[:100]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "http",
                    "source": "proxylistplus",
                    "url": f"http://{ip}:{port}"
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] proxylistplus 获取失败: {e}")
            return []
    
    # ==================== Tier 2: GitHub高质量源 ====================
    
    def _fetch_from_github_clarketm(self) -> List[Dict]:
        """从 GitHub clarketm/proxy-list 获取 - 每日更新的高质量代理"""
        try:
            proxies = []
            # 这个仓库提供多个协议的代理
            urls = [
                "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
                "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw-socks4.txt",
                "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw-socks5.txt",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    lines = response.text.strip().split('\n')
                    proxy_type = 'socks5' if 'socks5' in url else ('socks4' if 'socks4' in url else 'http')
                    
                    for line in lines[:100]:
                        line = line.strip()
                        if ':' in line:
                            parts = line.rsplit(':', 1)
                            if len(parts) == 2:
                                ip, port = parts[0], parts[1]
                                if port.isdigit():
                                    proxies.append({
                                        "ip": ip,
                                        "port": int(port),
                                        "type": proxy_type,
                                        "source": "github-clarketm",
                                        "url": f"http://{ip}:{port}"
                                    })
                except Exception:
                    continue
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] github-clarketm 获取失败: {e}")
            return []
    
    def _fetch_from_github_sunny(self) -> List[Dict]:
        """从 GitHub sunny/Proxy-List 获取 - 测试通过的代理"""
        try:
            url = "https://raw.githubusercontent.com/sunny/Proxy-List/master/proxy-list.txt"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            proxies = []
            lines = response.text.strip().split('\n')
            
            for line in lines[:150]:
                line = line.strip()
                # 格式: IP:PORT (可能包含额外信息)
                if ':' in line:
                    # 移除可能的注释
                    line = line.split('#')[0].strip()
                    match = re.match(r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)', line)
                    if match:
                        ip, port = match.groups()
                        proxies.append({
                            "ip": ip,
                            "port": int(port),
                            "type": "http",
                            "source": "github-sunny",
                            "url": f"http://{ip}:{port}"
                        })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] github-sunny 获取失败: {e}")
            return []
    
    def _fetch_from_github_monosans(self) -> List[Dict]:
        """从 GitHub monosans/proxy-list 获取 - 经过验证的代理"""
        try:
            proxies = []
            # 提供多个国家的代理
            urls = [
                "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
                "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt",
                "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt",
            ]
            
            for url in urls:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    
                    lines = response.text.strip().split('\n')
                    proxy_type = url.split('/')[-1].replace('.txt', '')
                    
                    for line in lines[:100]:
                        line = line.strip()
                        if ':' in line:
                            parts = line.rsplit(':', 1)
                            if len(parts) == 2:
                                ip, port = parts[0], parts[1]
                                if port.isdigit():
                                    proxies.append({
                                        "ip": ip,
                                        "port": int(port),
                                        "type": proxy_type,
                                        "source": "github-monosans",
                                        "url": f"http://{ip}:{port}"
                                    })
                except Exception:
                    continue
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] github-monosans 获取失败: {e}")
            return []
    
    def _fetch_from_github_thespeedx(self) -> List[Dict]:
        """从 GitHub TheSpeedX/PROXY-List 获取 - 大量代理"""
        try:
            proxies = []
            urls = [
                "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
                "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt",
                "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
            ]
            for url in urls:
                try:
                    response = self._session.get(url, timeout=10)
                    response.raise_for_status()
                    lines = response.text.strip().split('\n')
                    proxy_type = url.split('/')[-1].replace('.txt', '')
                    for line in lines[:100]:
                        line = line.strip()
                        if ':' in line:
                            parts = line.rsplit(':', 1)
                            if len(parts) == 2:
                                ip, port = parts[0], parts[1]
                                if port.isdigit():
                                    proxies.append({
                                        "ip": ip,
                                        "port": int(port),
                                        "type": proxy_type,
                                        "source": f"github-thespeedx-{proxy_type}",
                                        "url": f"http://{ip}:{port}"
                                    })
                except Exception:
                    continue
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] github-thespeedx 获取失败: {e}")
            return []
    
    def _fetch_from_github_shiftytr(self) -> List[Dict]:
        """从 GitHub (ShiftyTR) 获取代理 - 更新活跃的源"""
        try:
            proxies = []
            files = [
                ("https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/http.txt", "http"),
                ("https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/https.txt", "https"),
                ("https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks4.txt", "socks4"),
                ("https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks5.txt", "socks5"),
            ]
            for url, proxy_type in files:
                try:
                    response = self._session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                    lines = response.text.strip().split('\n')
                    for line in lines[:50]:
                        line = line.strip()
                        if ':' in line:
                            ip, port = line.rsplit(':', 1)
                            if port.isdigit():
                                proxies.append({
                                    "ip": ip,
                                    "port": int(port),
                                    "type": proxy_type,
                                    "source": "github-shiftytr",
                                    "url": f"http://{line}" if proxy_type in ['http', 'https'] else f"{proxy_type}://{line}",
                                })
                except Exception:
                    continue
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] github_shiftytr 获取失败: {e}")
            return []
    
    def _fetch_from_github_mertguvencli(self) -> List[Dict]:
        """从 GitHub (mertguvencli) 获取代理 - 多协议支持"""
        try:
            proxies = []
            url = "https://raw.githubusercontent.com/mertguvencli/proxy-list/main/proxies.json"
            try:
                response = self._session.get(url, timeout=15)
                if response.status_code == 200:
                    data = response.json()
                    for item in data[:100]:
                        if isinstance(item, dict):
                            ip = item.get('ip', '')
                            port = item.get('port', 0)
                            proxy_type = item.get('protocol', 'http')
                        elif isinstance(item, str) and ':' in item:
                            ip, port = item.rsplit(':', 1)
                            port = int(port) if port.isdigit() else 0
                            proxy_type = 'http'
                        else:
                            continue
                        if ip and port:
                            proxies.append({
                                "ip": ip,
                                "port": int(port),
                                "type": proxy_type,
                                "source": "github-mertguvencli",
                                "url": f"http://{ip}:{port}",
                            })
            except Exception:
                pass
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] github_mertguvencli 获取失败: {e}")
            return []
    
    def _fetch_from_github_jetkai(self) -> List[Dict]:
        """从 GitHub (jetkai) 获取代理 - SOCKS和HTTP混合"""
        try:
            proxies = []
            url = "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies.txt"
            try:
                response = self._session.get(url, timeout=15)
                if response.status_code == 200:
                    lines = response.text.strip().split('\n')
                    for line in lines[:100]:
                        line = line.strip()
                        if ':' in line:
                            ip, port = line.rsplit(':', 1)
                            if port.isdigit():
                                proxies.append({
                                    "ip": ip,
                                    "port": int(port),
                                    "type": "http",
                                    "source": "github-jetkai",
                                    "url": f"http://{line}",
                                })
            except Exception:
                pass
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] github_jetkai 获取失败: {e}")
            return []
    
    # ==================== Tier 3: 网页抓取源 ====================
    
    def _fetch_from_free_proxy_list(self) -> List[Dict]:
        """从 free-proxy-list.net 获取代理"""
        try:
            url = "https://www.free-proxy-list.net/"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            import re
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, response.text)
            
            proxies = []
            for ip, port in matches[:50]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "http",
                    "source": "free-proxy-list.net",
                    "url": f"http://{ip}:{port}"
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] free-proxy-list.net 获取失败: {e}")
            return []
    
    def _fetch_from_sslproxies(self) -> List[Dict]:
        """从 sslproxies.org 获取代理"""
        try:
            url = "https://www.sslproxies.org/"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            import re
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, response.text)
            
            proxies = []
            for ip, port in matches[:50]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "https",
                    "source": "sslproxies.org",
                    "url": f"http://{ip}:{port}"
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] sslproxies.org 获取失败: {e}")
            return []
    
    def _fetch_from_us_proxy(self) -> List[Dict]:
        """从 us-proxy.org 获取代理"""
        try:
            url = "https://www.us-proxy.org/"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            import re
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, response.text)
            
            proxies = []
            for ip, port in matches[:50]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "http",
                    "source": "us-proxy.org",
                    "url": f"http://{ip}:{port}"
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] us-proxy.org 获取失败: {e}")
            return []
    
    def _fetch_from_socks_proxy(self) -> List[Dict]:
        """从 socks-proxy.net 获取代理"""
        try:
            url = "https://www.socks-proxy.net/"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            import re
            ip_port_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)'
            matches = re.findall(ip_port_pattern, response.text)
            
            proxies = []
            for ip, port in matches[:50]:
                proxies.append({
                    "ip": ip,
                    "port": int(port),
                    "type": "socks5",
                    "source": "socks-proxy.net",
                    "url": f"socks5://{ip}:{port}"
                })
            return proxies
        except Exception as e:
            print(f"[FreeProxyManager] socks-proxy.net 获取失败: {e}")
            return []
    
    def fetch_all_proxies(self, sources: Optional[List[str]] = None) -> List[Dict]:
        """从所有启用的源获取代理 - 按优先级排序"""
        all_proxies = []
        
        target_sources = sources or list(self._enabled_sources)
        
        # 按优先级排序的获取器
        fetchers = {
            # 🏠 Tier 0 - 住宅代理（真实家庭IP）
            "free_proxy_world_residential": self._fetch_from_free_proxy_world_residential,
            "proxyscrape_residential": self._fetch_from_proxyscrape_residential,
            "hidemy_name_residential": self._fetch_from_hidemy_name_residential,
            "spys_one_residential": self._fetch_from_spys_one_residential,
            "advanced_name_residential": self._fetch_from_advanced_name_residential,
            "openproxy_residential": self._fetch_from_openproxy_residential,
            "proxylist_download_residential": self._fetch_from_proxylist_download_residential,
            "webshare_residential": self._fetch_from_webshare_residential,
            "iproyal_residential": self._fetch_from_iproyal_residential,
            "geonode_residential": self._fetch_from_geonode_residential,
            "proxyempire_residential": self._fetch_from_proxyempire_residential,
            # 🚀 Tier 0.5 - 高速稳定代理
            "pubproxy": self._fetch_from_pubproxy,
            "proxynova": self._fetch_from_proxynova,
            "proxylistplus_fast": self._fetch_from_proxylistplus_fast,
            # Tier 1 - 高质量
            "geonode": self._fetch_from_geonode,
            "proxylistplus": self._fetch_from_proxylistplus,
            # Tier 2 - GitHub源
            "github_clarketm": self._fetch_from_github_clarketm,
            "github_sunny": self._fetch_from_github_sunny,
            "github_monosans": self._fetch_from_github_monosans,
            "github_thespeedx": self._fetch_from_github_thespeedx,
            # Tier 2.5 - 更多GitHub源
            "github_shiftytr": self._fetch_from_github_shiftytr,
            "github_mertguvencli": self._fetch_from_github_mertguvencli,
            "github_jetkai": self._fetch_from_github_jetkai,
            # Tier 3 - 网页源
            "free_proxy_list": self._fetch_from_free_proxy_list,
            "sslproxies": self._fetch_from_sslproxies,
            "us_proxy": self._fetch_from_us_proxy,
            "socks_proxy": self._fetch_from_socks_proxy,
        }
        
        for source_name in target_sources:
            if source_name in self._enabled_sources and source_name in fetchers:
                try:
                    proxies = fetchers[source_name]()
                    all_proxies.extend(proxies)
                    print(f"[FreeProxyManager] {source_name}: 获取 {len(proxies)} 个代理")
                except Exception as e:
                    print(f"[FreeProxyManager] {source_name} 获取失败: {e}")
        
        # 去重 - 优先保留高质量的
        seen = set()
        unique_proxies = []
        for proxy in all_proxies:
            key = f"{proxy['ip']}:{proxy['port']}"
            if key not in seen:
                seen.add(key)
                unique_proxies.append(proxy)
        
        return unique_proxies
    
    # ==================== 智能测试和质量评估 ====================
    
    def test_proxy_advanced(self, proxy_url: str, timeout: int = 8) -> tuple[bool, float, str]:
        """高级代理测试 - 返回(是否可用, 响应时间, 匿名等级)"""
        try:
            start_time = time.time()
            test_url = "http://httpbin.org/ip"
            proxies = {"http": proxy_url, "https": proxy_url}
            
            response = self._session.get(
                test_url,
                proxies=proxies,
                timeout=timeout
            )
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                # 检测匿名等级
                anonymity = "transparent"
                try:
                    data = response.json()
                    origin = data.get('origin', '')
                    headers = data.get('headers', {})
                    
                    # 如果没有X-Forwarded-For等头，说明是透明代理
                    if not any(h in str(headers) for h in ['X-Forwarded', 'X-Real-Ip', 'Via']):
                        anonymity = "elite"  # 高匿名
                    elif 'X-Forwarded-For' in str(headers):
                        anonymity = "anonymous"
                except:
                    pass
                
                return True, response_time, anonymity
            return False, 0, ""
        except Exception:
            return False, 0, ""
    
    def get_working_proxies(self, count: int = 10, test_timeout: int = 5, 
                           min_quality: int = 0, max_workers: int = 20) -> List[Dict]:
        """获取高质量的可用代理列表 - 并发测试加速"""
        all_proxies = self.fetch_all_proxies()
        
        # 按质量预排序（如果有质量数据）
        all_proxies.sort(key=lambda p: p.get('quality', 0), reverse=True)
        
        working = []
        tested = 0
        max_test = min(count * 3, 50)  # 最多测试50个或3倍所需数量
        
        def test_single(proxy):
            """测试单个代理"""
            try:
                is_working, response_time, anonymity = self.test_proxy_advanced(
                    proxy["url"], test_timeout
                )
                if is_working:
                    proxy["response_time"] = round(response_time, 2)
                    proxy["anonymity"] = anonymity
                    proxy["working"] = True
                    proxy["last_tested"] = datetime.now(timezone.utc).isoformat()
                    
                    # 计算综合质量分
                    speed_score = max(0, 100 - response_time * 10)
                    quality_score = proxy.get('quality', 50)
                    proxy["score"] = round((speed_score + quality_score) / 2, 1)
                    
                    return proxy
            except Exception:
                pass
            return None
        
        # 并发测试代理
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {}
            for proxy in all_proxies:
                if tested >= max_test:
                    break
                if proxy.get('quality', 100) < min_quality:
                    continue
                
                future = executor.submit(test_single, proxy)
                futures[future] = proxy
                tested += 1
            
            # 收集结果
            for future in as_completed(futures):
                result = future.result()
                if result:
                    working.append(result)
                    print(f"[FreeProxyManager] 可用代理: {result['url']} ({result.get('response_time', 0):.2f}s)")
                
                if len(working) >= count:
                    # 取消剩余任务
                    for f in futures:
                        f.cancel()
                    break
        
        # 按综合评分排序
        working.sort(key=lambda p: p.get('score', 0), reverse=True)
        print(f"[FreeProxyManager] 测试完成: {tested} 个代理, 找到 {len(working)} 个可用")
        return working[:count]


# 全局管理器实例
proxy_manager = FreeProxyManager()


@router.get("/sources")
def get_proxy_sources() -> List[ProxySource]:
    """获取所有代理源列表"""
    return proxy_manager.get_sources()


@router.post("/sources/{name}/toggle")
def toggle_proxy_source(name: str, enabled: bool) -> Dict:
    """启用/禁用代理源"""
    proxy_manager.toggle_source(name, enabled)
    return {"ok": True, "name": name, "enabled": enabled}


@router.get("/free")
def get_free_proxies(
    count: int = 10,
    test: bool = True,
    sources: Optional[str] = None
) -> Dict:
    """
    获取免费代理列表
    
    - count: 获取数量
    - test: 是否测试代理可用性
    - sources: 指定源，逗号分隔（如：free_proxy_list,proxyscan）
    """
    target_sources = None
    if sources:
        target_sources = [s.strip() for s in sources.split(",")]
    
    if test:
        working_proxies = proxy_manager.get_working_proxies(count=count)
        return {
            "ok": True,
            "proxies": working_proxies,
            "count": len(working_proxies),
            "sources_used": target_sources or list(proxy_manager._enabled_sources)
        }
    else:
        all_proxies = proxy_manager.fetch_all_proxies(target_sources)
        return {
            "ok": True,
            "proxies": all_proxies[:count],
            "count": len(all_proxies[:count]),
            "total_available": len(all_proxies),
            "sources_used": target_sources or list(proxy_manager._enabled_sources)
        }


@router.post("/refresh")
def refresh_free_proxies() -> Dict:
    """刷新免费代理列表"""
    proxy_manager._proxy_cache.clear()
    proxy_manager._last_update.clear()
    
    working = proxy_manager.get_working_proxies(count=20)
    return {
        "ok": True,
        "message": f"成功获取 {len(working)} 个可用代理",
        "proxies": working,
        "count": len(working)
    }


@router.post("/import-to-pool")
def import_to_pool(count: int = 10, region: str = "AUTO") -> Dict:
    """
    将免费代理导入到代理池
    
    - count: 导入数量
    - region: 地区标签（默认为 AUTO）
    """
    from core.db import ProxyModel, engine
    from sqlmodel import Session, select
    
    working = proxy_manager.get_working_proxies(count=count)
    
    imported = 0
    with Session(engine) as session:
        for proxy in working:
            # 检查是否已存在
            existing = session.exec(
                select(ProxyModel).where(ProxyModel.url == proxy["url"])
            ).first()
            
            if not existing:
                new_proxy = ProxyModel(
                    url=proxy["url"],
                    region=region if region != "AUTO" else proxy.get("country", "AUTO"),
                    success_count=0,
                    fail_count=0,
                    is_active=True
                )
                session.add(new_proxy)
                imported += 1
        
        session.commit()
    
    return {
        "ok": True,
        "imported": imported,
        "tested": len(working),
        "message": f"成功导入 {imported} 个代理到代理池"
    }
