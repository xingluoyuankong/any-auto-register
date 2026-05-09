#!/usr/bin/env python3
"""
调试Tavily注册流程
分析每个步骤的响应，判断是否真正触发验证码发送
"""
import os
import sys
import time
import json
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver
from core.base_mailbox import create_mailbox


class DebugTavilyRegister:
    """调试版Tavily注册器"""
    
    def __init__(self, executor, captcha, log_fn=print):
        self.ex = executor
        self.captcha = captcha
        self.log = log_fn
        
        # Tavily配置
        self.AUTH0_CLIENT_ID = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
        self.AUTH0_BASE = "https://auth.tavily.com"
        self.APP_BASE = "https://app.tavily.com"
        self.REDIRECT_URI = "https://app.tavily.com/api/auth/callback"
        self.TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"
    
    def debug_step1_authorize(self):
        """调试Step 1: 授权"""
        self.log("=== 调试 Step 1: 授权 ===")
        
        import secrets, base64, hashlib, urllib.parse, re
        
        nonce = secrets.token_urlsafe(32)
        code_verifier = secrets.token_urlsafe(43)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).rstrip(b'=').decode()
        state_val = base64.urlsafe_b64encode(
            json.dumps({"returnTo": f"{self.APP_BASE}/home"}).encode()
        ).rstrip(b'=').decode()
        
        params = {
            "client_id": self.AUTH0_CLIENT_ID, 
            "scope": "openid profile email",
            "response_type": "code", 
            "redirect_uri": self.REDIRECT_URI,
            "nonce": nonce, 
            "state": state_val,
            "screen_hint": "signup", 
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        
        self.log(f"请求URL: {self.AUTH0_BASE}/authorize")
        self.log(f"请求参数: {json.dumps(params, indent=2)}")
        
        r = self.ex.get(f"{self.AUTH0_BASE}/authorize", params=params)
        
        self.log(f"响应状态码: {r.status_code}")
        self.log(f"响应头: {json.dumps(dict(r.headers), indent=2)}")
        self.log(f"响应内容前500字符: {r.text[:500]}")
        
        # 检查是否重定向
        location = r.headers.get("location", "")
        if location:
            self.log(f"重定向到: {location}")
            m = re.search(r'[?&]state=([^&]+)', location)
            if m:
                state = urllib.parse.unquote(m.group(1))
                self.log(f"提取的state: {state}")
                return state
        
        self.log("⚠️ 未找到state，使用默认值")
        return state_val
    
    def debug_step2_captcha(self):
        """调试Step 2: 验证码"""
        self.log("=== 调试 Step 2: 验证码 ===")
        
        try:
            self.log("开始解决Turnstile验证码...")
            token = self.captcha.solve_turnstile(self.AUTH0_BASE, self.TURNSTILE_SITEKEY)
            self.log(f"验证码Token: {token}")
            return token
        except Exception as e:
            self.log(f"验证码解决失败: {e}")
            return None
    
    def debug_step3_submit_email(self, email, state, captcha_token):
        """调试Step 3: 提交邮箱 - 关键步骤"""
        self.log("=== 调试 Step 3: 提交邮箱 ===")
        
        data = {"state": state, "email": email, "captcha": captcha_token}
        params = {"state": state}
        
        self.log(f"请求URL: {self.AUTH0_BASE}/u/signup/identifier")
        self.log(f"请求参数: {json.dumps(params, indent=2)}")
        self.log(f"请求数据: {json.dumps(data, indent=2)}")
        
        r = self.ex.post(
            f"{self.AUTH0_BASE}/u/signup/identifier",
            params=params,
            data=data,
        )
        
        self.log(f"响应状态码: {r.status_code}")
        self.log(f"响应头: {json.dumps(dict(r.headers), indent=2)}")
        self.log(f"响应内容: {r.text}")
        
        # 分析响应
        if r.status_code == 200:
            self.log("✅ 邮箱提交成功")
        elif r.status_code == 302:
            self.log("✅ 邮箱提交成功，重定向到下一步")
        else:
            self.log(f"⚠️ 邮箱提交可能失败，状态码: {r.status_code}")
        
        # 检查响应内容是否包含错误信息
        if "error" in r.text.lower():
            self.log("⚠️ 响应包含错误信息")
        
        # 检查是否真的发送了验证码
        if "verification" in r.text.lower() or "code" in r.text.lower():
            self.log("✅ 响应表明验证码已发送")
        else:
            self.log("⚠️ 响应未明确表明验证码已发送")
        
        # 提取下一个state
        loc = r.headers.get("location", "")
        if loc:
            self.log(f"重定向到: {loc}")
            import re
            m = re.search(r'[?&]state=([^&]+)', loc)
            if m:
                next_state = urllib.parse.unquote(m.group(1))
                self.log(f"下一个state: {next_state}")
                return next_state
        
        return state
    
    def debug_check_email_receiving(self, email_account, keyword="tavily"):
        """调试邮箱接收情况"""
        self.log("=== 调试邮箱接收情况 ===")
        
        # 检查邮箱当前状态
        try:
            current_ids = self.mailbox.get_current_ids(email_account)
            self.log(f"当前邮件数量: {len(current_ids)}")
            
            if current_ids:
                self.log("现有邮件:")
                for i, mail_id in enumerate(current_ids[:5]):  # 只显示前5封
                    try:
                        content = self.mailbox.get_mail_content(email_account, mail_id)
                        self.log(f"  邮件 {i+1}: {mail_id}")
                        self.log(f"    发件人: {content.get('from', 'N/A')}")
                        self.log(f"    主题: {content.get('subject', 'N/A')}")
                        self.log(f"    内容预览: {content.get('body', '')[:100]}...")
                    except Exception as e:
                        self.log(f"    读取邮件失败: {e}")
            else:
                self.log("邮箱为空")
                
        except Exception as e:
            self.log(f"检查邮箱状态失败: {e}")
    
    def run_full_debug(self):
        """运行完整调试流程"""
        self.log("🚀 开始Tavily注册流程调试")
        print("=" * 80)
        
        try:
            # 1. 初始化组件
            self.log("初始化组件...")
            self.ex = ProtocolExecutor()
            captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
            self.captcha = captcha_solver
            self.mailbox = create_mailbox("temp_mail_api_new", {})
            
            # 2. 获取邮箱
            email_account = self.mailbox.get_email()
            email = email_account.email
            self.log(f"获取邮箱: {email}")
            
            # 3. Step 1: 授权
            state = self.debug_step1_authorize()
            
            # 4. Step 2: 验证码
            captcha_token = self.debug_step2_captcha()
            if not captcha_token:
                self.log("❌ 验证码获取失败，停止调试")
                return False
            
            # 5. 检查邮箱初始状态
            self.debug_check_email_receiving(email_account)
            
            # 6. Step 3: 提交邮箱 - 关键步骤
            next_state = self.debug_step3_submit_email(email, state, captcha_token)
            
            # 7. 等待几秒后再次检查邮箱
            self.log("等待5秒后检查邮箱...")
            time.sleep(5)
            self.debug_check_email_receiving(email_account)
            
            # 8. 等待更长时间后再次检查
            self.log("等待30秒后再次检查邮箱...")
            time.sleep(30)
            self.debug_check_email_receiving(email_account)
            
            self.log("🎯 调试完成")
            return True
            
        except Exception as e:
            self.log(f"调试过程异常: {e}")
            import traceback
            self.log(f"详细错误: {traceback.format_exc()}")
            return False


def main():
    """主函数"""
    print("🔍 Tavily注册流程调试器")
    print("=" * 80)
    
    debugger = DebugTavilyRegister(None, None)
    success = debugger.run_full_debug()
    
    if success:
        print("\n✅ 调试完成")
        return 0
    else:
        print("\n❌ 调试失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
