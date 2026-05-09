#!/usr/bin/env python3
"""
快速邮箱服务健康检查 - 只测试邮箱创建功能
用于快速识别哪些服务还活着
"""
import os
import sys
import time
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from providers.registry import load_all
load_all()

# 最大并发
MAX_WORKERS = 30
QUICK_TIMEOUT = 15  # 快速超时

def get_all_mailbox_providers():
    """获取所有邮箱提供商"""
    from providers.registry import list_registered
    
    providers = {}
    mailbox_registry = list_registered("mailbox")
    
    for driver_type, cls in mailbox_registry.items():
        if "test" in driver_type.lower() or "mock" in driver_type.lower():
            continue
        providers[driver_type] = cls
    
    return providers

def quick_test_provider(args):
    """快速测试单个提供商的邮箱创建功能"""
    provider_name, provider_class = args
    
    start = time.time()
    result = {
        "provider": provider_name,
        "class": provider_class.__name__,
        "alive": False,
        "email": None,
        "time": 0,
        "error": None
    }
    
    try:
        mailbox = provider_class()
        account = mailbox.get_email()
        result["alive"] = True
        result["email"] = account.email
        print(f"✅ {provider_name}: {account.email}")
    except Exception as e:
        result["error"] = str(e)[:100]
        print(f"❌ {provider_name}: {e}")
    
    result["time"] = time.time() - start
    return result

def main():
    print("=" * 70)
    print("🔥 快速邮箱服务健康检查")
    print("=" * 70)
    print(f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"⚙️  并发: {MAX_WORKERS} workers, {QUICK_TIMEOUT}s timeout")
    print("-" * 70)
    
    providers = get_all_mailbox_providers()
    print(f"📊 发现 {len(providers)} 个邮箱服务")
    print("-" * 70)
    
    results = []
    start_time = time.time()
    
    # 并发测试
    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(providers))) as executor:
        futures = {executor.submit(quick_test_provider, task): task[0] for task in providers.items()}
        
        for future in as_completed(futures):
            try:
                result = future.result(timeout=QUICK_TIMEOUT)
                results.append(result)
            except Exception as e:
                provider_name = futures[future]
                print(f"❌ {provider_name}: 超时或异常")
                results.append({
                    "provider": provider_name,
                    "alive": False,
                    "error": str(e)
                })
    
    total_time = time.time() - start_time
    
    # 统计
    alive = [r for r in results if r.get("alive")]
    dead = [r for r in results if not r.get("alive")]
    
    print("\n" + "=" * 70)
    print("📊 健康检查结果")
    print("=" * 70)
    print(f"✅ 存活: {len(alive)}/{len(results)} ({len(alive)/len(results)*100:.1f}%)")
    print(f"❌ 失效: {len(dead)}/{len(results)} ({len(dead)/len(results)*100:.1f}%)")
    print(f"⏱️  总耗时: {total_time:.1f}s")
    
    if alive:
        print("\n🎉 存活的服务（可用于注册）：")
        for r in alive:
            print(f"  ✅ {r['provider']}: {r['email']}")
    
    if dead:
        print("\n⚠️ 失效的服务（需要修复）：")
        for r in dead:
            error = r.get('error', 'Unknown')
            print(f"  ❌ {r['provider']}: {error[:50]}")
    
    # 保存结果
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"email_health_check_{timestamp}.json"
    
    with open(filename, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": timestamp,
            "summary": {
                "total": len(results),
                "alive": len(alive),
                "dead": len(dead)
            },
            "alive_services": alive,
            "dead_services": dead
        }, f, indent=2, ensure_ascii=False)
    
    print(f"\n💾 结果已保存: {filename}")
    print("=" * 70)

if __name__ == "__main__":
    main()
