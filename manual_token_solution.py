# 手动获取token方案
import os
import sys

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 移除代理
for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(var, None)

from platforms.grok.core import GrokRegister
from core.base_captcha import create_captcha_solver

def use_existing_token():
    """使用已有的token"""
    print("🎯 使用已有token访问Grok")
    print("=" * 50)
    
    # 手动注册获取token的步骤:
    print("📋 手动获取token步骤:")
    print("1. 打开浏览器访问: https://accounts.x.ai/sign-up")
    print("2. 使用任意邮箱注册")
    print("3. 注册成功后，按F12打开开发者工具")
    print("4. 在Console中输入: localStorage.getItem('auth-token')")
    print("5. 复制显示的token")
    
    token = input("请输入您的token: ").strip()
    
    if not token:
        print("❌ token不能为空")
        return
    
    # 直接使用token
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    # 设置token到session
    grok.s.headers.update({
        'Authorization': f'Bearer {token}',
        'Origin': 'https://grok.x.ai',
        'Referer': 'https://grok.x.ai/'
    })
    
    try:
        # 测试token是否有效
        response = grok.s.get('https://api.x.ai/v1/chat/completions')
        if response.status_code == 200:
            print("✅ Token有效，可以直接使用Grok API!")
            print("🎉 绕过反爬虫保护成功!")
        else:
            print(f"❌ Token无效: {response.status_code}")
    
    except Exception as e:
        print(f"❌ 测试失败: {e}")

if __name__ == "__main__":
    use_existing_token()
