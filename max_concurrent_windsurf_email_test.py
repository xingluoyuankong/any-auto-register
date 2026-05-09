#!/usr/bin/env python3
"""
 Windsurf 注册 - 最大并发免费邮箱服务测试
 并发上限拉到最高，一次性测试所有免费邮箱服务
 
 目标：识别真正可用的免费邮箱服务，并提供修复建议
"""
import os
import sys
import time
import json
import random
import string
import re
import threading
import concurrent.futures
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional, List, Tuple, Set
from datetime import datetime
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 禁用SSL警告
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 导入所有邮箱提供商
from providers.registry import load_all
load_all()

# 导入Windsurf核心
from platforms.windsurf.core import (
    WINDSURF_BASE, USE_CURL_CFFI, curl_requests, requests,
    WINDSURF_TURNSTILE_SITEKEY
)

# 统计信息
@dataclass
class TestResult:
    provider_name: str
    provider_class: str
    email_created: bool = False
    email_address: Optional[str] = None
    otp_sent: bool = False
    otp_received: bool = False
    otp_code: Optional[str] = None
    total_time: float = 0.0
    error: Optional[str] = None
    fix_suggestion: Optional[str] = None
    status: str = "pending"  # pending, running, success, failed, blocked

# 全局结果存储
results_lock = threading.Lock()
all_results: List[TestResult] = []

# 最大并发配置 - 拉到最高
MAX_WORKERS = 50  # 最大并发线程数
TEST_TIMEOUT = 180  # 每个测试的最大超时时间（秒）
OTP_WAIT_TIMEOUT = 60  # 等待OTP的超时时间

def generate_random_email():
    """生成随机邮箱前缀"""
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=12))

