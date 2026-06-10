#!/usr/bin/env python3
"""
Cursor 浏览器注册 - 子进程隔离版本
彻底解决 Playwright 事件循环冲突问题
"""
import sys
import json
import traceback

def run_registration(email: str, password: str = "", proxy: str = None, headless: bool = False) -> dict:
    """在子进程中运行注册（完全隔离Playwright）"""
    try:
        # 在子进程中导入所有依赖（避免与主进程冲突）
        from platforms.cursor.browser_register import CursorRegister
        
        # 创建注册器实例
        register = CursorRegister(
            proxy=proxy,
            headless=headless,
            log_fn=print  # 使用print输出到stderr，主进程可以捕获
        )
        
        # 设置简单的验证码回调（如果需要）
        # 这里简化处理，实际使用时需要传入验证码
        
        # 执行注册
        result = register.run(email, password)
        
        return {
            "success": True,
            "result": result
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }

if __name__ == "__main__":
    # 从命令行参数获取输入
    if len(sys.argv) < 2:
        print("Usage: python browser_register_worker.py <email> [password] [proxy] [headless]", file=sys.stderr)
        sys.exit(1)
    
    email = sys.argv[1]
    password = sys.argv[2] if len(sys.argv) > 2 else ""
    proxy = sys.argv[3] if len(sys.argv) > 3 else None
    headless = sys.argv[4].lower() == "true" if len(sys.argv) > 4 else False
    
    # 运行注册
    result = run_registration(email, password, proxy, headless)
    
    # 输出JSON结果到stdout
    print(json.dumps(result))
    sys.exit(0 if result.get("success") else 1)
