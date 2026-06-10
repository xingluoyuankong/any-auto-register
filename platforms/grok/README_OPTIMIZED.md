# Grok 可视化注册流程优化版

## 🎯 概述

基于 `grok-register-main` 项目的成功经验，优化后的 Grok 可视化注册流程集成了先进的 Cloudflare 绕过技术，提供更稳定、更高效的账号注册体验。

## ✨ 核心特性

### 🛡️ Cloudflare 绕过技术
- **Turnstile 扩展绕过**: 自定义 Chrome 扩展，动态修改 MouseEvent 属性
- **浏览器指纹伪装**: 随机化 screenX/screenY 坐标，规避机器检测
- **深度 DOM 操作**: 支持 shadow root 和 iframe 访问
- **多框架支持**: DrissionPage (主要) + Camoufox (备用)

### 🚀 智能注册流程
- **表单状态检测**: JS 注入实时检测页面状态
- **自动错误恢复**: 智能重试和浏览器重启机制
- **域名质量管理**: 自动识别和跳过被拒绝的邮箱域名
- **SSO Cookie 捕获**: 多域名 Cookie 监控和提取

### 🔧 高级配置
- **代理支持**: HTTP/HTTPS/SOCKS 代理
- **调试模式**: 远程调试端口
- **无头模式**: 支持后台运行
- **扩展集成**: 自动加载 Turnstile 绕过扩展

## 📦 安装依赖

```bash
# 主要依赖
pip install DrissionPage

# 备用依赖
pip install camoufox

# 可选依赖
pip install requests curl_cffi
```

## 🎮 快速开始

### 基础使用

```python
from browser_register_optimized import create_grok_browser_register

# 创建注册器
with create_grok_browser_register() as register:
    # 打开注册页面
    if register.open_signup_page():
        print("✅ 注册页面加载成功")
        
        # 填写邮箱
        if register.fill_email_and_submit("test@example.com"):
            print("✅ 邮箱提交成功")
```

### 完整注册流程

```python
from core_visual_optimized import create_grok_visual_register

def get_verification_code(email):
    """获取验证码的函数"""
    # 这里集成你的邮箱API
    return "123456"

# 创建可视化注册器
with create_grok_visual_register() as grok:
    # 执行完整注册流程
    result = grok.register_complete_flow(
        email="test@example.com",
        code_getter_func=get_verification_code
    )
    
    if result["success"]:
        print(f"🎉 注册成功! SSO: {result['sso_token']}")
    else:
        print(f"❌ 注册失败: {result['error']}")
```

## 🔧 高级配置

### 代理设置

```python
# HTTP 代理
register = create_grok_browser_register(
    proxy="http://127.0.0.1:8080"
)

# SOCKS 代理
register = create_grok_browser_register(
    proxy="socks5://127.0.0.1:1080"
)
```

### 调试模式

```python
# 启用调试端口
register = create_grok_browser_register(
    debug_port=9222,  # Chrome 调试端口
    headless=False   # 显示浏览器窗口
)
```

### 自定义配置

```python
from core_visual_optimized import RegistrationConfig, GrokVisualRegisterOptimized

config = RegistrationConfig(
    proxy="http://127.0.0.1:8080",
    headless=True,
    debug_port=9222,
    log_level="DEBUG"
)

register = GrokVisualRegisterOptimized(config)
```

## 🛠️ 核心组件

### TurnstilePatcher

```python
from core_visual_optimized import TurnstilePatcher

# 创建绕过扩展
ext_dir = TurnstilePatcher.create_extension()
print(f"扩展目录: {ext_dir}")

# 解决 Turnstile 挑战
with create_grok_browser_register() as register:
    token = TurnstilePatcher.solve_turnstile(register.page)
    if token:
        print("✅ Turnstile 解决成功")
```

### 表单检测

```python
with create_grok_browser_register() as register:
    register.open_signup_page()
    
    # 检测各种表单状态
    has_email = register._has_email_form()
    has_verify = register._has_verify_form()
    has_profile = register._has_profile_form()
    
    print(f"邮箱表单: {has_email}")
    print(f"验证表单: {has_verify}")
    print(f"资料表单: {has_profile}")
```

## 🔍 错误处理

### 常见异常