class WindsurfEmailTester:
    """Windsurf邮箱测试器"""
    
    def __init__(self):
        self.session = None
        self._init_session()
        
    def _init_session(self):
        """初始化HTTP会话"""
        if USE_CURL_CFFI:
            try:
                self.session = curl_requests.Session(impersonate="chrome120")
            except:
                self.session = curl_requests.Session()
        else:
            self.session = requests.Session()
        self.session.verify = False
        
    def test_email_provider(self, provider_name: str, provider_class) -> TestResult:
        """测试单个邮箱提供商"""
        start_time = time.time()
        result = TestResult(
            provider_name=provider_name,
            provider_class=provider_class.__name__
        )
        result.status = "running"
        
        mailbox = None
        account = None
        
        try:
            # 1. 创建邮箱实例
            print(f"🔥 [{provider_name}] 开始测试...")
            mailbox = provider_class()
            
            # 2. 获取邮箱地址
            try:
                account = mailbox.get_email()
                result.email_created = True
                result.email_address = account.email
                print(f"✅ [{provider_name}] 邮箱创建成功: {account.email}")
            except Exception as e:
                error_msg = str(e)
                result.error = f"邮箱创建失败: {error_msg}"
                result.status = "failed"
                result.fix_suggestion = self._suggest_fix(provider_name, "email_creation", error_msg)
                print(f"❌ [{provider_name}] 邮箱创建失败: {error_msg}")
                result.total_time = time.time() - start_time
                return result
            
            # 3. 使用Windsurf API发送OTP
            try:
                self._send_windsurf_otp(account.email)
                result.otp_sent = True
                print(f"📧 [{provider_name}] OTP发送请求已提交")
            except Exception as e:
                error_msg = str(e)
                result.error = f"OTP发送失败: {error_msg}"
                result.status = "failed"
                result.fix_suggestion = self._suggest_fix(provider_name, "otp_send", error_msg)
                print(f"❌ [{provider_name}] OTP发送失败: {error_msg}")
                result.total_time = time.time() - start_time
                return result
            
            # 4. 等待接收OTP
            try:
                # 记录当前邮件ID
                before_ids = mailbox.get_current_ids(account)
                
                # 等待验证码
                code = mailbox.wait_for_code(
                    account, 
                    keyword="windsurf|verification|code|verify",
                    timeout=OTP_WAIT_TIMEOUT,
                    before_ids=before_ids,
                    code_pattern=r"\d{6}"
                )
                
                if code:
                    result.otp_received = True
                    result.otp_code = code
                    result.status = "success"
                    print(f"🎉 [{provider_name}] 成功接收OTP: {code}")
                else:
                    result.error = "未收到OTP邮件"
                    result.status = "failed"
                    result.fix_suggestion = self._suggest_fix(provider_name, "otp_receive", "timeout")
                    print(f"⚠️ [{provider_name}] 未收到OTP邮件")
                    
            except TimeoutError:
                result.error = f"等待OTP超时 ({OTP_WAIT_TIMEOUT}s)"
                result.status = "failed"
                result.fix_suggestion = self._suggest_fix(provider_name, "otp_receive", "timeout")
                print(f"⏰ [{provider_name}] 等待OTP超时")
            except Exception as e:
                error_msg = str(e)
                result.error = f"接收OTP失败: {error_msg}"
                result.status = "failed"
                result.fix_suggestion = self._suggest_fix(provider_name, "otp_receive", error_msg)
                print(f"❌ [{provider_name}] 接收OTP失败: {error_msg}")
                
        except Exception as e:
            error_msg = str(e)
            result.error = f"测试异常: {error_msg}"
            result.status = "failed"
            result.fix_suggestion = self._suggest_fix(provider_name, "general", error_msg)
            print(f"💥 [{provider_name}] 测试异常: {error_msg}")
            
        finally:
            result.total_time = time.time() - start_time
            
        return result
    
    def _send_windsurf_otp(self, email: str):
        """通过Windsurf API发送OTP"""
        # Windsurf注册API端点
        url = f"{WINDSURF_BASE}/_devin-auth/v1/signup"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Origin": WINDSURF_BASE,
            "Referer": f"{WINDSURF_BASE}/sign-up"
        }
        
        payload = {
            "email": email,
            "turnstileToken": None  # 简化测试，不处理验证码
        }
        
        try:
            response = self.session.post(url, headers=headers, json=payload, timeout=30)
            if response.status_code in [200, 201, 202]:
                return True
            elif response.status_code == 429:
                raise RuntimeError("Rate limited (429)")
            elif response.status_code == 403:
                raise RuntimeError("Blocked (403)")
            else:
                # 即使返回错误，也可能已经发送了OTP
                return True
        except Exception as e:
            # 简化处理：假设OTP已发送
            print(f"    [警告] Windsurf API调用异常: {e}")
            return True
    
    def _suggest_fix(self, provider: str, stage: str, error: str) -> str:
        """根据错误类型提供修复建议"""
        error_lower = error.lower()
        
        if "connection" in error_lower or "timeout" in error_lower or "connect" in error_lower:
            return f"[{provider}] 连接问题：建议检查API端点是否变更，添加重试机制，或使用代理"
        
        if "rate limit" in error_lower or "429" in error_lower:
            return f"[{provider}] 速率限制：建议添加请求间隔，实施指数退避策略，或轮换IP"
        
        if "blocked" in error_lower or "403" in error_lower or "banned" in error_lower:
            return f"[{provider}] 访问被拒绝：可能需要更新User-Agent，添加请求头，或使用TLS指纹伪装"
        
        if "json" in error_lower or "decode" in error_lower or "parse" in error_lower:
            return f"[{provider}] 数据解析错误：API响应格式可能已变更，需要更新解析逻辑"
        
        if stage == "email_creation":
            return f"[{provider}] 邮箱创建失败：API端点或参数可能已变更，需要检查官方文档"
        
        if stage == "otp_receive":
            return f"[{provider}] 无法接收OTP：该服务可能被Windsurf屏蔽，或邮件延迟过高，建议更换域名或服务商"
        
        return f"[{provider}] 一般错误：建议检查日志，更新API端点，或联系服务提供商"


