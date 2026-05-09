#!/usr/bin/env python3
"""
统一注册框架
整合grok-register-main的所有优化技术
"""
import os
import sys
import time
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from optimized_browser_framework import OptimizedBrowserFramework
from optimized_email_service import OptimizedEmailService


@dataclass
class RegistrationResult:
    """注册结果"""
    success: bool
    email: Optional[str] = None
    token: Optional[str] = None
    cookies: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    platform: Optional[str] = None


class UnifiedRegistrationFramework:
    """统一注册框架"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config = self._load_config(config_path)
        self.browser_framework = OptimizedBrowserFramework(config_path)
        self.email_service = OptimizedEmailService(config_path)
        self.logger = self._setup_logger()
        
    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """加载配置"""
        if config_path and Path(config_path).exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}
    
    def _setup_logger(self) -> logging.Logger:
        """设置日志"""
        logger = logging.getLogger("unified_registration")
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def register_grok(self) -> RegistrationResult:
        """注册Grok"""
        self.logger.info("🎯 开始注册 Grok")
        
        browser = None
        page = None
        
        try:
            # 1. 启动浏览器
            browser, page = self.browser_framework.start_browser()
            
            # 2. 访问注册页面
            self.logger.info("🔄 访问注册页面...")
            if hasattr(page, 'get'):
                page.get("https://accounts.x.ai/sign-up?redirect=grok-com")
            else:
                page.get("https://accounts.x.ai/sign-up?redirect=grok-com")
            
            time.sleep(3)
            
            # 3. 检查邮箱表单
            if not self.browser_framework.check_email_form():
                # 尝试点击邮箱注册按钮
                self._click_email_signup_button(page)
                time.sleep(3)
                
                if not self.browser_framework.check_email_form():
                    return RegistrationResult(
                        success=False,
                        platform="grok",
                        error="无法找到邮箱输入表单"
                    )
            
            # 4. 创建邮箱
            self.logger.info("📧 创建临时邮箱...")
            email, email_token = self.email_service.get_email_and_token()
            if not email or not email_token:
                return RegistrationResult(
                    success=False,
                    platform="grok",
                    error="邮箱创建失败"
                )
            
            # 5. 填写邮箱
            self.logger.info(f"🔄 填写邮箱: {email}")
            if not self.browser_framework.fill_email_input(email):
                return RegistrationResult(
                    success=False,
                    platform="grok",
                    error="邮箱填写失败"
                )
            
            # 6. 处理Turnstile验证码
            self._handle_turnstile(page)
            
            # 7. 提交表单
            self.logger.info("🔄 提交注册表单...")
            if not self.browser_framework.click_submit_button():
                return RegistrationResult(
                    success=False,
                    platform="grok",
                    error="提交按钮点击失败"
                )
            
            # 8. 等待验证码页面
            self.logger.info("⏳ 等待验证码页面...")
            time.sleep(5)
            
            if not self.browser_framework.check_verify_form():
                # 检查是否被拒绝
                rejection = self._check_rejection(page)
                if rejection:
                    return RegistrationResult(
                        success=False,
                        platform="grok",
                        error=f"邮箱被拒绝: {rejection}"
                    )
                
                return RegistrationResult(
                    success=False,
                    platform="grok",
                    error="未进入验证码页面"
                )
            
            # 9. 等待验证码
            self.logger.info("📧 等待验证码...")
            verification_code = self.email_service.wait_for_verification_code(email, email_token, timeout=60)
            if not verification_code:
                return RegistrationResult(
                    success=False,
                    platform="grok",
                    error="验证码获取超时"
                )
            
            # 10. 填写验证码
            self.logger.info(f"🔄 填写验证码: {verification_code}")
            if not self._fill_verification_code(page, verification_code):
                return RegistrationResult(
                    success=False,
                    platform="grok",
                    error="验证码填写失败"
                )
            
            # 11. 等待注册完成
            self.logger.info("⏳ 等待注册完成...")
            time.sleep(5)
            
            # 12. 获取cookies/token
            cookies = self._get_cookies(page)
            token = self._extract_token(cookies)
            
            return RegistrationResult(
                success=True,
                email=email,
                token=token,
                cookies=cookies,
                platform="grok"
            )
            
        except Exception as e:
            self.logger.error(f"❌ Grok注册失败: {e}")
            return RegistrationResult(
                success=False,
                platform="grok",
                error=str(e)
            )
        
        finally:
            if browser:
                self.browser_framework.stop_browser()
    
    def _click_email_signup_button(self, page) -> bool:
        """点击邮箱注册按钮"""
        script = """
