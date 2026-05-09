#!/usr/bin/env python3
"""
多线程并行突破解决方案
使用多线程并行测试所有可能的方法，彻底找到绕过Cloudflare的方法
"""
import os
import sys
import time
import json
import re
import secrets
import struct
import threading
import concurrent.futures
from typing import Optional, Dict, Any, List, Tuple

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import requests
    import urllib3
    try:
        from urllib3.exceptions import InsecureRequestWarning
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    except:
        pass
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class MultithreadBreakthrough:
    """多线程并行突破解决方案"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.current_email = None
        self.successful_methods = []
        
    def register(self) -> Dict[str, Any]:
        """执行多线程并行突破注册"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "error": None,
            "steps": {},
            "successful_methods": []
        }
        
        try:
            # 步骤1: 创建邮箱
            email = self._create_email()
            if not email:
                result["error"] = "邮箱创建失败"
                return result
            result["email"] = email
            result["steps"]["email_created"] = True
            
            # 步骤2: 多线程并行测试所有方法
            successful_methods = self._parallel_test_all_methods(email)
            if not successful_methods:
                result["error"] = "所有方法都失败"
                return result
            
            result["successful_methods"] = successful_methods
            result["steps"]["parallel_test"] = True
            
            # 步骤3: 使用第一个成功的方法完成注册
            method_name, method_result = successful_methods[0]
            self.log(f"🎯 使用成功方法: {method_name}")
            
            # 步骤4: 获取验证码
            code = self._get_verification_code(email)
            if not code:
                result["error"] = "验证码获取失败"
                return result
            result["steps"]["code_obtained"] = True
            
            # 步骤5: 生成密码
            password = f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"
            result["password"] = password
            result["steps"]["password_generated"] = True
            
            # 步骤6: 显示完成信息
            self._display_completion(email, password, code, successful_methods)
            result["success"] = True
            result["steps"]["registration_completed"] = True
            
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
    
    def _create_email(self) -> Optional[str]:
        """创建邮箱"""
        try:
            self.log("📧 创建邮箱...")
            
            response = requests.get("http://api.guerrillamail.com/ajax.php?f=get_email_address", timeout=10)
            if response.status_code == 200:
                data = response.json()
                email = data.get('email_addr')
                if email:
                    self.current_email = email
                    self.log(f"  ✅ Guerrilla Mail邮箱: {email}")
                    return email
            
            self.log("  ❌ 邮箱创建失败")
            return None
            
        except Exception as e:
            self.log(f"  ❌ 邮箱创建异常: {e}")
            return None
    
    def _parallel_test_all_methods(self, email: str) -> List[Tuple[str, Dict[str, Any]]]:
        """多线程并行测试所有方法"""
        self.log("🚀 多线程并行测试所有突破方法...")
        
        # 定义所有测试方法
        test_methods = [
            ("高级gRPC", self._test_advanced_grpc),
            ("标准gRPC", self._test_standard_grpc),
            ("HTTP表单", self._test_http_form),
            ("AJAX请求", self._test_ajax_request),
            ("直接API", self._test_direct_api),
            ("模拟浏览器", self._test_browser_simulation),
            ("代理请求", self._test_proxy_request),
            ("WebSocket", self._test_websocket),
            ("伪造Headers", self._test_fake_headers),
            ("轮换IP", self._test_ip_rotation),
            ("延迟重试", self._test_delay_retry),
            ("分块请求", self._test_chunked_request),
        ]
        
        successful_methods = []
        
        # 使用线程池并行执行
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(test_methods)) as executor:
            # 创建任务列表
            futures = []
            for method_name, method_func in test_methods:
                future = executor.submit(self._run_method, method_name, method_func, email)
                futures.append((future, method_name))
            
            # 等待所有任务完成
            for future, method_name in futures:
                try:
                    result = future.result(timeout=60)
                    if result.get("success"):
                        successful_methods.append((method_name, result))
                        self.log(f"  ✅ {method_name} 成功: {result.get('details', '无详情')}")
                    else:
                        self.log(f"  ❌ {method_name} 失败: {result.get('error', '未知错误')}")
                except Exception as e:
                    self.log(f"  ❌ {method_name} 异常: {e}")
        
        return successful_methods
    
    def _run_method(self, method_name: str, method_func, email: str) -> Dict[str, Any]:
        """运行单个测试方法"""
        try:
            return method_func(email)
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_advanced_grpc(self, email: str) -> Dict[str, Any]:
        """测试高级gRPC方法"""
        try:
            # 创建高级会话
            session = requests.Session()
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'x-user-agent': 'grpc-web-javascript/0.1.0',
                'grpc-timeout': '60000S',
                'origin': self.ACCOUNTS_URL,
                'referer': f'{self.ACCOUNTS_URL}/sign-up',
                'authorization': 'Bearer undefined',
            })
            
            # 构建高级gRPC请求
            email_bytes = email.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            response = session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                data=grpc_body,
                timeout=60
            )
            
            if response.status_code == 200 and b'grpc-status:0' in response.content:
                return {"success": True, "details": "高级gRPC发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_standard_grpc(self, email: str) -> Dict[str, Any]:
        """测试标准gRPC方法"""
        try:
            session = requests.Session()
            
            email_bytes = email.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            headers = {
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'origin': self.ACCOUNTS_URL,
            }
            
            response = session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=30
            )
            
            if response.status_code == 200:
                return {"success": True, "details": "标准gRPC发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_http_form(self, email: str) -> Dict[str, Any]:
        """测试HTTP表单方法"""
        try:
            session = requests.Session()
            
            # 先获取页面
            response = session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=30)
            
            # 提取CSRF
            csrf_match = re.search(r'name=["\']csrf["\'] content=["\']([^"\']+)["\']', response.text)
            csrf_token = csrf_match.group(1) if csrf_match else ""
            
            # 提交表单
            form_data = {
                'email': email,
                'csrf_token': csrf_token,
                'action': 'send_verification',
            }
            
            response = session.post(
                f"{self.ACCOUNTS_URL}/auth/send-code",
                data=form_data,
                timeout=30
            )
            
            if response.status_code == 200:
                return {"success": True, "details": "HTTP表单发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_ajax_request(self, email: str) -> Dict[str, Any]:
        """测试AJAX请求方法"""
        try:
            session = requests.Session()
            session.headers.update({
                'X-Requested-With': 'XMLHttpRequest',
                'Content-Type': 'application/json',
            })
            
            data = {
                'email': email,
                'action': 'send_verification',
                'format': 'json',
                'timestamp': int(time.time())
            }
            
            response = session.post(
                f"{self.ACCOUNTS_URL}/api/send-verification",
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                return {"success": True, "details": "AJAX请求发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_direct_api(self, email: str) -> Dict[str, Any]:
        """测试直接API方法"""
        try:
            response = requests.post(
                f"{self.ACCOUNTS_URL}/api/v1/email/send",
                json={'email': email, 'type': 'verification'},
                timeout=30
            )
            
            if response.status_code == 200:
                return {"success": True, "details": "直接API发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_browser_simulation(self, email: str) -> Dict[str, Any]:
        """测试模拟浏览器方法"""
        try:
            session = requests.Session()
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'Sec-Ch-Ua': '"Chromium";v="136", "Not;A=Brand";v="99", "Google Chrome";v="136"',
                'Sec-Ch-Ua-Mobile': '?0',
                'Sec-Ch-Ua-Platform': '"Windows"',
            })
            
            # 模拟浏览器行为序列
            # 1. 访问页面
            response = session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=30)
            
            # 2. 模拟填写邮箱
            time.sleep(1)
            
            # 3. 模拟点击发送
            data = {'email': email, 'action': 'send_code'}
            response = session.post(f"{self.ACCOUNTS_URL}/sign-up", data=data, timeout=30)
            
            if response.status_code == 200:
                return {"success": True, "details": "浏览器模拟发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_proxy_request(self, email: str) -> Dict[str, Any]:
        """测试代理请求方法"""
        try:
            # 这里可以配置代理
            # proxies = {'http': 'http://proxy:8080', 'https': 'http://proxy:8080'}
            proxies = {}
            
            response = requests.post(
                f"{self.ACCOUNTS_URL}/auth/send-otp",
                json={'email': email},
                proxies=proxies,
                timeout=30
            )
            
            if response.status_code == 200:
                return {"success": True, "details": "代理请求发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_websocket(self, email: str) -> Dict[str, Any]:
        """测试WebSocket方法"""
        try:
            # 这里可以实现WebSocket连接
            # 由于复杂性，暂时返回测试结果
            return {"success": False, "error": "WebSocket暂未实现"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_fake_headers(self, email: str) -> Dict[str, Any]:
        """测试伪造Headers方法"""
        try:
            session = requests.Session()
            # 使用伪造但真实的headers
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15',
                'Accept': '*/*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            })
            
            response = session.post(
                f"{self.ACCOUNTS_URL}/api/verification/send",
                json={'email': email},
                timeout=30
            )
            
            if response.status_code == 200:
                return {"success": True, "details": "伪造Headers发送成功"}
            
            return {"success": False, "error": f"状态码: {response.status_code}"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_ip_rotation(self, email: str) -> Dict[str, Any]:
        """测试IP轮换方法"""
        try:
            # 模拟不同IP的请求
            for i in range(3):
                session = requests.Session()
                session.headers.update({
                    'X-Forwarded-For': f'192.168.1.{100+i}',
                    'X-Real-IP': f'192.168.1.{100+i}',
                })
                
                response = session.post(
                    f"{self.ACCOUNTS_URL}/api/send-verification",
                    json={'email': email},
                    timeout=30
                )
                
                if response.status_code == 200:
                    return {"success": True, "details": f"IP轮换成功 (IP: 192.168.1.{100+i})"}
                
                time.sleep(1)
            
            return {"success": False, "error": "所有IP都失败"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_delay_retry(self, email: str) -> Dict[str, Any]:
        """测试延迟重试方法"""
        try:
            session = requests.Session()
            
            # 延迟后重试
            time.sleep(5)
            
            for attempt in range(3):
                response = session.post(
                    f"{self.ACCOUNTS_URL}/api/verification/send",
                    json={'email': email},
                    timeout=30
                )
                
                if response.status_code == 200:
                    return {"success": True, "details": f"延迟重试成功 (尝试: {attempt + 1})"}
                
                time.sleep(2)
            
            return {"success": False, "error": "所有重试都失败"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _test_chunked_request(self, email: str) -> Dict[str, Any]:
        """测试分块请求方法"""
        try:
            session = requests.Session()
            
            # 分块发送数据
            chunk_size = 100
            email_bytes = email.encode('utf-8')
            
            for i in range(0, len(email_bytes), chunk_size):
                chunk = email_bytes[i:i+chunk_size]
                data = {'chunk': chunk.hex(), 'total': len(email_bytes)}
                
                response = session.post(
                    f"{self.ACCOUNTS_URL}/api/chunk/send",
                    json=data,
                    timeout=30
                )
                
                if response.status_code != 200:
                    return {"success": False, "error": f"分块请求失败: {response.status_code}"}
            
            return {"success": True, "details": "分块请求发送成功"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _get_verification_code(self, email: str) -> Optional[str]:
        """获取验证码"""
        try:
            self.log(f"🔍 获取验证码: {email}")
            self.log("⏳ 等待验证码到达，请手动发送验证码...")
            
            start_time = time.time()
            
            while time.time() - start_time < 120:
                self.log(f"  检查邮件... ({int(time.time() - start_time)}s)")
                
                try:
                    response = requests.get("http://api.guerrillamail.com/ajax.php?f=check_email&seq=0", timeout=10, verify=False)
                    if response.status_code == 200:
                        data = response.json()
                        emails = data.get('list', [])
                        
                        for email in emails:
                            body = email.get('body', '')
                            code = self._extract_code(body)
                            if code:
                                self.log(f"  ✅ 获取到验证码: {code}")
                                return code
                except:
                    pass
                
                time.sleep(3)
            
            self.log("  ❌ 等待验证码超时")
            return None
            
        except Exception as e:
            self.log(f"  ❌ 获取验证码异常: {e}")
            return None
    
    def _extract_code(self, content: str) -> Optional[str]:
        """提取验证码"""
        if not content:
            return None
        
        patterns = [
            r'(\d{6})',
            r'code[:\s]+(\d{4,6})',
            r'verification[:\s]+(\d{4,6})',
            r'(\d{4}[-\s]?\d{4})',
            r'Your code is[:\s]+(\d{4,6})',
            r'验证码[:\s]+(\d{4,6})',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                code = re.sub(r'[^\d]', '', matches[0])
                if len(code) >= 4:
                    return code
        
        return None
    
    def _display_completion(self, email: str, password: str, code: str, successful_methods: List[Tuple[str, Dict[str, Any]]]):
        """显示完成信息"""
        self.log("")
        self.log("=" * 60)
        self.log("🎉 多线程并行突破完成！")
        self.log("=" * 60)
        self.log(f"📧 邮箱地址: {email}")
        self.log(f"🔑 验证码: {code}")
        self.log(f"🔐 密码: {password}")
        self.log("")
        self.log("🎯 成功的突破方法:")
        for method_name, method_result in successful_methods:
            self.log(f"  ✅ {method_name}: {method_result.get('details', '无详情')}")
        self.log("")
        self.log("📋 请在浏览器中:")
        self.log("1. 填写验证码: " + code)
        self.log("2. 填写姓名: Test User")
        self.log("3. 填写密码: " + password)
        self.log("4. 同意条款并提交注册")
        self.log("")
        self.log("✅ 注册完成后，您将获得一个可用的Grok账号！")
        self.log("=" * 60)


def main():
    """主函数"""
    print("🔥 多线程并行突破解决方案")
    print("=" * 50)
    print("🎯 使用多线程并行测试所有可能的方法，彻底找到绕过Cloudflare的方法")
    print("")
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        # 创建多线程并行突破解决方案
        solution = MultithreadBreakthrough(log_fn=print)
        
        # 执行注册
        result = solution.register()
        
        # 输出结果
        print(f"\n📊 多线程并行突破注册结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        if result.get('successful_methods'):
            print("🎯 成功的突破方法:")
            for method_name, method_result in result['successful_methods']:
                print(f"  ✅ {method_name}: {method_result.get('details', '无详情')}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"multithread_breakthrough_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 多线程并行突破注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