```python
from browser_register_optimized import DomainRejectedError, create_grok_browser_register

try:
    with create_grok_browser_register() as register:
        register.open_signup_page()
        register.fill_email_and_submit("test@bad-domain.com")
        
except DomainRejectedError as e:
    print(f"🚫 域名被拒绝: {e}")
    # 更换邮箱域名重试
    
except Exception as e:
    print(f"❌ 其他错误: {e}")
```

### 自动重试机制

```python
def register_with_retry(email, max_retries=3):
    for attempt in range(max_retries):
        try:
            with create_grok_browser_register() as register:
                if register.open_signup_page() and register.fill_email_and_submit(email):
                    return True
                    
        except DomainRejectedError:
            # 域名被拒绝，更换邮箱
            break
            
        except Exception as e:
            print(f"尝试 {attempt + 1} 失败: {e}")
            if attempt < max_retries - 1:
                time.sleep(2)  # 等待后重试
    
    return False
```

## 📊 性能优化

### 批量注册

```python
import concurrent.futures
import threading

def register_single(email):
    try:
        with create_grok_browser_register(headless=True) as register:
            return register.register_complete_flow(email, get_verification_code)
    except Exception as e:
        return {"success": False, "error": str(e)}

# 并发注册
emails = ["user1@example.com", "user2@example.com", "user3@example.com"]

with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    futures = [executor.submit(register_single, email) for email in emails]
    
    for future in concurrent.futures.as_completed(futures):
        result = future.result()
        print(f"注册结果: {result}")
```

### 资源管理

```python
# 使用上下文管理器自动清理资源
with create_grok_browser_register() as register:
    # 注册逻辑
    pass
# 自动清理浏览器和临时文件

# 手动清理
register = create_grok_browser_register()
try:
    register.start_browser()
    # 注册逻辑
finally:
    register.stop_browser()  # 确保清理
```

## 🔧 调试技巧

### 启用详细日志

```python
import logging

# 设置日志级别
logging.basicConfig(level=logging.DEBUG)

register = create_grok_browser_register(
    log_level="DEBUG"
)
```

### 远程调试

```python
# 启用远程调试端口
register = create_grok_browser_register(debug_port=9222)

# 在 Chrome 中打开 chrome://inspect
# 可以远程调试浏览器实例
```

### 截图调试

```python
# 在注册过程中截图
with create_grok_browser_register() as register:
    register.open_signup_page()
    
    # 保存截图
    register.page.get_screenshot(path="debug.png")
    print("截图已保存: debug.png")
```

## 🚨 注意事项

### 安全提醒
1. **代理使用**: 建议使用高质量代理避免 IP 被封
2. **频率控制**: 避免过于频繁的注册请求
3. **域名选择**: 使用主流邮箱服务商域名

### 性能建议
1. **无头模式**: 批量注册时建议使用 `headless=True`
2. **并发控制**: 根据机器性能调整并发数量
3. **资源清理**: 确保正确关闭浏览器实例

### 兼容性
- **Python**: 3.8+
- **浏览器**: Chrome 90+ (推荐)
- **系统**: Windows, macOS, Linux

## 📈 故障排除

### 常见问题

**Q: 浏览器启动失败**
```
A: 检查 Chrome 路径，安装 DrissionPage: pip install DrissionPage
```

**Q: Turnstile 验证失败**
```
A: 检查扩展是否正确加载，尝试更换代理或 IP
```

**Q: 邮箱域名被拒绝**
```
A: 使用主流邮箱域名 (gmail.com, outlook.com 等)
```

**Q: 页面加载超时**
```
A: 检查网络连接，尝试增加超时时间或更换代理
```

### 日志分析

```python
# 启用详细日志分析
def analyze_logs():
    with create_grok_browser_register(log_level="DEBUG") as register:
        try:
            register.register_complete_flow(email, get_code)
        except Exception as e:
            # 分析错误原因
            print(f"错误分析: {e}")
            
            # 检查页面状态
            current_url = register.page.url
            page_title = register.page.title
            print(f"当前页面: {current_url}")
            print(f"页面标题: {page_title}")
```

## 🤝 贡献

欢迎提交 Issue 和 Pull Request 来改进这个项目。

### 开发环境设置

```bash
# 克隆项目
git clone <repository-url>

# 安装依赖
pip install -r requirements.txt

# 运行测试
python test_visual_optimized.py
```

## 📄 许可证

本项目基于 MIT 许可证开源。

---

🎉 **感谢使用优化后的 Grok 注册流程！**

如有问题，请查看文档或提交 Issue。