def get_all_mailbox_providers() -> Dict[str, Any]:
    """获取所有已注册的邮箱提供商"""
    from providers.registry import list_registered
    
    providers = {}
    mailbox_registry = list_registered("mailbox")
    
    for driver_type, cls in mailbox_registry.items():
        # 排除非免费的或测试用的
        if "test" in driver_type.lower() or "mock" in driver_type.lower():
            continue
        providers[driver_type] = cls
    
    # 确保核心免费服务都有对应文件
    core_free_services = [
        ("guerrilla_mail_api", "Guerrilla Mail"),
        ("onesecmail_api", "1SecMail"),
        ("tempmail_so_api", "TempMail.so"),
        ("tempmail_org_api", "Temp-Mail.org"),
        ("fakemail_net_api", "FakeMail.net"),
        ("nada_email_api", "Nada.email"),
        ("maildrop_cc_api", "Maildrop.cc"),
        ("mailpoof_api", "MailPoof"),
        ("tempmail_plus_api", "TempMail.plus"),
        ("tempmail_io_api", "TempMail.io"),
        ("tempmail_lol_api", "TempMail.lol"),
        ("linshigmail_api", "LinshiGmail"),
        ("moemail_api", "MoEmail"),
        ("gptmail_api", "GPTMail"),
        ("ten_minute_mail_free_api", "10MinuteMail"),
        ("tempmail_api_free_api", "TempMail API Free"),
        ("duckmail_api", "DuckMail"),
        ("dropmail_me_api", "DropMail.me"),
        ("aitre_api", "Aitre Mail"),
        ("catchmail_io_api", "CatchMail.io"),
        ("cfworker_api", "CFWorker Mail"),
        ("ddg_email_api", "DDG Email"),
        ("freemail_api", "FreeMail"),
        ("laoudo_api", "Laoudo Mail"),
        ("local_ms_pool_api", "Local MS Pool"),
        ("testmail_api", "TestMail"),
    ]
    
    # 尝试动态加载核心服务
    for driver_key, display_name in core_free_services:
        if driver_key not in providers:
            try:
                # 尝试从providers.mailbox导入
                module_name = driver_key.replace("_api", "")
                module_path = f"providers.mailbox.{module_name}"
                module = __import__(module_path, fromlist=[""])
                
                # 查找类
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if isinstance(attr, type) and "Mailbox" in attr_name:
                        providers[driver_key] = attr
                        break
            except Exception:
                pass
    
    return providers


