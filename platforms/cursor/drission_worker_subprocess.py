"""
Cursor DrissionPage Worker 子进程入口
用于隔离运行浏览器注册，避免Playwright/DrissionPage事件循环冲突
"""
import sys
import json
import traceback
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

def print_result(success: bool, result: dict = None, error: str = ""):
    """输出JSON格式的结果"""
    output = {"success": success}
    if result:
        output["result"] = result
    if error:
        output["error"] = error
    print(json.dumps(output, ensure_ascii=False))
    sys.stdout.flush()

def main():
    # 解析参数
    email = sys.argv[1] if len(sys.argv) > 1 else ""
    password = sys.argv[2] if len(sys.argv) > 2 else ""
    proxy = sys.argv[3] if len(sys.argv) > 3 else ""
    headless = sys.argv[4].lower() == "true" if len(sys.argv) > 4 else True
    root_dir = sys.argv[5] if len(sys.argv) > 5 else "./cursor_output"
    
    if not email:
        print_result(False, error="缺少邮箱参数")
        sys.exit(1)
    
    try:
        from pathlib import Path
        from platforms.cursor.drission_worker import DrissionCursorWorker, DrissionRuntimeContext
        
        # 创建运行时上下文
        runtime = DrissionRuntimeContext(
            instance_id=f"cursor_{email}",
            root_dir=Path(root_dir),
            log_fn=print
        )
        
        # 创建Worker
        worker = DrissionCursorWorker(
            runtime=runtime,
            proxy=proxy or None,
            headless=headless,
            otp_callback=None,  # 子进程中无法直接使用回调
            phone_callback=None
        )
        
        # 运行注册
        result = worker.run(email=email, password=password or "")
        
        # 成功
        print_result(True, result)
        
    except Exception as e:
        error_msg = f"{str(e)}\n{traceback.format_exc()}"
        print_result(False, error=str(e))
        sys.exit(1)

if __name__ == "__main__":
    main()
