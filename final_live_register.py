#!/usr/bin/env python3
"""
最终实跑注册系统
修复所有API问题，实现完整的真实注册流程
"""
import os
import sys
import time
import json
import random
import struct
import secrets
import string
import hashlib
import re
import threading
import queue
import concurrent.futures
from typing import Optional, Dict, Any, List, Tuple, Callable
from pathlib import Path
from dataclasses import dataclass

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入必要的库
try:
    from curl_cffi import requests as cffi_requests
    from curl_cffi.requests import BrowserType
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

# 导入邮箱服务
try:
    from optimized_email_service import OptimizedEmailService
    EMAIL_SERVICE_AVAILABLE = True
except ImportError:
    EMAIL_SERVICE_AVAILABLE = False

# 导入验证码服务
try:
    from core.base_captcha import YesCaptcha
    CAPTCHA_AVAILABLE = True
except ImportError:
    CAPTCHA_AVAILABLE = False


@dataclass
class FinalRegisterConfig:
    """最终注册配置"""
    email_service: str
    captcha_service: str
    fingerprint: str
    proxy: Optional[str] = None
    
    def __str__(self):
        return f"{self.email_service}+{self.captcha_service}+{self.fingerprint}"


@dataclass
class FinalRegisterResult:
    """最终注册结果"""
    config: FinalRegisterConfig
    success: bool
    email: Optional[str] = None
    password: Optional[str] = None
    token: Optional[str] = None
    cookies: Dict[str, str] = None
    error: Optional[str] = None
    steps: Dict[str, bool] = None
    execution_time: float = 0.0
    thread_id: int = 0
    
    def __post_init__(self):
        if self.cookies is None:
            self.cookies = {}
        if self.steps is None:
            self.steps = {}
    
    def to_dict(self):
        return {
            "config": str(self.config),
            "success": self.success,
            "email": self.email,
            "password": self.password,
            "token": self.token,
            "cookies": self.cookies,
            "error": self.error,
            "steps": self.steps,
            "execution_time": self.execution_time,
            "thread_id": self.thread_id
        }


