"""代理池 - 从数据库读取代理，支持轮询和按区域选取"""
from typing import Optional
from sqlmodel import Session, select
from .db import ProxyModel, engine
import time, threading, random
from datetime import datetime, timezone


class ProxyPool:
    def __init__(self):
        self._index = 0
        self._lock = threading.Lock()
        self._cooldown_until: dict[str, float] = {}

    def get_next(self, region: str = "", exclude: set[str] | None = None) -> Optional[str]:
        """获取下一个可用代理。

        优先级:
          1. 配置的动态代理 provider（付费代理服务）
          2. 静态代理池（数据库中启用的代理列表）

        注意：免费代理必须先导入到代理池并启用后才会被使用。
        """
        exclude = set(exclude or set())
        now = time.time()

        # 1. 尝试动态代理
        try:
            from core.proxy_providers import get_dynamic_proxy
            dynamic = get_dynamic_proxy()
            if dynamic and dynamic not in exclude and self._cooldown_until.get(dynamic, 0) <= now:
                return dynamic
        except Exception:
            pass

        # 2. 回退到静态代理池
        with Session(engine) as s:
            q = select(ProxyModel).where(ProxyModel.is_active == True)
            if region:
                q = q.where(ProxyModel.region == region)
            proxies = s.exec(q).all()
            if not proxies:
                return None
            proxies = [
                p for p in proxies
                if p.url not in exclude and self._cooldown_until.get(p.url, 0) <= now
            ]
            if not proxies:
                return None
            proxies.sort(
                key=lambda p: p.success_count / max(p.success_count + p.fail_count, 1),
                reverse=True
            )
            with self._lock:
                idx = self._index % len(proxies)
                self._index += 1
            return proxies[idx].url

    def report_success(self, url: str) -> None:
        with Session(engine) as s:
            p = s.exec(select(ProxyModel).where(ProxyModel.url == url)).first()
            if p:
                p.success_count += 1
                p.last_checked = datetime.now(timezone.utc)
                s.add(p)
                s.commit()

    def report_fail(self, url: str) -> None:
        # Residential proxy endpoints often stay unhealthy for the lifetime of
        # the short session. Cool it down immediately so retries do not reuse it.
        self._cooldown_until[url] = time.time() + 360
        with Session(engine) as s:
            p = s.exec(select(ProxyModel).where(ProxyModel.url == url)).first()
            if p:
                p.fail_count += 1
                p.last_checked = datetime.now(timezone.utc)
                # 连续失败超过10次自动禁用
                if p.fail_count > 0 and p.success_count == 0 and p.fail_count >= 5:
                    p.is_active = False
                s.add(p)
                s.commit()

    def check_all(self) -> dict:
        """检测所有代理可用性"""
        import requests
        with Session(engine) as s:
            proxies = s.exec(select(ProxyModel)).all()
        results = {"ok": 0, "fail": 0}
        for p in proxies:
            try:
                r = requests.get("https://httpbin.org/ip",
                                 proxies={"http": p.url, "https": p.url},
                                 timeout=8)
                if r.status_code == 200:
                    self.report_success(p.url)
                    results["ok"] += 1
                    continue
            except Exception:
                pass
            self.report_fail(p.url)
            results["fail"] += 1
        return results


proxy_pool = ProxyPool()
