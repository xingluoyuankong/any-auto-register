#!/usr/bin/env python3
"""添加代理到数据库代理池"""
import sys
from sqlmodel import Session, select
from core.db import ProxyModel, engine

# Kookeey 日本住宅代理 - 出口 IP 52.196.219.5 (AWS Tokyo)
PROXY_URL = "http://7896618-c94a0f9d:96871744-JP-50487677@gate-jp.kookeey.info:1000"
REGION = "JP"

def add_proxy():
    with Session(engine) as session:
        # 检查是否已存在
        existing = session.exec(
            select(ProxyModel).where(ProxyModel.url == PROXY_URL)
        ).first()
        
        if existing:
            print(f"代理已存在: {PROXY_URL}")
            # 确保是激活状态
            if not existing.is_active:
                existing.is_active = True
                session.add(existing)
                session.commit()
                print("已重新激活代理")
            return
        
        # 创建新代理
        proxy = ProxyModel(
            url=PROXY_URL,
            region=REGION,
            success_count=0,
            fail_count=0,
            is_active=True
        )
        session.add(proxy)
        session.commit()
        print(f"✅ 代理添加成功: {PROXY_URL}")

if __name__ == "__main__":
    add_proxy()