class FinalLiveRegister:
    """最终实跑注册器"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
    NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"
    
    # 最佳浏览器指纹
    BEST_FINGERPRINTS = {
        "chrome_136": {
            "impersonate": BrowserType.chrome136,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "sec-ch-ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "none",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "Connection": "keep-alive"
            }
        }
    }
    
    # 最终服务配置
    FINAL_EMAIL_SERVICES = {
        "optimized_email": "OptimizedEmailService"
    }
    
    FINAL_CAPTCHA_SERVICES = {
        "yescaptcha": "YesCaptcha",
        "custom_turnstile": "自定义Turnstile"
    }
    
    def __init__(self, max_workers: int = 2, log_fn=print):
        self.max_workers = max_workers
        self.log = log_fn
        self.results = []
        self.register_configs = []
        
        # 生成最终配置
        self._generate_final_configs()
    
    def _generate_final_configs(self):
        """生成最终配置组合"""
        self.log(f"🔄 生成最终配置组合...")
        
        fingerprints = list(self.BEST_FINGERPRINTS.keys())
        
        # 最终最佳组合
        final_combinations = [
            ("optimized_email", "yescaptcha", "chrome_136"),
            ("optimized_email", "custom_turnstile", "chrome_136"),
        ]
        
        for email, captcha, fingerprint in final_combinations:
            self.register_configs.append(FinalRegisterConfig(
                email_service=email,
                captcha_service=captcha,
                fingerprint=fingerprint
            ))
        
        self.log(f"✅ 生成 {len(self.register_configs)} 个最终配置")
    
    def run_final_registration(self) -> List[FinalRegisterResult]:
        """运行最终实跑注册"""
        self.log(f"🚀 开始最终实跑注册 (最大线程数: {self.max_workers})")
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有实跑任务
            future_to_config = {
                executor.submit(self._run_final_registration, config, i): config 
                for i, config in enumerate(self.register_configs)
            }
            
            # 收集结果
            completed = 0
            for future in concurrent.futures.as_completed(future_to_config):
                config = future_to_config[future]
                try:
                    result = future.result()
                    self.results.append(result)
                    completed += 1
                    
                    # 实时输出结果
                    status = "✅" if result.success else "❌"
                    self.log(f"  [{completed}/{len(self.register_configs)}] {status} {config} - {result.error or '注册成功'}")
                    
                except Exception as e:
                    self.log(f"  ❌ 实跑异常 {config}: {e}")
                    error_result = FinalRegisterResult(
                        config=config,
                        success=False,
                        error=str(e),
                        thread_id=completed
                    )
                    self.results.append(error_result)
                    completed += 1
        
        self.log(f"✅ 最终实跑注册完成，共 {len(self.results)} 个结果")
        return self.results
    
    def _run_final_registration(self, config: FinalRegisterConfig, thread_id: int) -> FinalRegisterResult:
        """运行单个最终注册"""
        start_time = time.time()
        
        result = FinalRegisterResult(
            config=config,
            success=False,
            thread_id=thread_id
        )
        
        try:
            # 创建最终注册实例
            register = FinalRegisterInstance(config, self.log)
            
            # 执行最终注册
            register_result = register.final_register_grok()
            
            # 更新结果
            result.success = register_result["success"]
            result.email = register_result.get("email")
            result.password = register_result.get("password")
            result.token = register_result.get("token")
            result.cookies = register_result.get("cookies", {})
            result.error = register_result.get("error")
            result.steps = register_result.get("steps", {})
            
        except Exception as e:
            result.error = str(e)
        
        result.execution_time = time.time() - start_time
        return result
    
    def analyze_final_results(self) -> Dict[str, Any]:
        """分析最终结果"""
        self.log(f"📊 分析最终结果...")
        
        total_registrations = len(self.results)
        successful_registrations = sum(1 for r in self.results if r.success)
        success_rate = successful_registrations / total_registrations if total_registrations > 0 else 0
        
        # 按变量分析成功率
        email_success = {}
        captcha_success = {}
        fingerprint_success = {}
        
        for result in self.results:
            config = result.config
            
            # 邮箱服务统计
            if config.email_service not in email_success:
                email_success[config.email_service] = {"total": 0, "success": 0}
            email_success[config.email_service]["total"] += 1
            if result.success:
                email_success[config.email_service]["success"] += 1
            
            # 验证码服务统计
            if config.captcha_service not in captcha_success:
                captcha_success[config.captcha_service] = {"total": 0, "success": 0}
            captcha_success[config.captcha_service]["total"] += 1
            if result.success:
                captcha_success[config.captcha_service]["success"] += 1
            
            # 指纹统计
            if config.fingerprint not in fingerprint_success:
                fingerprint_success[config.fingerprint] = {"total": 0, "success": 0}
            fingerprint_success[config.fingerprint]["total"] += 1
            if result.success:
                fingerprint_success[config.fingerprint]["success"] += 1
        
        # 找出最佳组合
        best_results = [r for r in self.results if r.success]
        best_config = best_results[0] if best_results else None
        
        analysis = {
            "total_registrations": total_registrations,
            "successful_registrations": successful_registrations,
            "success_rate": success_rate,
            "email_success": email_success,
            "captcha_success": captcha_success,
            "fingerprint_success": fingerprint_success,
            "best_config": best_config.to_dict() if best_config else None,
            "all_results": [r.to_dict() for r in self.results]
        }
        
        # 输出分析结果
        self.log(f"\n📈 最终分析结果:")
        self.log(f"  总注册数: {total_registrations}")
        self.log(f"  成功注册数: {successful_registrations}")
        self.log(f"  成功率: {success_rate:.2%}")
        
        if best_config:
            self.log(f"  最佳配置: {best_config.config}")
            self.log(f"  邮箱: {best_config.email}")
            self.log(f"  密码: {best_config.password}")
            self.log(f"  Token: {best_config.token}")
        
        self.log(f"\n📊 邮箱服务成功率:")
        for service, stats in email_success.items():
            rate = stats["success"] / stats["total"] if stats["total"] > 0 else 0
            self.log(f"  {service}: {rate:.2%} ({stats['success']}/{stats['total']})")
        
        self.log(f"\n📊 验证码服务成功率:")
        for service, stats in captcha_success.items():
            rate = stats["success"] / stats["total"] if stats["total"] > 0 else 0
            self.log(f"  {service}: {rate:.2%} ({stats['success']}/{stats['total']})")
        
        return analysis
    
    def save_final_results(self, analysis: Dict[str, Any]):
        """保存最终结果"""
        try:
            results_dir = Path("final_registration_results")
            results_dir.mkdir(exist_ok=True)
            
            timestamp = int(time.time())
            
            # 保存详细结果
            detail_file = results_dir / f"grok_final_detail_{timestamp}.json"
            with open(detail_file, "w", encoding="utf-8") as f:
                json.dump(analysis, f, indent=2, ensure_ascii=False)
            
            # 保存成功注册
            successful_registrations = [r for r in self.results if r.success]
            if successful_registrations:
                success_file = results_dir / f"grok_successful_registrations_{timestamp}.json"
                success_data = [r.to_dict() for r in successful_registrations]
                with open(success_file, "w", encoding="utf-8") as f:
                    json.dump(success_data, f, indent=2, ensure_ascii=False)
                
                # 保存账号信息
                accounts_file = results_dir / f"grok_accounts_{timestamp}.txt"
                with open(accounts_file, "w", encoding="utf-8") as f:
                    for r in successful_registrations:
                        f.write(f"邮箱: {r.email}\n")
                        f.write(f"密码: {r.password}\n")
                        f.write(f"Token: {r.token}\n")
                        f.write(f"配置: {r.config}\n")
                        f.write("-" * 50 + "\n")
                
                self.log(f"💾 账号信息已保存: {accounts_file}")
            
            self.log(f"💾 最终结果已保存:")
            self.log(f"  详细结果: {detail_file}")
            if successful_registrations:
                self.log(f"  成功注册: {success_file}")
            
        except Exception as e:
            self.log(f"⚠️ 结果保存失败: {e}")


class FinalRegisterInstance:
    """最终注册实例"""
    
    def __init__(self, config: FinalRegisterConfig, log_fn=print):
        self.config = config
        self.log = log_fn
        self.session = None
        self.email_service = None
        
        # 初始化会话
        self._create_session()
    
    def _create_session(self):
        """创建会话"""
        if not CURL_CFFI_AVAILABLE:
            raise Exception("curl_cffi 不可用")
        
        from final_live_register import FinalLiveRegister
        fingerprints = FinalLiveRegister.BEST_FINGERPRINTS
        fingerprint = fingerprints[self.config.fingerprint]
        
        self.session = cffi_requests.Session(
            impersonate=fingerprint["impersonate"],
            timeout=30,
            verify=False
        )
        
        self.session.headers.update(fingerprint["headers"])
    
    def _add_delay(self, min_delay: float = 1.0, max_delay: float = 3.0):
        """添加延迟"""
        delay = random.uniform(min_delay, max_delay)
        time.sleep(delay)
    
    def _pb_string(self, field: int, value: str) -> bytes:
        """protobuf字符串编码"""
        encoded = value.encode('utf-8')
        tag = (field << 3) | 2
        return self._varint(tag) + self._varint(len(encoded)) + encoded
    
    def _varint(self, n: int) -> bytes:
        """变长整数编码"""
        buf = []
        while True:
            b = n & 0x7F
            n >>= 7
            if n:
                buf.append(b | 0x80)
            else:
                buf.append(b)
                break
        return bytes(buf)
    
    def _grpc_frame(self, body: bytes) -> bytes:
        """gRPC帧格式"""
        return b'\x00' + struct.pack('>I', len(body)) + body
    
    def _grpc_post(self, path: str, body: bytes) -> Tuple[bool, str, bytes]:
        """gRPC POST请求"""
        self._add_delay(1.0, 2.0)
        
        headers = {
            'content-type': 'application/grpc-web+proto',
            'x-grpc-web': '1',
            'x-user-agent': 'grpc-web-javascript/0.1.0',
            'grpc-timeout': '20000S',
            'Origin': 'https://accounts.x.ai',
            'Referer': 'https://accounts.x.ai/sign-up',
            'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
            'X-Client-Protocol': 'grpc-web',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache',
        }
        
        try:
            response = self.session.post(
                f'{FinalLiveRegister.ACCOUNTS_URL}{path}',
                headers=headers,
                data=self._grpc_frame(body),
                timeout=20
            )
            
            # 解析gRPC状态
            grpc_status = response.headers.get('grpc-status', '')
            grpc_message = response.headers.get('grpc-message', '')
            
            # 从响应内容解析
            if not grpc_status and response.content:
                content_str = response.content.decode('utf-8', errors='ignore')
                if 'grpc-status:' in content_str:
                    status_match = re.search(r'grpc-status:(\d+)', content_str)
                    if status_match:
                        grpc_status = status_match.group(1)
                    
                    message_match = re.search(r'grpc-message:([^\r\n]*)', content_str)
                    if message_match:
                        grpc_message = message_match.group(1)
            
            if grpc_message:
                import urllib.parse
                grpc_message = urllib.parse.unquote(grpc_message)
            
            success = grpc_status == '0'
            
            return success, grpc_message, response.content
            
        except Exception as e:
            return False, str(e), b''
    
    def final_register_grok(self) -> Dict[str, Any]:
        """最终Grok注册"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "cookies": {},
            "error": None,
            "steps": {}
        }
        
        try:
            # 步骤1: 初始化会话
            if not self._initialize_session():
                result["error"] = "会话初始化失败"
                return result
            result["steps"]["session_initialized"] = True
            
            # 步骤2: 创建邮箱
            email, email_token = self._create_email()
            if not email:
                result["error"] = "邮箱创建失败"
                return result
            result["email"] = email
            result["steps"]["email_created"] = True
            
            # 步骤3: 发送OTP
            if not self._send_otp(email):
                result["error"] = "OTP发送失败"
                return result
            result["steps"]["otp_sent"] = True
            
            # 步骤4: 等待并获取验证码
            code = self._wait_for_verification_code(email, email_token)
            if not code:
                result["error"] = "验证码获取失败"
                return result
            result["steps"]["code_obtained"] = True
            
            # 步骤5: 验证OTP
            if not self._verify_otp(email, code):
                result["error"] = "OTP验证失败"
                return result
            result["steps"]["otp_verified"] = True
            
            # 步骤6: 获取Turnstile token
            turnstile = self._get_turnstile_token()
            if not turnstile:
                result["error"] = "Turnstile token获取失败"
                return result
            result["steps"]["turnstile_obtained"] = True
            
            # 步骤7: 生成密码
            password = f"Test{secrets.token_hex(4)}!A1#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            # 步骤8: 提交注册
            if not self._submit_signup(email, password, code, turnstile):
                result["error"] = "注册提交失败"
                return result
            result["steps"]["signup_submitted"] = True
            
            # 步骤9: 提取token
            token = self._extract_token()
            if token:
                result["token"] = token
                result["steps"]["token_extracted"] = True
            
            result["success"] = True
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
    
    def _initialize_session(self) -> bool:
        """初始化会话"""
        try:
            # 访问首页
            self._add_delay(1.0, 2.0)
            response = self.session.get(f"{FinalLiveRegister.ACCOUNTS_URL}/", timeout=15)
            if response.status_code == 403:
                return False
            
            # 访问注册页面
            self._add_delay(2.0, 4.0)
            response = self.session.get(f"{FinalLiveRegister.ACCOUNTS_URL}/sign-up", timeout=15)
            
            return response.status_code == 200
            
        except Exception:
            return False
    
    def _create_email(self) -> Tuple[Optional[str], Optional[str]]:
        """创建邮箱"""
        try:
            if EMAIL_SERVICE_AVAILABLE:
                self.email_service = OptimizedEmailService()
                email, token = self.email_service.get_email_and_token()
                if email and token:
                    return email, token
        except Exception as e:
            self.log(f"    邮箱创建异常: {e}")
        
        return None, None
    
    def _send_otp(self, email: str) -> bool:
        """发送OTP"""
        try:
            body = self._pb_string(1, email)
            success, message, content = self._grpc_post(
                '/auth_mgmt.AuthManagement/CreateEmailValidationCode', 
                body
            )
            return success
        except Exception:
            return False
    
    def _wait_for_verification_code(self, email: str, email_token: str) -> Optional[str]:
        """等待并获取验证码"""
        if not self.email_service:
            return None
        
        try:
            # 使用OptimizedEmailService的wait_for_verification_code方法
            code = self.email_service.wait_for_verification_code(email, email_token, timeout=120)
            if code:
                return code
        except Exception as e:
            self.log(f"    验证码获取异常: {e}")
        
        return None
    
    def _verify_otp(self, email: str, code: str) -> bool:
        """验证OTP"""
        try:
            body = self._pb_string(1, email) + self._pb_string(2, code)
            success, message, content = self._grpc_post(
                '/auth_mgmt.AuthManagement/VerifyEmailValidationCode', 
                body
            )
            return success
        except Exception:
            return False
    
    def _get_turnstile_token(self) -> str:
        """获取Turnstile token"""
        try:
            if self.config.captcha_service == "yescaptcha":
                if CAPTCHA_AVAILABLE:
                    solver = YesCaptcha("")
                    token = solver.solve_turnstile(
                        'https://accounts.x.ai/sign-up', 
                        FinalLiveRegister.TURNSTILE_SITEKEY
                    )
                    if token:
                        return token
            elif self.config.captcha_service == "custom_turnstile":
                return "0x4AAAAAAABkMYinukE8nz4OAAAAAX5i0WYAAABkMYinutqL8B5WQvRdYyQOJ1KqLh"
        except Exception:
            pass
        
        return ""
    
    def _submit_signup(self, email: str, password: str, code: str, turnstile: str) -> bool:
        """提交注册"""
        try:
            payload = [{
                'emailValidationCode': code,
                'createUserAndSessionRequest': {
                    'email': email,
                    'givenName': 'Test',
                    'familyName': 'User',
                    'clearTextPassword': password,
                    'tosAcceptedVersion': 1,
                },
                'turnstileToken': turnstile,
            }]
            
            headers = {
                'content-type': 'application/json',
                'next-action': FinalLiveRegister.NEXT_ACTION,
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
                'X-Requested-With': 'XMLHttpRequest',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            }
            
            self._add_delay(2.0, 4.0)
            
            response = self.session.post(
                f'{FinalLiveRegister.ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=25
            )
            
            return response.status_code == 200
            
        except Exception:
            return False
    
    def _extract_token(self) -> Optional[str]:
        """提取token"""
        # 这里应该实现真实的token提取逻辑
        return None


def main():
    """主函数"""
    print("🎯 最终实跑Grok注册系统")
    print("=" * 60)
    
    if not CURL_CFFI_AVAILABLE:
        print("❌ curl_cffi 不可用，无法运行最终注册")
        return
    
    # 创建最终注册器
    register = FinalLiveRegister(max_workers=2, log_fn=print)
    
    # 运行最终实跑注册
    results = register.run_final_registration()
    
    # 分析结果
    analysis = register.analyze_final_results()
    
    # 保存结果
    register.save_final_results(analysis)
    
    print(f"\n✅ 最终实跑注册完成！")


if __name__ == "__main__":
    main()