function isVisible(node) {
    if (!node) return false;
    const style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
}
const candidates = Array.from(document.querySelectorAll('button, a, [role="button"]'));
const target = candidates.find((node) => {
    if (!isVisible(node) || node.disabled || node.getAttribute('aria-disabled') === 'true') return false;
    const text = (node.innerText || node.textContent || '').replace(/\\s+/g, '').toLowerCase();
    return text.includes('使用邮箱注册') || text.includes('signupwithemail') || text.includes('signupemail') || text.includes('continuewithemail') || text.includes('email');
});
if (!target) return false;
target.click();
return true;
"""
        try:
            result = self.browser_framework.run_js(script)
            return bool(result)
        except Exception:
            return False
    
    def _handle_turnstile(self, page) -> bool:
        """处理Turnstile验证码"""
        try:
            # 检查是否有Turnstile挑战
            turnstile_state = self.browser_framework.run_js("""
const challengeInput = document.querySelector('input[name="cf-turnstile-response"]');
if (!challengeInput) return 'not-found';
return challengeInput.value ? 'ready' : 'pending';
""")
            
            if turnstile_state == "pending":
                self.logger.info("🔄 检测到Turnstile挑战，尝试解决...")
                
                # 这里可以集成Turnstile解决方案
                # 暂时等待
                time.sleep(6)
                
                # 再次检查
                turnstile_state = self.browser_framework.run_js("""
const challengeInput = document.querySelector('input[name="cf-turnstile-response"]');
if (!challengeInput) return 'not-found';
return challengeInput.value ? 'ready' : 'pending';
""")
                
                if turnstile_state == "ready":
                    self.logger.info("✅ Turnstile挑战已解决")
                    return True
            
            return True
        except Exception:
            return False
    
    def _check_rejection(self, page) -> Optional[str]:
        """检查是否被拒绝"""
        try:
            rejection = self.browser_framework.run_js("""
const bodyText = document.body.innerText;
if (bodyText.includes('已被拒绝') || bodyText.includes('rejected') || bodyText.includes('使用其他邮箱')) {
    return 'rejected';
}
return '';
""")
            return rejection
        except Exception:
            return None
    
    def _fill_verification_code(self, page, code: str) -> bool:
        """填写验证码"""
        clean_code = re.sub(r"[^A-Z0-9]", "", code.upper())
        
        script = f"""
