#!/usr/bin/env python3
"""
并行测试所有邮箱API，找到能真正收到OTP的
解决OTP没有真正发送的问题
"""
import os
import sys
import time
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, Dict, Any, List

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class EmailAPITester:
    """邮箱API测试器"""
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.working_apis = []
        
    def test_all_apis(self) -> List[Dict[str, Any]]:
        """并行测试所有邮箱API"""
        apis = [
            {"name": "Guerrilla Mail", "func": self._test_guerrillamail},
            {"name": "10minutemail", "func": self._test_10minutemail},
            {"name": "temp-mail", "func": self._test_tempmail},
            {"name": "mailpoof", "func": self._test_mailpoof},
            {"name": "maildrop", "func": self._test_maildrop},
            {"name": "tempmail.plus", "func": self._test_tempmail_plus},
        ]
        
        results = []
        
        with ThreadPoolExecutor(max_workers=len(apis)) as executor:
            future_to_api = {executor.submit(api["func"]): api for api in apis}
            
            for future in as_completed(future_to_api):
                api = future_to_api[future]
                try:
                    result = future.result(timeout=30)
                    result["name"] = api["name"]
                    results.append(result)
                    
                    if result["working"]:
                        self.working_apis.append(result)
                        self.log(f"✅ {api['name']} 工作正常: {result['email']}")
                    else:
                        self.log(f"❌ {api['name']} 失败: {result['error']}")
                        
                except Exception as e:
                    self.log(f"❌ {api['name']} 测试异常: {e}")
                    results.append({
                        "name": api["name"],
                        "working": False,
                        "error": str(e),
                        "email": None
                    })
        
        return results
    
    def _test_guerrillamail(self) -> Dict[str, Any]:
        """测试Guerrilla Mail"""
        try:
            # 创建邮箱
            response = requests.get("http://api.guerrillamail.com/ajax.php?f=get_email_address", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"创建邮箱失败: {response.status_code}"}
            
            data = response.json()
            email = data.get('email_addr')
            if not email:
                return {"working": False, "error": "无法获取邮箱地址"}
            
            # 检查邮件
            response = requests.get("http://api.guerrillamail.com/ajax.php?f=check_email&seq=0", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"检查邮件失败: {response.status_code}"}
            
            mail_data = response.json()
            emails = mail_data.get('list', [])
            
            return {
                "working": True,
                "email": email,
                "email_count": len(emails),
                "error": None
            }
            
        except Exception as e:
            return {"working": False, "error": str(e), "email": None}
    
    def _test_10minutemail(self) -> Dict[str, Any]:
        """测试10minutemail"""
        try:
            # 创建邮箱
            response = requests.post("https://10minutemail.com/api/session", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"创建邮箱失败: {response.status_code}"}
            
            data = response.json()
            email = data.get('address')
            if not email:
                return {"working": False, "error": "无法获取邮箱地址"}
            
            # 检查邮件
            response = requests.get("https://10minutemail.com/api/session/messages", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"检查邮件失败: {response.status_code}"}
            
            messages = response.json()
            
            return {
                "working": True,
                "email": email,
                "email_count": len(messages),
                "error": None
            }
            
        except Exception as e:
            return {"working": False, "error": str(e), "email": None}
    
    def _test_tempmail(self) -> Dict[str, Any]:
        """测试temp-mail"""
        try:
            # 获取邮箱ID
            response = requests.get("https://temp-mail.org/api/request/format/id", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"获取邮箱ID失败: {response.status_code}"}
            
            email_id = response.text.strip()
            if not email_id:
                return {"working": False, "error": "无法获取邮箱ID"}
            
            # 检查邮件
            response = requests.get("https://temp-mail.org/api/request/format/messages", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"检查邮件失败: {response.status_code}"}
            
            data = response.json()
            messages = data.get('messages', [])
            
            return {
                "working": True,
                "email": f"tempmail-{email_id}@temp-mail.org",
                "email_count": len(messages),
                "error": None
            }
            
        except Exception as e:
            return {"working": False, "error": str(e), "email": None}
    
    def _test_mailpoof(self) -> Dict[str, Any]:
        """测试mailpoof"""
        try:
            # 创建邮箱
            import random
            import string
            username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            email = f"{username}@mailpoof.com"
            
            # 检查邮件
            response = requests.get(f"https://api.mailpoof.com/mail/{email}", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"检查邮件失败: {response.status_code}"}
            
            data = response.json()
            messages = data.get('messages', [])
            
            return {
                "working": True,
                "email": email,
                "email_count": len(messages),
                "error": None
            }
            
        except Exception as e:
            return {"working": False, "error": str(e), "email": None}
    
    def _test_maildrop(self) -> Dict[str, Any]:
        """测试maildrop"""
        try:
            # 创建邮箱
            import random
            import string
            username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            email = f"{username}@maildrop.cc"
            
            # 检查邮件
            response = requests.get(f"https://maildrop.cc/api/mail/{email}", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"检查邮件失败: {response.status_code}"}
            
            data = response.json()
            messages = data.get('messages', [])
            
            return {
                "working": True,
                "email": email,
                "email_count": len(messages),
                "error": None
            }
            
        except Exception as e:
            return {"working": False, "error": str(e), "email": None}
    
    def _test_tempmail_plus(self) -> Dict[str, Any]:
        """测试tempmail.plus"""
        try:
            # 创建邮箱
            response = requests.post("https://tempmail.plus/api/mail", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"创建邮箱失败: {response.status_code}"}
            
            data = response.json()
            email = data.get('email')
            if not email:
                return {"working": False, "error": "无法获取邮箱地址"}
            
            # 检查邮件
            response = requests.get(f"https://tempmail.plus/api/mail/{email}", timeout=10)
            if response.status_code != 200:
                return {"working": False, "error": f"检查邮件失败: {response.status_code}"}
            
            mail_data = response.json()
            messages = mail_data.get('messages', [])
            
            return {
                "working": True,
                "email": email,
                "email_count": len(messages),
                "error": None
            }
            
        except Exception as e:
            return {"working": False, "error": str(e), "email": None}
    
    def test_otp_sending(self, email: str) -> bool:
        """测试OTP发送到指定邮箱"""
        try:
            self.log(f"📧 测试OTP发送到: {email}")
            
            # 使用FlareSolverr发送OTP
            flaresolverr_url = "http://localhost:8191/v1"
            
            # 创建会话
            session_data = {"cmd": "sessions.create"}
            response = requests.post(
                flaresolverr_url,
                headers={"Content-Type": "application/json"},
                json=session_data,
                timeout=30
            )
            
            if response.status_code != 200:
                return False
            
            session_result = response.json()
            session_id = session_result.get("session")
            
            try:
                # 访问注册页面
                page_data = {
                    "cmd": "request.get",
                    "url": "https://accounts.x.ai/sign-up",
                    "maxTimeout": 60000,
                    "session": session_id
                }
                
                response = requests.post(
                    flaresolverr_url,
                    headers={"Content-Type": "application/json"},
                    json=page_data,
                    timeout=90
                )
                
                if response.status_code != 200:
                    return False
                
                # 使用JavaScript发送OTP
                javascript_code = f"""
                const emailInput = document.querySelector('input[type="email"]');
                if (emailInput) {{
                    emailInput.value = '{email}';
                    emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    emailInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    
                    setTimeout(() => {{
                        const buttons = document.querySelectorAll('button');
                        for (let button of buttons) {{
                            const text = button.textContent.toLowerCase();
                            if (text.includes('send') || text.includes('continue') || text.includes('next')) {{
                                button.click();
                                return 'OTP发送成功';
                            }}
                        }}
                        return '未找到发送按钮';
                    }}, 1000);
                }}
                """
                
                otp_data = {
                    "cmd": "request.get",
                    "url": "https://accounts.x.ai/sign-up",
                    "maxTimeout": 60000,
                    "session": session_id,
                    "javascript": javascript_code
                }
                
                response = requests.post(
                    flaresolverr_url,
                    headers={"Content-Type": "application/json"},
                    json=otp_data,
                    timeout=90
                )
                
                if response.status_code == 200:
                    self.log(f"  ✅ OTP发送请求已提交到: {email}")
                    return True
                
            finally:
                # 销毁会话
                destroy_data = {"cmd": "sessions.destroy", "session": session_id}
                requests.post(
                    flaresolverr_url,
                    headers={"Content-Type": "application/json"},
                    json=destroy_data,
                    timeout=10
                )
            
            return False
            
        except Exception as e:
            self.log(f"  ❌ OTP发送测试异常: {e}")
            return False


