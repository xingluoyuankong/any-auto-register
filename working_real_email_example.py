# 使用真实邮箱的完整示例
import os

# 移除代理（重要）
for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(var, None)

from platforms.grok.core import GrokRegister
from core.base_captcha import create_captcha_solver

def register_with_real_email():
    """使用真实邮箱注册"""
    # 使用真实邮箱
    email = "your_real_email@gmail.com"  # 替换为你的真实邮箱
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,  # 不使用代理
        log_fn=print
    )
    
    # 发送OTP
    print("发送验证码到真实邮箱...")
    result = grok.step1_send_otp(email)
    print("验证码已发送，请检查邮箱")
    
    # 手动输入验证码
    code = input("请输入收到的6位验证码: ")
    
    # 验证OTP
    step2_result = grok.step2_verify_otp(email, code, result)
    print("OTP验证成功")
    
    # 完成注册
    step3_result = grok.step3_signup(step2_result)
    print("注册成功")
    
    # 设置cookies
    step4_result = grok.step4_set_cookies(step3_result)
    print("🎉 Grok注册完全成功!")
    
    return step4_result

if __name__ == "__main__":
    register_with_real_email()
