#!/usr/bin/env python3
"""
Windsurf 批量并行测试 - 使用队列和线程池
每个线程独立运行浏览器实例，测试一个邮箱服务
"""
import os
import sys
import time
import json
import random
import string
import queue
import threading
from typing import Dict, Any, List
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from providers.registry import load_all, list_registered
load_all()

from platforms.windsurf.browser_register import WindsurfBrowserRegister


def generate_password():
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(random.choices(chars, k=12)) + "A1!"


def generate_name():
    first = ["Alex", "Sam", "Jordan", "Casey", "Morgan", "Taylor", "Jamie"]
    last = ["Smith", "Johnson", "Brown", "Davis", "Miller", "Wilson", "Moore"]
    return f"{random.choice(first)} {random.choice(last)}"


def get_working_providers():
    """获取可用的邮箱提供商（排除已知有问题的）"""
    registry = list_registered("mailbox")
    
    # 之前快速检查通过的服务
    working = [
        "onesecmail_api",
        "tempmail_so_api", 
        "guerrilla_mail_api",
        "guerrillamail_api",
        "maildrop_cc_api",
        "tempmail_plus_api",
        "mailpoof_api",
        "tempmail_org_api",
        "tempmail_io_api",
        "tempmail_lol_api",
        "tempmail_web_api",
        "fakemail_net_api",
        "nada_email_api",
        "ten_minute_mail_free_api",
        "gptmail_api",
        "catchmail_io_api",
        "linshigmail_api",
        "mailtm_api"
    ]
    
    providers = {}
    for name in working:
        if name in registry:
            providers[name] = registry[name]
    
    return providers


def test_provider_worker(task_queue: queue.Queue, result_list: list, lock: threading.Lock, worker_id: int):
    """工作线程 - 每个线程处理一个任务"""
    while True:
        try:
            task = task_queue.get(timeout=1)
            if task is None:  # 结束信号
                break
            
            provider_name, provider_class = task
            result = {
                "provider": provider_name,
                "email": None,
                "status": "pending",
                "error": None,
                "session_token": None,
                "step": "init",
                "time": 0
            }
            
            start = time.time()
            
            try:
                # 1. 创建邮箱
                result["step"] = "create_email"
                print(f"[Worker-{worker_id}] 🚀 {provider_name}: 创建邮箱...")
                
                mailbox = provider_class()
                account = mailbox.get_email()
                result["email"] = account.email
                print(f"[Worker-{worker_id}] ✅ {provider_name}: {account.email}")
                
                # 2. OTP回调
                def otp_callback():
                    print(f"[Worker-{worker_id}] 📧 {provider_name}: 等待OTP...")
                    before_ids = mailbox.get_current_ids(account)
                    code = mailbox.wait_for_code(
                        account,
                        keyword="windsurf|verification|code",
                        timeout=60,
                        before_ids=before_ids,
                        code_pattern=r"\d{6}"
                    )
                    print(f"[Worker-{worker_id}] ✅ {provider_name}: OTP={code}")
                    return code
                
                # 3. Windsurf注册
                result["step"] = "windsurf_register"
                print(f"[Worker-{worker_id}] 🌐 {provider_name}: 启动浏览器...")
                
                register = WindsurfBrowserRegister(
                    headless=True,
                    proxy=None,
                    otp_callback=otp_callback,
                    log_fn=lambda msg: print(f"[Worker-{worker_id}] 🌐 {provider_name}: {msg}")
                )
                
                reg_result = register.run(
                    email=account.email,
                    password=generate_password(),
                    name=generate_name()
                )
                
                result["status"] = "success"
                result["session_token"] = reg_result.get("session_token")
                result["account_id"] = reg_result.get("account_id")
                print(f"[Worker-{worker_id}] 🎉 {provider_name}: 注册成功!")
                
            except Exception as e:
                result["status"] = "failed"
                result["error"] = str(e)[:100]
                print(f"[Worker-{worker_id}] ❌ {provider_name}: 失败 [{result['step']}] - {str(e)[:60]}")
            
            finally:
                result["time"] = time.time() - start
                with lock:
                    result_list.append(result)
                task_queue.task_done()
                
        except queue.Empty:
            break


def main():
    """主函数 - 使用队列管理并发"""
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", "-w", type=int, default=3, help="并发数(默认3)")
    parser.add_argument("--max", "-m", type=int, help="最多测试几个服务")
    args = parser.parse_args()
    
    print("=" * 80)
    print("🔥 Windsurf 真实注册流程 - 并行测试")
    print("=" * 80)
    print(f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"⚙️  并发: {args.workers} workers")
    print("-" * 80)
    
    # 获取服务列表
    providers = get_working_providers()
    if args.max:
        providers = dict(list(providers.items())[:args.max])
    
    print(f"📊 测试服务: {len(providers)} 个")
    for name in sorted(providers.keys()):
        print(f"  • {name}")
    print("=" * 80)
    
    # 创建任务队列
    task_queue = queue.Queue()
    for item in providers.items():
        task_queue.put(item)
    
    # 结果存储
    results = []
    results_lock = threading.Lock()
    
    # 启动工作线程
    threads = []
    for i in range(args.workers):
        t = threading.Thread(
            target=test_provider_worker,
            args=(task_queue, results, results_lock, i+1)
        )
        t.start()
        threads.append(t)
    
    # 等待完成
    start_time = time.time()
    task_queue.join()
    total_time = time.time() - start_time
    
    # 发送结束信号
    for _ in range(args.workers):
        task_queue.put(None)
    for t in threads:
        t.join()
    
    # 统计
    print("\n" + "=" * 80)
    print("📊 测试结果")
    print("=" * 80)
    
    successful = [r for r in results if r["status"] == "success"]
    failed = [r for r in results if r["status"] != "success"]
    
    print(f"\n✅ 成功: {len(successful)}/{len(results)}")
    print(f"❌ 失败: {len(failed)}/{len(results)}")
    print(f"⏱️  总耗时: {total_time:.1f}s")
    
    if successful:
        print("\n🏆 成功注册的服务:")
        for r in sorted(successful, key=lambda x: x["time"]):
            print(f"  ✅ {r['provider']}: {r['email']}")
            print(f"     Session: {r.get('session_token', 'N/A')[:30]}...")
    
    if failed:
        print("\n❌ 失败的服务:")
        for r in failed:
            print(f"  ❌ {r['provider']}: [{r['step']}] {r.get('error', 'N/A')[:50]}")
    
    # 保存
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"windsurf_parallel_results_{timestamp}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": timestamp,
            "workers": args.workers,
            "summary": {"total": len(results), "success": len(successful), "failed": len(failed)},
            "results": results
        }, f, indent=2, ensure_ascii=False)
    
    print(f"\n💾 结果保存: {filename}")
    print("=" * 80)


if __name__ == "__main__":
    main()