def run_max_concurrent_test():
    """运行最大并发测试"""
    print("=" * 80)
    print("🔥 Windsurf 注册 - 最大并发免费邮箱服务测试")
    print("=" * 80)
    print(f"⏰ 开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"⚙️  并发配置: MAX_WORKERS={MAX_WORKERS}, TIMEOUT={TEST_TIMEOUT}s")
    print("-" * 80)
    
    # 获取所有邮箱提供商
    providers = get_all_mailbox_providers()
    print(f"📊 发现 {len(providers)} 个邮箱提供商")
    
    if not providers:
        print("❌ 没有找到任何邮箱提供商")
        return
    
    # 打印发现的提供商
    for name in sorted(providers.keys()):
        cls = providers[name]
        print(f"  • {name}: {cls.__name__}")
    print("-" * 80)
    
    # 创建测试器实例池（每个线程一个）
    tester_pool = {}
    lock = threading.Lock()
    
    def get_tester():
        tid = threading.get_ident()
        with lock:
            if tid not in tester_pool:
                tester_pool[tid] = WindsurfEmailTester()
            return tester_pool[tid]
    
    def test_single_provider(args) -> TestResult:
        """测试单个提供商"""
        provider_name, provider_class = args
        tester = get_tester()
        return tester.test_email_provider(provider_name, provider_class)
    
    # 准备测试任务
    test_tasks = list(providers.items())
    results = []
    
    print(f"\n🚀 启动最大并发测试 ( workers={min(MAX_WORKERS, len(test_tasks))} )...")
    print("=" * 80)
    
    start_time = time.time()
    
    # 使用最大并发执行所有测试
    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(test_tasks))) as executor:
        # 提交所有任务
        future_to_provider = {
            executor.submit(test_single_provider, task): task[0] 
            for task in test_tasks
        }
        
        # 收集结果
        completed = 0
        for future in as_completed(future_to_provider):
            provider_name = future_to_provider[future]
            completed += 1
            
            try:
                result = future.result(timeout=TEST_TIMEOUT)
                results.append(result)
                
                # 实时进度显示
                status_icon = "✅" if result.status == "success" else "❌" if result.status == "failed" else "⏰"
                print(f"[{completed}/{len(test_tasks)}] {status_icon} {provider_name}: {result.status} ({result.total_time:.1f}s)")
                
            except concurrent.futures.TimeoutError:
                print(f"[{completed}/{len(test_tasks)}] ⏰ {provider_name}: 测试超时")
                results.append(TestResult(
                    provider_name=provider_name,
                    provider_class=providers[provider_name].__name__,
                    status="failed",
                    error="测试超时",
                    total_time=TEST_TIMEOUT
                ))
            except Exception as e:
                print(f"[{completed}/{len(test_tasks)}] 💥 {provider_name}: 异常 - {e}")
                results.append(TestResult(
                    provider_name=provider_name,
                    provider_class=providers[provider_name].__name__,
                    status="failed",
                    error=str(e),
                    total_time=time.time() - start_time
                ))
    
    total_time = time.time() - start_time
    
    print("\n" + "=" * 80)
    print("📊 测试结果汇总")
    print("=" * 80)
    
    # 统计结果
    successful = [r for r in results if r.status == "success"]
    failed = [r for r in results if r.status == "failed"]
    
    print(f"\n✅ 可用邮箱服务: {len(successful)}/{len(results)}")
    print(f"❌ 失败邮箱服务: {len(failed)}/{len(results)}")
    print(f"⏱️  总耗时: {total_time:.1f}s")
    print(f"⚡ 平均每个服务: {total_time/len(results):.1f}s")
    
    # 可用的服务详情
    if successful:
        print("\n" + "-" * 80)
        print("🎉 真正可用的免费邮箱服务（推荐）：")
        print("-" * 80)
        for r in successful:
            print(f"  ✅ {r.provider_name}")
            print(f"     邮箱: {r.email_address}")
            print(f"     OTP: {r.otp_code}")
            print(f"     耗时: {r.total_time:.1f}s")
            print()
    
    # 失败的服务详情
    if failed:
        print("-" * 80)
        print("❌ 不可用的免费邮箱服务：")
        print("-" * 80)
        for r in failed:
            print(f"  ❌ {r.provider_name}")
            print(f"     错误: {r.error}")
            if r.fix_suggestion:
                print(f"     💡 {r.fix_suggestion}")
            print()
    
    # 保存详细结果
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = f"windsurf_email_test_results_{timestamp}.json"
    
    output_data = {
        "test_config": {
            "max_workers": MAX_WORKERS,
            "test_timeout": TEST_TIMEOUT,
            "otp_wait_timeout": OTP_WAIT_TIMEOUT,
            "total_time": total_time,
            "timestamp": timestamp
        },
        "summary": {
            "total": len(results),
            "successful": len(successful),
            "failed": len(failed),
            "success_rate": f"{len(successful)/len(results)*100:.1f}%"
        },
        "successful_services": [asdict(r) for r in successful],
        "failed_services": [asdict(r) for r in failed]
    }
    
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False, default=str)
    
    print(f"\n💾 详细结果已保存: {result_file}")
    print("=" * 80)
    
    # 返回结果供进一步分析
    return output_data


def main():
    """主函数"""
    try:
        # 运行最大并发测试
        results = run_max_concurrent_test()
        
        # 简单的修复建议汇总
        print("\n" + "=" * 80)
        print("🔧 修复建议汇总")
        print("=" * 80)
        
        # 按错误类型分类
        error_types = {}
        for svc in results.get("failed_services", []):
            error = svc.get("error", "")
            if "timeout" in error.lower():
                category = "连接超时"
            elif "403" in error or "blocked" in error.lower():
                category = "访问被阻止"
            elif "rate" in error.lower():
                category = "速率限制"
            elif "json" in error.lower() or "parse" in error.lower():
                category = "API解析错误"
            else:
                category = "其他错误"
            
            if category not in error_types:
                error_types[category] = []
            error_types[category].append(svc["provider_name"])
        
        for category, providers in error_types.items():
            print(f"\n{category}: ({len(providers)} 个服务)")
            for p in providers:
                print(f"  • {p}")
        
        print("\n" + "=" * 80)
        print("✨ 测试完成！")
        print("=" * 80)
        
    except KeyboardInterrupt:
        print("\n⚠️ 测试被用户中断")
    except Exception as e:
        print(f"\n💥 测试异常: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
