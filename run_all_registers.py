#!/usr/bin/env python3
"""
逐个实际跑通所有平台（除了windsurf）的协议注册流程
获取可用的账号和Token
"""
import sys
import subprocess
import time

sys.path.insert(0, r"E:\API获取工具\auto-register-tools\any-auto-register")

PLATFORMS = [
    ("cerebras", "Cerebras", "run_cerebras_register.py"),
    ("cursor", "Cursor", "run_cursor_register.py"),
    ("grok", "Grok", "run_grok_register.py"),
    ("blink", "Blink", "run_blink_register.py"),
    # 以下平台需要用户按需启用
    # ("chatgpt", "ChatGPT", "run_chatgpt_register.py"),
    # ("kiro", "Kiro", "run_kiro_register.py"),
    # ("trae", "Trae", "run_trae_register.py"),
    # ("tavily", "Tavily", "run_tavily_register.py"),
    # ("openblocklabs", "OpenBlockLabs", "run_openblocklabs_register.py"),
    # ("anything", "Anything", "run_anything_register.py"),
]


def run_platform(platform_id, name, script):
    """运行单个平台的注册脚本"""
    print("\n" + "=" * 70)
    print(f"开始注册 {name} ({platform_id})")
    print("=" * 70)
    
    try:
        result = subprocess.run(
            [sys.executable, script],
            capture_output=True,
            text=True,
            timeout=300,  # 5分钟超时
            cwd=r"E:\API获取工具\auto-register-tools\any-auto-register"
        )
        
        print(result.stdout)
        if result.stderr:
            print("[错误输出]", result.stderr)
        
        if result.returncode == 0:
            print(f"✅ {name} 注册流程完成")
            return True
        else:
            print(f"❌ {name} 注册失败 (退出码: {result.returncode})")
            return False
            
    except subprocess.TimeoutExpired:
        print(f"⏱️ {name} 注册超时")
        return False
    except Exception as e:
        print(f"❌ {name} 运行出错: {e}")
        return False


def main():
    print("=" * 70)
    print("批量跑通所有平台协议注册流程")
    print("排除: windsurf")
    print("=" * 70)
    
    results = {}
    
    for platform_id, name, script in PLATFORMS:
        success = run_platform(platform_id, name, script)
        results[name] = success
        
        # 每个平台之间休息5秒
        if platform_id != PLATFORMS[-1][0]:
            print("\n[休息] 等待 5 秒后下一个平台...")
            time.sleep(5)
    
    # 汇总结果
    print("\n" + "=" * 70)
    print("注册结果汇总")
    print("=" * 70)
    
    for name, success in results.items():
        status = "✅ 成功" if success else "❌ 失败"
        print(f"{name:20} {status}")
    
    success_count = sum(1 for s in results.values() if s)
    total_count = len(results)
    
    print("-" * 70)
    print(f"总计: {success_count}/{total_count} 个平台注册成功")
    
    # 检查账号文件
    print("\n已保存的账号文件:")
    import os
    for platform_id, name, _ in PLATFORMS:
        filename = f"{platform_id}_accounts.txt"
        if os.path.exists(filename):
            with open(filename) as f:
                lines = len(f.readlines())
            print(f"  - {filename}: {lines} 个账号")


if __name__ == "__main__":
    main()
