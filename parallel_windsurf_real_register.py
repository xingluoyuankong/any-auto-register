#!/usr/bin/env python3
"""
Windsurf 真实注册流程 - 多线程并行测试所有邮箱服务
使用 platforms.windsurf.browser_register 中的真实注册逻辑
"""
import os
import sys
import time
import json
import random
import string
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 禁用SSL警告
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 加载所有邮箱提供商
from providers.registry import load_all, list_registered
load_all()

# 导入Windsurf真实注册流程
from platforms.windsurf.browser_register import WindsurfBrowserRegister

# 最大并发配置 - 拉到最高
MAX_WORKERS = 10  # 浏览器测试不能太高，避免资源耗尽
TEST_TIMEOUT = 300  # 每个测试5分钟超时


def generate_password():
    """生成随机密码"""
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(random.choices(chars, k=12)) + "A1!"


def generate_name():
    """生成随机姓名"""
    first_names = ["Alex", "Sam", "Jordan", "Casey", "Morgan", "Taylor", "Jamie", "Riley", "Avery", "Quinn"]
    last_names = ["Smith", "Johnson", "Brown", "Davis", "Miller", "Wilson", "Moore", "Taylor", "Anderson", "Thomas"]
    return f"{random.choice(first_names)} {random.choice(last_names)}"


def get_all_mailbox_providers() -> Dict[str, Any]:
    """获取所有邮箱提供商"""
    registry = list_registered("mailbox")
    providers = {}
    
    for driver_type, cls in registry.items():
        if "test" in driver_type.lower() or "mock" in driver_type.lower():
            continue
        # 排除需要特殊配置的服务
        if driver_type in ["local_ms_pool", "local_ms_pool_api", "freemail_api", 
                          "cfworker_api", "cfworker_admin_api", "laoudo_api", "aitre_api"]:
            continue
        providers[driver_type] = cls
    
    return providers


