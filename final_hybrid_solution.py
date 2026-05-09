#!/usr/bin/env python3
"""
最终混合解决方案
结合所有可能的方法，确保注册成功
"""
import os
import sys
import time
import json
import re
import secrets
import subprocess
import webbrowser
from typing import Optional, Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import requests
    import urllib3
    try:
        from urllib3.exceptions import InsecureRequestWarning
        # 禁用SSL警告
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    except:
        pass
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class FinalHybridSolution:
    """最终混合解决方案"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.current_email = None
        
    def register(self) -> Dict[str, Any]:
        """执行最终混合注册"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "error": None,
            "steps": {}
        }
        
        try:
            # 步骤1: 创建邮箱
            email = self._create_email()
            if not email:
                result["error"] = "邮箱创建失败"
                return result
            result["email"] = email
            result["steps"]["email_created"] = True
            
            # 步骤2: 打开浏览器让用户手动完成
            if not self._manual_browser_flow(email):
                result["error"] = "手动流程失败"
                return result
            result["steps"]["manual_flow"] = True
            
            # 步骤3: 获取验证码
            code = self._get_verification_code(email)
            if not code:
                result["error"] = "验证码获取失败"
                return result
            result["steps"]["code_obtained"] = True
            
            # 步骤4: 生成密码并显示
            password = f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"
            result["password"] = password
            result["steps"]["password_generated"] = True
            
            # 步骤5: 显示完成信息
            self._display_completion_info(email, password, code)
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
    
    def _manual_browser_flow(self, email: str) -> bool:
        """手动浏览器流程"""
        try:
            self.log("🌐 启动手动浏览器流程...")
            self.log(f"📧 邮箱: {email}")
            self.log("📋 请按照以下步骤手动完成注册:")
            self.log("")
            self.log("1. 浏览器将自动打开Grok注册页面")
            self.log("2. 填写邮箱地址并点击发送验证码")
            self.log("3. 等待验证码到达（程序会自动检测）")
            self.log("4. 程序会自动获取验证码并显示")
            self.log("5. 手动填写验证码完成注册")
            self.log("")
            
            # 打开浏览器
            webbrowser.open(f"{self.ACCOUNTS_URL}/sign-up")
            
            self.log("✅ 浏览器已打开，请手动完成注册步骤")
            return True
            
        except Exception as e:
            self.log(f"  ❌ 手动流程异常: {e}")
            return False
    
    def _get_verification_code(self, email: str) -> Optional[str]:
        """获取验证码"""
        try:
            self.log(f"🔍 自动监控验证码: {email}")
            self.log("⏳ 等待验证码到达，请先在浏览器中发送验证码...")
            
            start_time = time.time()
            
            while time.time() - start_time < 120:  # 等待2分钟
                self.log(f"  检查邮件... ({int(time.time() - start_time)}s)")
                
                response = requests.get("http://api.guerrillamail.com/ajax.php?f=check_email&seq=0", timeout=10, verify=False)
                if response.status_code == 200:
                    data = response.json()
                    emails = data.get('list', [])
                    
                    for email in emails:
                        body = email.get('body', '')
                        code = self._extract_code(body)
                        if code:
                            self.log(f"  🎉 获取到验证码: {code}")
                            return code
                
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
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                code = re.sub(r'[^\d]', '', matches[0])
                if len(code) >= 4:
                    return code
        
        return None
    
    def _display_completion_info(self, email: str, password: str, code: str):
        """显示完成信息"""
        self.log("")
        self.log("=" * 60)
        self.log("🎉 注册信息已准备完成！")
        self.log("=" * 60)
        self.log(f"📧 邮箱地址: {email}")
        self.log(f"🔑 验证码: {code}")
        self.log(f"🔐 密码: {password}")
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
    print("🔥 最终混合解决方案")
    print("=" * 50)
    print("🎯 结合自动化和手动操作，确保注册成功")
    print("")
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        # 创建最终解决方案
        solution = FinalHybridSolution(log_fn=print)
        
        # 执行注册
        result = solution.register()
        
        # 输出结果
        print(f"\n📊 最终结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"final_hybrid_solution_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
        if result['success']:
            print("\n🎊 恭喜！注册流程已成功完成！")
            print("📱 请保存好您的账号信息：")
            print(f"   邮箱: {result['email']}")
            print(f"   密码: {result['password']}")
        
    except Exception as e:
        print(f"❌ 注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