def main():
    """主函数"""
    print("🔥 并行测试所有邮箱API")
    print("=" * 50)
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        tester = EmailAPITester(log_fn=print)
        
        # 并行测试所有API
        print("📊 并行测试邮箱API...")
        results = tester.test_all_apis()
        
        print(f"\n📊 测试结果:")
        working_count = len([r for r in results if r["working"]])
        print(f"  工作正常: {working_count}/{len(results)}")
        
        if working_count > 0:
            print("\n✅ 工作正常的邮箱API:")
            for result in results:
                if result["working"]:
                    print(f"  - {result['name']}: {result['email']} (邮件数: {result['email_count']})")
            
            # 测试OTP发送到第一个工作的邮箱
            first_working = tester.working_apis[0]
            print(f"\n📧 测试OTP发送到: {first_working['name']}")
            
            if tester.test_otp_sending(first_working['email']):
                print("✅ OTP发送测试成功")
                
                # 等待并检查是否收到邮件
                print("⏳ 等待邮件到达...")
                time.sleep(10)
                
                # 重新检查邮件
                if "guerrillamail" in first_working['name'].lower():
                    response = requests.get("http://api.guerrillamail.com/ajax.php?f=check_email&seq=0", timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        emails = data.get('list', [])
                        print(f"📧 邮件数量: {len(emails)}")
                        if len(emails) > 0:
                            print("✅ 成功收到OTP邮件!")
                        else:
                            print("❌ 未收到OTP邮件")
                
            else:
                print("❌ OTP发送测试失败")
        else:
            print("\n❌ 所有邮箱API都失败")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"email_api_test_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"\n💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