class ParallelWindsurfTester:
    """并行Windsurf注册测试器"""
    
    def __init__(self, max_workers: int = MAX_WORKERS):
        self.max_workers = max_workers
        self.results = []
        self.results_lock = threading.Lock()
        self.completed = 0
        self.total = 0
        
    def test_single_provider(self, provider_name: str, provider_class) -> Dict:
        """测试单个邮箱提供商"""
        result = {
            "provider_name": provider_name,
            "provider_class": provider_class.__name__,
            "email": None,
            "status": "pending",
            "error": None,
            "session_token": None,
            "account_id": None,
            "total_time": 0,
            "step": "init"
        }
        
        start_time = time.time()
        mailbox = None
        account = None
        
        try:
            # 1. 创建邮箱
            result["step"] = "create_email"
            print(f"🚀 [{provider_name}] 开始测试...")
            
            mailbox = provider_class()
            account = mailbox.get_email()
            result["email"] = account.email
            print(f"  ✅ [{provider_name}] 邮箱创建: {account.email}")
            
            # 2. 定义OTP回调函数
            received_code = [None]
            
            def otp_callback():
                """等待并返回OTP"""
                print(f"  📧 [{provider_name}] 等待OTP邮件...")
                try:
                    # 获取当前邮件ID
                    before_ids = mailbox.get_current_ids(account)
                    
                    # 等待验证码（60秒）
                    code = mailbox.wait_for_code(
                        account,
                        keyword="windsurf|verification|code",
                        timeout=60,
                        before_ids=before_ids,
                        code_pattern=r"\d{6}"
                    )
                    received_code[0] = code
                    print(f"  ✅ [{provider_name}] 收到OTP: {code}")
                    return code
                except Exception as e:
                    print(f"  ❌ [{provider_name}] 获取OTP失败: {e}")
                    raise
            
            # 3. 执行Windsurf真实注册
            result["step"] = "windsurf_register"
            print(f"  🌐 [{provider_name}] 启动Windsurf注册...")
            
            password = generate_password()
            name = generate_name()
            
            # 创建注册器（使用headless模式）
            register = WindsurfBrowserRegister(
                headless=True,  # 无头模式
                proxy=None,
                otp_callback=otp_callback,
                log_fn=lambda msg: print(f"    🌐 [{provider_name}] {msg}")
            )
            
            # 执行注册
            reg_result = register.run(
                email=account.email,
                password=password,
                name=name
            )
            
            # 4. 解析结果
            result["status"] = "success"
            result["session_token"] = reg_result.get("session_token")
            result["account_id"] = reg_result.get("account_id")
            result["org_id"] = reg_result.get("org_id")
            result["auth_token"] = reg_result.get("auth_token")
            
            print(f"  🎉 [{provider_name}] 注册成功!")
            print(f"      Session: {result['session_token'][:20]}...")
            
        except Exception as e:
            error_msg = str(e)
            result["status"] = "failed"
            result["error"] = error_msg
            print(f"  ❌ [{provider_name}] 失败 ({result['step']}): {error_msg[:80]}")
        
        finally:
            result["total_time"] = time.time() - start_time
            with self.results_lock:
                self.completed += 1
                self.results.append(result)
        
        return result
    
    def run_parallel_test(self) -> List[Dict]:
        """并行运行所有测试"""
        providers = get_all_mailbox_providers()
        self.total = len(providers)
        
        print("=" * 80)
        print("🔥 Windsurf 真实注册流程 - 多线程并行测试")
        print("=" * 80)
        print(f"⏰ 开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"⚙️  并发配置: {self.max_workers} workers, {TEST_TIMEOUT}s timeout")
        print(f"📊 测试服务商: {self.total} 个")
        print("-" * 80)
        
        # 显示要测试的服务
        for name in sorted(providers.keys()):
            print(f"  • {name}")
        print("=" * 80)
        
        start_time = time.time()
        
        # 使用线程池并行测试
        with ThreadPoolExecutor(max_workers=min(self.max_workers, self.total)) as executor:
            futures = {
                executor.submit(self.test_single_provider, name, cls): name 
                for name, cls in providers.items()
            }
            
            for future in as_completed(futures):
                provider_name = futures[future]
                try:
                    future.result(timeout=TEST_TIMEOUT)
                except Exception as e:
                    print(f"  💥 [{provider_name}] 任务超时或异常: {e}")
        
        total_time = time.time() - start_time
        
        # 统计结果
        print("\n" + "=" * 80)
        print("📊 测试结果汇总")
        print("=" * 80)
        
        successful = [r for r in self.results if r["status"] == "success"]
        failed = [r for r in self.results if r["status"] != "success"]
        
        print(f"\n✅ 注册成功: {len(successful)}/{self.total} ({len(successful)/self.total*100:.1f}%)")
        print(f"❌ 注册失败: {len(failed)}/{self.total} ({len(failed)/self.total*100:.1f}%)")
        print(f"⏱️  总耗时: {total_time:.1f}s")
        print(f"⚡ 平均耗时: {total_time/self.total:.1f}s/服务")
        
        # 成功的服务详情
        if successful:
            print("\n" + "-" * 80)
            print("🎉 成功注册的服务（真正可用）：")
            print("-" * 80)
            for r in sorted(successful, key=lambda x: x["total_time"]):
                print(f"\n  ✅ {r['provider_name']}")
                print(f"     邮箱: {r['email']}")
                print(f"     Session: {r.get('session_token', 'N/A')[:30]}...")
                print(f"     耗时: {r['total_time']:.1f}s")
        
        # 失败的服务分类
        if failed:
            print("\n" + "-" * 80)
            print("❌ 注册失败的服务：")
            print("-" * 80)
            
            # 按失败步骤分类
            step_failures = {}
            for r in failed:
                step = r.get("step", "unknown")
                if step not in step_failures:
                    step_failures[step] = []
                step_failures[step].append(r)
            
            for step, services in sorted(step_failures.items(), key=lambda x: -len(x[1])):
                print(f"\n  📌 失败在 [{step}] 阶段 ({len(services)} 个服务)")
                for r in services[:5]:
                    print(f"    • {r['provider_name']}: {r.get('error', 'N/A')[:60]}")
                if len(services) > 5:
                    print(f"      ... 还有 {len(services) - 5} 个")
        
        return self.results
    
    def save_results(self):
        """保存测试结果"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"windsurf_real_register_test_{timestamp}.json"
        
        data = {
            "timestamp": timestamp,
            "config": {
                "max_workers": self.max_workers,
                "test_timeout": TEST_TIMEOUT
            },
            "summary": {
                "total": len(self.results),
                "successful": len([r for r in self.results if r["status"] == "success"]),
                "failed": len([r for r in self.results if r["status"] != "success"])
            },
            "results": self.results
        }
        
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        print(f"\n💾 详细结果已保存: {filename}")
        return filename


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Windsurf真实注册流程并行测试")
    parser.add_argument("--workers", "-w", type=int, default=MAX_WORKERS, 
                       help=f"并发数 (默认{MAX_WORKERS})")
    parser.add_argument("--timeout", "-t", type=int, default=TEST_TIMEOUT,
                       help=f"超时时间 (默认{TEST_TIMEOUT}s)")
    args = parser.parse_args()
    
    try:
        tester = ParallelWindsurfTester(max_workers=args.workers)
        tester.run_parallel_test()
        tester.save_results()
        
        print("\n" + "=" * 80)
        print("✨ 测试完成!")
        print("=" * 80)
        
    except KeyboardInterrupt:
        print("\n⚠️ 测试被中断")
    except Exception as e:
        print(f"\n💥 测试异常: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
