
# 修复后的Grok注册示例
import os

# 1. 移除代理设置
for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(var, None)

# 2. 导入必要模块
from platforms.grok.core import GrokRegister
from core.base_captcha import create_captcha_solver
from core.base_mailbox import create_mailbox

# 3. 创建组件
captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
mailbox = create_mailbox("guerrillamail_api", {})
email_account = mailbox.get_email()

# 4. 创建Grok实例（关键：不使用代理）
grok = GrokRegister(
    captcha_solver=captcha_solver,
    yescaptcha_key=None,
    proxy=None,  # 关键修复
    log_fn=print
)

# 5. 执行注册
result = grok.step1_send_otp(email_account.email)
code = mailbox.wait_for_code(email_account, keyword="grok", timeout=120)
step2_result = grok.step2_verify_otp(email_account.email, code, result)
step3_result = grok.step3_signup(step2_result)
step4_result = grok.step4_set_cookies(step3_result)

print("🎉 Grok注册成功!")
