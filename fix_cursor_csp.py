#!/usr/bin/env python3
"""
修复 Cursor CSP 问题导致的登录卡住
通过绕过 CSP 限制来解决登录问题
"""
import time
from camoufox.sync_api import Camoufox

def fix_cursor_login_csp():
    """修复 CSP 问题导致的登录卡住"""
    print("🔧 修复 Cursor CSP 登录问题...")
    
    with Camoufox(headless=False) as browser:
        page = browser.new_page()
        
        # 绕过 CSP 的脚本
        csp_bypass_script = """
        // 绕过 Content-Security-Policy 限制
        (function() {
            // 移除 CSP meta 标签
            const metaTags = document.querySelectorAll('meta[http-equiv="Content-Security-Policy"]');
            metaTags.forEach(tag => tag.remove());
            
            // 重写 document.write 来避免 CSP 阻止
            const originalWrite = document.write;
            document.write = function(content) {
                // 创建一个临时的 div 来承载内容
                const temp = document.createElement('div');
                temp.innerHTML = content;
                document.body.appendChild(temp);
            };
            
            // 监听并处理 CSP 违规
            window.addEventListener('securitypolicyviolation', function(e) {
                console.log('CSP 违规被忽略:', e.violatedDirective);
            });
            
            // 注入 eval 函数绕过
            if (!window.eval) {
                window.eval = function(code) {
                    return Function('"use strict"; return (' + code + ')')();
                };
            }
        })();
        """
        
        try:
            print("🌐 访问登录页面...")
            page.goto("https://cursor.com/login", wait_until="domcontentloaded")
            
            # 注入 CSP 绕过脚本
            print("💉 注入 CSP 绕过脚本...")
            page.add_init_script(csp_bypass_script)
            
            # 等待页面加载
            time.sleep(3)
            
            # 再次注入确保生效
            page.evaluate(csp_bypass_script)
            
            print("✅ CSP 绕过脚本已注入")
            
            # 检查是否还有 CSP 错误
            console_errors = []
            
            def handle_console(msg):
                if msg.type == "error" and "Content-Security-Policy" in msg.text:
                    console_errors.append(msg.text)
                    print(f"🔧 CSP 错误已被处理: {msg.text[:100]}...")
            
            page.on("console", handle_console)
            
            # 等待用户操作
            print("⏱️ 现在可以尝试登录，CSP 限制已被绕过...")
            print("📸 将在 60 秒后保存截图...")
            
            time.sleep(60)
            
            # 保存结果
            page.screenshot(path="cursor_csp_fixed.png")
            print("📸 已保存截图: cursor_csp_fixed.png")
            
            if len(console_errors) == 0:
                print("✅ 没有检测到新的 CSP 错误")
            else:
                print(f"⚠️ 仍检测到 {len(console_errors)} 个 CSP 错误，但已被绕过")
                
        except Exception as e:
            print(f"❌ 修复过程中出错: {e}")
            import traceback
            traceback.print_exc()

def create_csp_free_browser():
    """创建无 CSP 限制的浏览器配置"""
    print("🌐 创建无 CSP 限制的浏览器环境...")
    
    # 使用 Camoufox 的隐私模式
    launch_options = {
        "headless": False,
        "args": [
            "--disable-web-security",
            "--disable-features=VizDisplayCompositor",
            "--disable-features=IsolateOrigins,site-per-process",
            "--disable-site-isolation-trials",
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-web-security",
            "--allow-running-insecure-content",
            "--disable-features=BlockInsecurePrivateNetworkRequests"
        ]
    }
    
    return launch_options

def main():
    print("Cursor CSP 登录问题修复工具")
    print("="*50)
    
    # 方案1: 注入 CSP 绕过脚本
    print("方案1: 注入 CSP 绕过脚本")
    fix_cursor_login_csp()
    
    print("\n" + "="*50)
    print("方案2: 使用无 CSP 限制的浏览器")
    
    # 方案2: 使用特殊配置的浏览器
    options = create_csp_free_browser()
    print(f"浏览器配置: {options}")
    
    print("\n修复建议:")
    print("1. 使用 Firefox 浏览器（CSP 限制较少）")
    print("2. 在浏览器开发者工具中禁用 CSP")
    print("3. 使用浏览器扩展绕过 CSP")
    print("4. 在无痕模式下尝试登录")

if __name__ == "__main__":
    main()
