#!/usr/bin/env python3
"""快速测试平台导入"""
import sys
sys.path.insert(0, r"E:\API获取工具\auto-register-tools\any-auto-register")

try:
    from core.registry import load_all, list_platforms
    load_all()
    platforms = list_platforms()
    print("=" * 60)
    print("已加载平台列表:")
    for p in platforms:
        print(f"  - {p['name']}: {p['display_name']}")
    print("=" * 60)
except Exception as e:
    print(f"错误: {e}")
    import traceback
    traceback.print_exc()
