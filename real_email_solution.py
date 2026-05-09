# 真实邮箱注册示例
import os
import sys

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 移除代理
for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(var, None)

from platforms.grok.core import GrokRegister
from core.base_captcha import create_captcha_solver

def main():
    print("🎯 使用真实邮箱注册Grok")
    print("=" * 50)
    
    # 使用真实邮箱
    email = input("请输入您的真实邮箱: ").strip()
    
    if "@" not in email or "." not in email:
        print("❌ 邮箱格式错误")
        return
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    try:
        # 发送OTP
        print(f"🔄 发送验证码到: {email}")
        result = grok.step1_send_otp(email)
        print("✅ 验证码已发送!")
        
        # 手动输入验证码
        code = input("请输入收到的6位验证码: ").strip()
        
        if len(code) != 6 or not code.isdigit():
            print("❌ 验证码格式错误")
            return
        
        # 验证OTP
        print("🔄 验证OTP...")
        step2_result = grok.step2_verify_otp(email, code, result)
        print("✅ OTP验证成功!")
        
        # 完成注册
        print("🔄 完成注册...")
        step3_result = grok.step3_signup(step2_result)
        print("✅ 注册成功!")
        
        # 设置cookies
        print("🔄 设置cookies...")
        step4_result = grok.step4_set_cookies(step3_result)
        print("🎉 Grok注册完全成功!")
        
        print(f"✅ 注册结果: {step4_result}")
        
    except Exception as e:
        print(f"❌ 注册失败: {e}")

if __name__ == "__main__":
    main()
