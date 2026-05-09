#!/usr/bin/env python3
"""
多线程并行平台测试脚本
一次性尝试更多可能，快速找到根本问题并彻底解决
"""
import os
import sys
import time
import threading
import traceback
import json
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed, wait
from queue import Queue, Empty
from typing import Dict, List, Tuple, Any
import logging

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver
from core.base_mailbox import create_mailbox
from core.base_sms import create_sms_provider
from core.base_proxy import create_proxy_provider

# 导入所有平台
from platforms.tavily.core import TavilyRegister
from platforms.cerebras.core import CerebrasRegister

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(threadName)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class ParallelPlatformTester:
    """并行平台测试器"""
    
    def __init__(self):
        self.results = {}
        self.start_time = datetime.now()
        self.lock = threading.Lock()
        self.result_queue = Queue()
        
        # 测试配置
        self.mailbox_providers = [
            "temp_mail_api_new",
            "maildrop_cc_api", 
            "guerrilla_mail_free",
            "ten_minute_mail_free",
            "tempmail_api_free_api"
        ]
        
        self.captcha_providers = [
            "image_captcha_solver_free_api",
            "ai_captcha_bypass_api",
            "nopecha_free_api",
            "buster_free_api"
        ]
        
        self.platforms = {
            "tavily": TavilyRegister,
            "cerebras": CerebrasRegister,
        }
        
        logger.info(f"初始化完成，邮箱提供商: {len(self.mailbox_providers)}, 验证码提供商: {len(self.captcha_providers)}, 平台: {len(self.platforms)}")
    
    def log(self, message: str, thread_name: str = None):
        """线程安全日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        thread_info = f"[{thread_name}] " if thread_name else ""
        print(f"[{timestamp}] {thread_info}{message}")
    
    def test_mailbox_provider(self, provider_key: str, thread_name: str) -> Dict[str, Any]:
        """测试邮箱提供商"""
        result = {
            "provider": provider_key,
            "status": "unknown",
            "email": None,
            "error": None,
            "test_time": 0,
            "thread": thread_name
        }
        
        start_time = time.time()
        
        try:
            self.log(f"📧 测试邮箱提供商: {provider_key}", thread_name)
            mailbox = create_mailbox(provider_key, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            # 测试邮箱是否可用
            self.log(f"📧 获取邮箱成功: {email}", thread_name)
            
            # 简单的邮箱可用性测试
            current_ids = mailbox.get_current_ids(email_account)
            self.log(f"📧 邮箱状态检查完成，当前邮件数: {len(current_ids)}", thread_name)
            
            result.update({
                "status": "success",
                "email": email,
                "current_ids": len(current_ids)
            })
            
        except Exception as e:
            error_msg = f"邮箱提供商 {provider_key} 测试失败: {str(e)}"
            self.log(f"❌ {error_msg}", thread_name)
            result.update({
                "status": "failed",
                "error": error_msg,
                "traceback": traceback.format_exc()
            })
        
        result["test_time"] = time.time() - start_time
        return result
    
    def test_captcha_provider(self, provider_key: str, thread_name: str) -> Dict[str, Any]:
        """测试验证码提供商"""
        result = {
            "provider": provider_key,
            "status": "unknown",
            "token": None,
            "error": None,
            "test_time": 0,
            "thread": thread_name
        }
        
        start_time = time.time()
        
        try:
            self.log(f"🔐 测试验证码提供商: {provider_key}", thread_name)
            captcha_solver = create_captcha_solver(provider_key, {})
            
            # 测试文本验证码
            token = captcha_solver.solve_captcha("text")
            self.log(f"🔐 文本验证码解决成功: {token.get('solution', 'N/A')}", thread_name)
            
            result.update({
                "status": "success",
                "token": token.get('solution', ''),
                "confidence": token.get('confidence', 0),
                "method": token.get('method', 'unknown')
            })
            
        except Exception as e:
            error_msg = f"验证码提供商 {provider_key} 测试失败: {str(e)}"
            self.log(f"❌ {error_msg}", thread_name)
            result.update({
                "status": "failed",
                "error": error_msg,
                "traceback": traceback.format_exc()
            })
        
        result["test_time"] = time.time() - start_time
        return result
    
    def test_platform_registration(self, platform_name: str, platform_class, 
                                 mailbox_provider: str, captcha_provider: str, thread_name: str) -> Dict[str, Any]:
        """测试平台注册流程"""
        result = {
            "platform": platform_name,
            "mailbox_provider": mailbox_provider,
            "captcha_provider": captcha_provider,
            "status": "unknown",
            "email": None,
            "api_key": None,
            "error": None,
            "test_time": 0,
            "steps": {},
            "thread": thread_name
        }
        
        start_time = time.time()
        
        try:
            self.log(f"🚀 测试平台注册: {platform_name} (邮箱: {mailbox_provider}, 验证码: {captcha_provider})", thread_name)
            
            # 1. 初始化组件
            executor = ProtocolExecutor()
            captcha_solver = create_captcha_solver(captcha_provider, {})
            mailbox = create_mailbox(mailbox_provider, {})
            
            # 2. 获取邮箱
            email_account = mailbox.get_email()
            email = email_account.email
            result["email"] = email
            self.log(f"📧 获取邮箱: {email}", thread_name)
            
            # 3. 初始化平台注册器
            if platform_name == "tavily":
                platform = platform_class(executor, captcha_solver, self.log)
            elif platform_name == "cerebras":
                platform = platform_class(executor=executor, log_fn=lambda msg: self.log(msg, thread_name))
            else:
                platform = platform_class(executor, captcha_solver, self.log)
            
            # 4. 执行注册流程
            self.log(f"🔄 开始执行 {platform_name} 注册流程", thread_name)
            
            if platform_name == "tavily":
                # Tavily完整注册流程
                result["steps"]["authorize"] = "running"
                state = platform.step1_authorize()
                result["steps"]["authorize"] = "success"
                self.log(f"✅ Step 1: 授权完成", thread_name)
                
                result["steps"]["captcha"] = "running"
                captcha_token = platform.step2_solve_captcha()
                result["steps"]["captcha"] = "success"
                self.log(f"✅ Step 2: 验证码解决完成", thread_name)
                
                result["steps"]["email"] = "running"
                challenge_state = platform.step3_submit_email(email, state, captcha_token)
                result["steps"]["email"] = "success"
                self.log(f"✅ Step 3: 邮箱提交完成", thread_name)
                
                result["steps"]["otp"] = "running"
                self.log(f"⏳ 等待OTP验证码...", thread_name)
                otp = mailbox.wait_for_code(email_account, keyword="tavily", timeout=60)
                result["steps"]["otp"] = "success"
                self.log(f"✅ Step 4: OTP获取完成: {otp}", thread_name)
                
                result["steps"]["otp_submit"] = "running"
                otp_state = platform.step4_submit_otp(otp, challenge_state)
                result["steps"]["otp_submit"] = "success"
                self.log(f"✅ Step 5: OTP提交完成", thread_name)
                
                result["steps"]["password"] = "running"
                password = "TestPassword123!"
                pw_state = platform.step5_submit_password(email, password, pw_state)
                result["steps"]["password"] = "success"
                self.log(f"✅ Step 6: 密码设置完成", thread_name)
                
                result["steps"]["complete"] = "running"
                api_key = platform.step6_resume_and_get_key(pw_state)
                result["steps"]["complete"] = "success"
                self.log(f"✅ Step 7: 注册完成", thread_name)
                
                if api_key:
                    result["api_key"] = api_key
                    result["status"] = "success"
                    self.log(f"🎉 {platform_name} 注册成功! API密钥: {api_key}", thread_name)
                else:
                    result["status"] = "failed"
                    result["error"] = "未获取到API密钥"
                    self.log(f"❌ {platform_name} 注册失败: 未获取到API密钥", thread_name)
                    
            elif platform_name == "cerebras":
                # Cerebras注册流程（简化版测试）
                result["steps"]["init"] = "success"
                self.log(f"✅ Cerebras初始化完成", thread_name)
                
                # 这里可以添加具体的Cerebras注册流程
                result["status"] = "partial"
                result["note"] = "Cerebras流程需要进一步实现"
                self.log(f"⏳ Cerebras流程部分完成", thread_name)
            
        except Exception as e:
            error_msg = f"{platform_name} 注册异常: {str(e)}"
            self.log(f"❌ {error_msg}", thread_name)
            result.update({
                "status": "error",
                "error": error_msg,
                "traceback": traceback.format_exc()
            })
        
        result["test_time"] = time.time() - start_time
        return result
    
    def run_parallel_tests(self):
        """运行并行测试"""
        self.log("🚀 开始并行测试")
        
        # 创建线程池
        max_workers = 20  # 增加并发数
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []
            
            # 1. 并行测试所有邮箱提供商
            self.log("📧 开始并行测试邮箱提供商...")
            for provider in self.mailbox_providers:
                thread_name = f"Mailbox-{provider[:8]}"
                future = executor.submit(self.test_mailbox_provider, provider, thread_name)
                futures.append(("mailbox", provider, future))
            
            # 2. 并行测试所有验证码提供商
            self.log("🔐 开始并行测试验证码提供商...")
            for provider in self.captcha_providers:
                thread_name = f"Captcha-{provider[:8]}"
                future = executor.submit(self.test_captcha_provider, provider, thread_name)
                futures.append(("captcha", provider, future))
            
            # 3. 并行测试所有平台注册组合
            self.log("🚀 开始并行测试平台注册组合...")
            working_mailboxes = []
            working_captchas = []
            
            # 等待邮箱和验证码测试完成，获取可用的提供商
            mailbox_futures = [f for t, p, f in futures if t == "mailbox"]
            captcha_futures = [f for t, p, f in futures if t == "captcha"]
            
            # 等待邮箱测试完成
            for future in as_completed(mailbox_futures):
                for test_type, provider, f in futures:
                    if f == future:
                        try:
                            result = f.result()
                            if result["status"] == "success":
                                working_mailboxes.append(provider)
                                self.log(f"✅ 发现可用邮箱提供商: {provider}")
                        except Exception as e:
                            self.log(f"❌ 邮箱提供商测试异常: {provider} - {e}")
            
            # 等待验证码测试完成
            for future in as_completed(captcha_futures):
                for test_type, provider, f in futures:
                    if f == future:
                        try:
                            result = f.result()
                            if result["status"] == "success":
                                working_captchas.append(provider)
                                self.log(f"✅ 发现可用验证码提供商: {provider}")
                        except Exception as e:
                            self.log(f"❌ 验证码提供商测试异常: {provider} - {e}")
            
            # 4. 并行测试平台注册组合
            if working_mailboxes and working_captchas:
                self.log(f"🚀 开始测试平台注册组合 (可用邮箱: {len(working_mailboxes)}, 可用验证码: {len(working_captchas)})")
                
                for platform_name, platform_class in self.platforms.items():
                    for mailbox_provider in working_mailboxes[:3]:  # 限制组合数量
                        for captcha_provider in working_captchas[:2]:  # 限制组合数量
                            thread_name = f"Platform-{platform_name}-{mailbox_provider[:6]}-{captcha_provider[:6]}"
                            future = executor.submit(
                                self.test_platform_registration,
                                platform_name, platform_class, 
                                mailbox_provider, captcha_provider, thread_name
                            )
                            futures.append(("platform", f"{platform_name}-{mailbox_provider}-{captcha_provider}", future))
            else:
                self.log("⚠️ 没有可用的邮箱或验证码提供商，跳过平台注册测试")
            
            # 等待所有任务完成
            self.log("⏳ 等待所有测试任务完成...")
            completed_count = 0
            for test_type, test_name, future in futures:
                try:
                    result = future.result(timeout=300)  # 5分钟超时
                    with self.lock:
                        if test_type not in self.results:
                            self.results[test_type] = {}
                        self.results[test_type][test_name] = result
                    completed_count += 1
                    self.log(f"✅ 测试完成: {test_type}/{test_name} ({completed_count}/{len(futures)})")
                except Exception as e:
                    self.log(f"❌ 测试超时或异常: {test_type}/{test_name} - {e}")
                    with self.lock:
                        if test_type not in self.results:
                            self.results[test_type] = {}
                        self.results[test_type][test_name] = {
                            "status": "timeout",
                            "error": str(e)
                        }
        
        self.log("🎉 所有并行测试完成")
        self.analyze_results()
    
    def analyze_results(self):
        """分析测试结果"""
        self.log("📊 分析测试结果...")
        
        # 统计结果
        stats = {
            "mailbox": {"total": 0, "success": 0, "failed": 0, "error": 0},
            "captcha": {"total": 0, "success": 0, "failed": 0, "error": 0},
            "platform": {"total": 0, "success": 0, "failed": 0, "error": 0, "partial": 0}
        }
        
        # 分析邮箱提供商
        if "mailbox" in self.results:
            for provider, result in self.results["mailbox"].items():
                stats["mailbox"]["total"] += 1
                status = result.get("status", "unknown")
                if status in stats["mailbox"]:
                    stats["mailbox"][status] += 1
                    
                if status == "success":
                    self.log(f"✅ 邮箱提供商可用: {provider} - {result.get('email', '')}")
                else:
                    self.log(f"❌ 邮箱提供商不可用: {provider} - {result.get('error', '')}")
        
        # 分析验证码提供商
        if "captcha" in self.results:
            for provider, result in self.results["captcha"].items():
                stats["captcha"]["total"] += 1
                status = result.get("status", "unknown")
                if status in stats["captcha"]:
                    stats["captcha"][status] += 1
                    
                if status == "success":
                    self.log(f"✅ 验证码提供商可用: {provider} - 置信度: {result.get('confidence', 0):.2f}")
                else:
                    self.log(f"❌ 验证码提供商不可用: {provider} - {result.get('error', '')}")
        
        # 分析平台注册
        successful_registrations = []
        if "platform" in self.results:
            for test_name, result in self.results["platform"].items():
                stats["platform"]["total"] += 1
                status = result.get("status", "unknown")
                if status in stats["platform"]:
                    stats["platform"][status] += 1
                    
                if status == "success":
                    successful_registrations.append({
                        "test_name": test_name,
                        "platform": result.get("platform"),
                        "email": result.get("email"),
                        "api_key": result.get("api_key"),
                        "mailbox_provider": result.get("mailbox_provider"),
                        "captcha_provider": result.get("captcha_provider")
                    })
                    self.log(f"🎉 平台注册成功: {test_name} - API: {result.get('api_key', '')[:10]}...")
                else:
                    self.log(f"❌ 平台注册失败: {test_name} - {result.get('error', '')}")
        
        # 输出总结
        self.log("=" * 80)
        self.log("📊 测试结果总结")
        self.log("=" * 80)
        
        self.log(f"📧 邮箱提供商: 总计 {stats['mailbox']['total']}, 成功 {stats['mailbox']['success']}, 失败 {stats['mailbox']['failed']}")
        self.log(f"🔐 验证码提供商: 总计 {stats['captcha']['total']}, 成功 {stats['captcha']['success']}, 失败 {stats['captcha']['failed']}")
        self.log(f"🚀 平台注册: 总计 {stats['platform']['total']}, 成功 {stats['platform']['success']}, 部分 {stats['platform']['partial']}, 失败 {stats['platform']['failed']}")
        
        if successful_registrations:
            self.log(f"🎉 成功注册数量: {len(successful_registrations)}")
            for reg in successful_registrations:
                self.log(f"   - {reg['platform']}: {reg['email']} (邮箱: {reg['mailbox_provider']}, 验证码: {reg['captcha_provider']})")
        
        # 保存详细结果
        self.save_results()
        
        # 返回是否找到可用的组合
        return stats["mailbox"]["success"] > 0 and stats["captcha"]["success"] > 0 and len(successful_registrations) > 0
    
    def save_results(self):
        """保存测试结果"""
        results_file = f"parallel_test_results_{self.start_time.strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump({
                'start_time': self.start_time.isoformat(),
                'end_time': datetime.now().isoformat(),
                'test_config': {
                    'mailbox_providers': self.mailbox_providers,
                    'captcha_providers': self.captcha_providers,
                    'platforms': list(self.platforms.keys())
                },
                'results': self.results
            }, f, indent=2, ensure_ascii=False)
        
        self.log(f"📁 详细结果已保存到: {results_file}")


def main():
    """主函数"""
    print("🚀 多线程并行平台测试器")
    print("=" * 80)
    
    tester = ParallelPlatformTester()
    
    try:
        success = tester.run_parallel_tests()
        if success:
            print("\n🎉 发现可用的注册组合!")
            return 0
        else:
            print("\n⚠️ 未找到完全可用的注册组合，但已收集详细信息")
            return 1
    except KeyboardInterrupt:
        print("\n⏹️ 测试被用户中断")
        return 2
    except Exception as e:
        print(f"\n💥 测试器异常: {e}")
        traceback.print_exc()
        return 3


if __name__ == "__main__":
    sys.exit(main())