const code = arguments[0];
function isVisible(node) {{
    if (!node) return false;
    const style = window.getComputedStyle(node);
    return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0' && node.getBoundingClientRect().width > 0;
}}
function setVal(input, val) {{
    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
    if (setter) setter.call(input, val); else input.value = val;
    input.dispatchEvent(new Event('input', {{ bubbles: true }}));
}}
const single = Array.from(document.querySelectorAll('input[data-input-otp="true"], input[name="code"], input[autocomplete="one-time-code"]')).find(isVisible);
if (single) {{
    single.focus();
    setVal(single, code);
    return 'filled';
}}
const boxes = Array.from(document.querySelectorAll('input')).filter((n) => isVisible(n) && (n.maxLength === 1 || n.getAttribute('inputmode') === 'numeric'));
if (boxes.length >= code.length) {{
    for (let i = 0; i < code.length; i++) setVal(boxes[i], code[i]);
    return 'filled';
}}
return 'not-ready';
"""
        
        try:
            result = self.browser_framework.run_js(script, clean_code)
            return result == "filled"
        except Exception:
            return False
    
    def _get_cookies(self, page) -> Dict[str, Any]:
        """获取cookies"""
        try:
            if hasattr(page, 'cookies'):
                # DrissionPage
                cookies = page.cookies()
                return {cookie['name']: cookie['value'] for cookie in cookies}
            else:
                # Selenium
                cookies = page.get_cookies()
                return {cookie['name']: cookie['value'] for cookie in cookies}
        except Exception:
            return {}
    
    def _extract_token(self, cookies: Dict[str, Any]) -> Optional[str]:
        """从cookies中提取token"""
        # 尝试多种可能的token名称
        token_names = ['auth_token', 'session_token', 'access_token', 'token', 'sso_token']
        
        for name in token_names:
            if name in cookies:
                return cookies[name]
        
        return None
    
    def register_cursor(self) -> RegistrationResult:
        """注册Cursor"""
        self.logger.info("🎯 开始注册 Cursor")
        
        # 这里可以实现Cursor的注册逻辑
        # 基于现有的Cursor平台代码，但使用优化的浏览器框架
        
        return RegistrationResult(
            success=False,
            platform="cursor",
            error="Cursor注册待实现"
        )
    
    def register_tavily(self) -> RegistrationResult:
        """注册Tavily"""
        self.logger.info("🎯 开始注册 Tavily")
        
        # 这里可以实现Tavily的注册逻辑
        
        return RegistrationResult(
            success=False,
            platform="tavily",
            error="Tavily注册待实现"
        )
    
    def register_platform(self, platform: str) -> RegistrationResult:
        """根据平台名称注册"""
        platform = platform.lower()
        
        if platform in ["grok", "xai", "x.ai"]:
            return self.register_grok()
        elif platform == "cursor":
            return self.register_cursor()
        elif platform == "tavily":
            return self.register_tavily()
        else:
            return RegistrationResult(
                success=False,
                platform=platform,
                error=f"不支持的平台: {platform}"
            )
    
    def batch_register(self, platforms: List[str], count: int = 1) -> List[RegistrationResult]:
        """批量注册"""
        results = []
        
        for platform in platforms:
            for i in range(count):
                self.logger.info(f"🔄 开始第 {i+1} 次注册 {platform}")
                
                result = self.register_platform(platform)
                results.append(result)
                
                if result.success:
                    self.logger.info(f"✅ {platform} 注册成功: {result.email}")
                else:
                    self.logger.error(f"❌ {platform} 注册失败: {result.error}")
                
                # 注册间隔
                if i < count - 1:
                    time.sleep(random.uniform(2, 5))
        
        return results
    
    def batch_register_concurrent(
        self, 
        platforms: List[str], 
        count: int = 1,
        max_workers: int = 50,
        use_all_email_providers: bool = False
    ) -> List[RegistrationResult]:
        """高并发批量注册 - 使用线程池最大化并发性能
        
        Args:
            platforms: 要注册的平台列表
            count: 每个平台注册数量
            max_workers: 最大并发线程数（默认50）
            use_all_email_providers: 是否使用所有可用邮箱提供商
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import threading
        
        self.logger.info(f"🔥 启动高并发注册: platforms={platforms}, count={count}, workers={max_workers}")
        
        # 准备所有任务
        tasks = []
        for platform in platforms:
            for i in range(count):
                tasks.append((platform, i + 1))
        
        results = []
        results_lock = threading.Lock()
        completed = 0
        total = len(tasks)
        
        def register_task(args):
            """单个注册任务"""
            nonlocal completed
            platform, index = args
            
            try:
                self.logger.info(f"🚀 [{index}/{total}] 并发注册 {platform}")
                result = self.register_platform(platform)
                
                with results_lock:
                    results.append(result)
                    completed += 1
                    
                    if result.success:
                        self.logger.info(f"✅ [{completed}/{total}] {platform} 成功: {result.email}")
                    else:
                        self.logger.error(f"❌ [{completed}/{total}] {platform} 失败: {result.error}")
                
                return result
            except Exception as e:
                with results_lock:
                    completed += 1
                    self.logger.error(f"💥 [{completed}/{total}] {platform} 异常: {e}")
                
                error_result = RegistrationResult(
                    success=False,
                    platform=platform,
                    error=str(e)
                )
                with results_lock:
                    results.append(error_result)
                return error_result
        
        # 使用线程池执行所有任务
        with ThreadPoolExecutor(max_workers=min(max_workers, total)) as executor:
            futures = {executor.submit(register_task, task): task for task in tasks}
            
            for future in as_completed(futures):
                try:
                    future.result(timeout=300)  # 5分钟超时
                except Exception as e:
                    platform, index = futures[future]
                    self.logger.error(f"⏰ 任务超时: {platform} #{index}")
        
        # 统计结果
        success_count = len([r for r in results if r.success])
        self.logger.info(f"🎯 高并发注册完成: {success_count}/{total} 成功")
        
        return results


def main():
    """测试统一注册框架"""
    print("🎯 测试统一注册框架")
    print("=" * 60)
    
    framework = UnifiedRegistrationFramework()
    
    try:
        # 测试Grok注册
        result = framework.register_grok()
        
        if result.success:
            print(f"✅ Grok注册成功!")
            print(f"  邮箱: {result.email}")
            print(f"  Token: {result.token}")
        else:
            print(f"❌ Grok注册失败: {result.error}")
    
    except Exception as e:
        print(f"❌ 测试失败: {e}")


if __name__ == "__main__":
    import re  # 添加缺失的导入
    main()
